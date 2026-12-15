# Building a JDBC Layer with Transactions, Timeouts, and Integration Testing

A **Java 27** application can send syntactically valid SQL and still violate business correctness if two updates are committed separately, a connection hangs indefinitely, or tests merely mock `Connection` without exercising a real database. This lab builds a **JDBC layer for balance transfers** between two accounts, then verifies commit, rollback, timeouts, row locking, idempotency, and resource lifecycles.

This lesson belongs to the **Integration Projects** chapter, scoped to **Java 27 and Related Topics** (`JAVA_VERSION_JAVA27`). The code uses stable JDBC APIs in `java.sql` and `javax.sql`, a real PostgreSQL database, JUnit Jupiter, and Testcontainers. No deprecated Java techniques or preview features are used.

Upon completion, learners should be able to explain and practice:

- Distinguishing a **single transaction** business unit from individual SQL statements running under `autoCommit`.
- Placing transaction boundaries at the service layer; passing the **same `Connection`** across DAO operations.
- Using `PreparedStatement`, `try`-with-resources, `commit`/`rollback`, and preserving root exception causes.
- Distinguishing **query timeout**, **lock wait**, **login/connect timeout**, **socket/network timeout**, and **overall business deadline**.
- Preventing lost updates and reducing lock cycles when concurrent transactions update the same two accounts.
- Avoiding duplicate transfers caused by network errors or ambiguous commit outcomes using an **idempotency key**.
- Writing integration tests against a real PostgreSQL instance, verifying database state **after commit/rollback** rather than only verifying mock method calls.

## 1. Business Specification and Acceptance Criteria

The system has an `accounts` table storing integer balances in **minor units** (`balance_cents`) and a `transfer_requests` table recording completed request IDs. Business API:

```java
boolean transfer(UUID requestId,
                 long fromAccountId,
                 long toAccountId,
                 long amountCents) throws SQLException;
```

Contract:

1. `requestId` is the idempotency key for a single transfer request.
2. Both account IDs are distinct and must exist; `amountCents > 0`.
3. Negative balances must never be created; total balance remains **unchanged** on a successful transfer.
4. Both updates must **commit together** or **roll back together**.
5. Resubmitting the **same request ID + same payload** after a committed transfer returns `false` without debiting a second time.
6. Reusing a request ID with a **different payload** must be rejected.
7. On any exception, never leave one account debited or a half-recorded idempotency entry.
8. Two concurrent transfers between two accounts must not lose updates; row locks are acquired in a consistent order.
9. Each **SQL statement has a timeout**; callers must manage an overall deadline separately if required by the business.
10. Tests must inspect **database state**, not merely check return values.

`transfer` returns `true` when this request was **newly committed**; it returns `false` when an equivalent request was found to have **committed previously**. It does **not** mean "the transaction never ran" when a caller only receives a network error.

### Lesson Boundaries

The example intentionally uses **PostgreSQL-specific SQL** such as `SELECT ... FOR UPDATE` and `INSERT ... ON CONFLICT DO NOTHING` to ensure clear behavior against the tested database. JDBC interfaces use standard Java APIs, but **SQL dialects, isolation/lock semantics, and timeout/cancellation behavior depend on the driver and database**. Do not claim you can swap the URL to any RDBMS with unchanged code and tests.

A production money-transfer system also requires authentication, authorization, durable auditing, an accounting ledger, reconciliation, fraud detection, schema migrations, and cross-service coordination. This is a **local transaction exercise**, not a complete banking system.

## 2. Architecture: Service-Owned Transactions

```mermaid
flowchart LR
    A["API / Job receiving requestId"] --> S["TransferService"]
    S --> D["DataSource"]
    D --> C["Single Connection / transaction"]
    C --> P["PreparedStatement + ResultSet"]
    P --> DB[("PostgreSQL")]
    T["JUnit integration tests"] --> S
    TC["Testcontainers"] --> DB
```

| Layer | Responsibility | What Not to Do |
|---|---|---|
| API/controller | Boundary input validation, authentication, and trace IDs | Open two separate connections for debit and credit |
| `TransferService` | Begin/end transaction, enforce business rules | Let individual helpers auto-commit |
| JDBC DAO/helpers | Parameterized SQL and result mapping | Close a `Connection` it does not own |
| `DataSource` | Supply connections; in production, typically a connection pool | Share a mutable `Connection` across requests |
| PostgreSQL | Transactions, unique constraints, row locks, durable storage | Assume DB automatically enforces every business rule if schema/service omits it |
| Integration tests | Verify commit/rollback/timeouts/concurrency against a real DB | Mock `commit()` and conclude the database is correct |

**Ownership rule:** The service opens the `Connection` and is responsible for commit/rollback/close; helpers only open/close `PreparedStatement`/`ResultSet` created from that connection. Never pass a `Connection` across threads or store it in a shared static variable.

## 3. Why Default `autoCommit` Can Break Business Logic

Per JDBC, a new `Connection` typically starts with `autoCommit = true`. In that mode, each statement is committed individually upon completion per the JDBC contract.

**Wrong when transferring money via two separate statements:**

```java
// Illustrating a design flaw: do not use directly in production.
try (Connection c = dataSource.getConnection()) {
    debit(c, fromId, amount);  // first statement may auto-commit
    credit(c, toId, amount);   // on failure, money has already been debited
}
```

The `debit`/`credit` helpers here simply represent business actions. An error occurring after debit will not automatically roll back an already-committed statement.

**Correct at the transaction level:**

```java
try (Connection c = dataSource.getConnection()) {
    c.setAutoCommit(false);
    try {
        debit(c, fromId, amount);
        credit(c, toId, amount);
        c.commit();
    } catch (SQLException | RuntimeException failure) {
        try {
            c.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
```

This is an illustrative skeleton: production code must also manage isolation, locks, timeouts, balance checks, update counts, and idempotency as shown in the complete code below. Individual helpers **must not** call `commit` or `close` on the service's connection.

**Important:** Calling `setAutoCommit(true)` while a transaction is still open can **implicitly commit** that transaction. Do not "restore autoCommit" before commit/rollback has finished. With pooled connections, state reset must follow the pool's contract or a reliable transaction-management layer.

## 4. Tooling Choices and Project Structure

This lesson uses:

| Component | Role | Example GA Version Checked 2026-11-27 |
|---|---|---|
| Java / JDK | Compile and run code | JDK 27 (approved vendor update release) |
| Gradle | Java build, dependency resolution, and testing | Gradle **9.8.2+**, select an approved release |
| PostgreSQL JDBC driver | JDBC implementation to connect to PostgreSQL | `org.postgresql:postgresql:42.7.14` |
| JUnit Jupiter | Test execution framework | JUnit **6.1.3** |
| Testcontainers PostgreSQL | Ephemeral isolated database for integration tests | `org.testcontainers:testcontainers-postgresql:2.0.5` |
| PostgreSQL image | Test database server | `postgres:17.6` (illustrative image; pin digest in real usage) |

The versions in the table are declarative reproducibility examples, **not** a guarantee of being "most secure in the future." JDK/Gradle/plugins/JDBC drivers/container images must be updated according to official advisories and compatibility matrices. Notably, Testcontainers **2.x** uses the `testcontainers-postgresql` artifact and `org.testcontainers.postgresql` package; do not copy old `org.testcontainers:postgresql`/1.x package coordinates from Testcontainers 1.x examples.

Project layout learners can create:

```text
jdbc-transfer/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew / gradlew.bat / gradle/wrapper/...  (generated via Gradle Wrapper)
├── src/main/java/example/jdbc/TransferService.java
└── src/test/java/example/jdbc/TransferServiceTest.java
```

**Only a single Markdown article is saved in this Worker task**; the project tree above is a structure for learners to set up locally during practice, not a request to create extra files in the Java-learning workspace.

### `settings.gradle.kts`

```kotlin
rootProject.name = "jdbc-transfer"
```

### `build.gradle.kts`

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(27))
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.postgresql:postgresql:42.7.14")

    testImplementation(platform("org.junit:junit-bom:6.1.3"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")

    // Artifact and package coordinates for Testcontainers Java 2.x.
    testImplementation("org.testcontainers:testcontainers-postgresql:2.0.5")
}

tasks.test {
    useJUnitPlatform()
    maxParallelForks = 1
}
```

Prerequisites for practice:

- JDK 27 and a Gradle Wrapper supporting Java 27 (**Gradle 9.8.0 or newer** per the compatibility matrix, preferably an approved patch release).
- A **container runtime** detectable by Testcontainers (Docker or compatible environment) with permission to pull/run PostgreSQL images.
- Network/repository access to download approved dependencies during setup.
- No pre-installed PostgreSQL database required on the host.

**Do not run Gradle during this documentation-authoring step** per `STEP_4_WORKER_NEW`; the commands shown later are for learners/CI when implementing the exercise.

## 5. PostgreSQL Schema: Invariants at the Database Layer

Two tables are created during test setup:

```sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    balance_cents BIGINT NOT NULL CHECK (balance_cents >= 0)
);

CREATE TABLE transfer_requests (
    request_id UUID PRIMARY KEY,
    from_id BIGINT NOT NULL,
    to_id BIGINT NOT NULL,
    amount_cents BIGINT NOT NULL CHECK (amount_cents > 0),
    CHECK (from_id <> to_id)
);
```

The `accounts` table ensures balances remain non-negative. `transfer_requests.request_id` is the unique key for idempotency. Source/target ID columns in the requests table can carry **foreign keys** in a corresponding production schema; this example intentionally checks existence and locks both accounts in SQL before inserting the request record, avoiding lock-order perturbations from foreign-key row locking in concurrency experiments.

Monetary amounts use **`long` cents**, never `double`. When crediting the target account, `Math.addExact` detects overflow in Java before the `UPDATE`; the `CHECK` constraint enforces non-negative balances directly inside the DB. To handle multiple currencies/exchange rates, use a dedicated money model (`BigDecimal` with currency/scale, or integer minor units matching each currency).

### Initial Data for Each Test

```sql
INSERT INTO accounts (id, balance_cents)
VALUES (1, 10000), (2, 10000);
```

Each test starts with two accounts holding 10,000 cents each; the JUnit reset **DROPs/CREATEs** both tables inside an *isolated test container*, never running destructive resets on a real database.

## 6. `DataSource` and Connection Ownership

JDBC defines `javax.sql.DataSource` so the business layer can obtain a `Connection` without knowing how the database connection is configured. With pgJDBC, `PGSimpleDataSource` is an **unpooled** implementation suited for clean tests and learning connection lifecycles.

```java
import org.postgresql.ds.PGSimpleDataSource;
import javax.sql.DataSource;

static DataSource createDataSource(
        String jdbcUrl, String username, String password) {

    PGSimpleDataSource ds = new PGSimpleDataSource();
    ds.setURL(jdbcUrl);
    ds.setUser(username);
    ds.setPassword(password);
    return ds;
}
```

This snippet lives in a project-specific utility/test class; `createDataSource` does not execute standalone. In tests, `jdbcUrl`, username, and password are obtained **dynamically** from Testcontainers.

In real services, inject `DataSource` via constructor and use a **managed pool** provided by an appropriate framework or library; never create a new pool per request. Settings like `autoCommit`, isolation, schema, read-only, and network timeout may change during a transaction: ensure a policy to **reset connection state before returning it to the pool**.

**Do not share a single `Connection` across threads.** A JDBC `Connection` represents a mutable session/transaction, not a stateless singleton service.

## 7. Complete Service: Transactions, Row Locking, Rollback, and Idempotency

Save the following code at `src/main/java/example/jdbc/TransferService.java`. This is **a standalone Java class** (once the dependencies and SQL schema above are added), independent of external transaction frameworks:

```java
package example.jdbc;

import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.UUID;

public final class TransferService {
    private final DataSource dataSource;
    private final int queryTimeoutSeconds;

    public TransferService(DataSource dataSource, int queryTimeoutSeconds) {
        this.dataSource = Objects.requireNonNull(dataSource);
        if (queryTimeoutSeconds <= 0) {
            throw new IllegalArgumentException("queryTimeoutSeconds > 0");
        }
        this.queryTimeoutSeconds = queryTimeoutSeconds;
    }

    /**
     * true: new request committed;
     * false: same requestId/payload already committed previously.
     */
    public boolean transfer(
            UUID requestId,
            long fromId,
            long toId,
            long amountCents) throws SQLException {

        Objects.requireNonNull(requestId, "requestId");
        if (fromId <= 0 || toId <= 0 || fromId == toId
                || amountCents <= 0) {
            throw new IllegalArgumentException("Transfer arguments invalid");
        }

        try (Connection connection = dataSource.getConnection()) {
            // In the demo, PGSimpleDataSource provides a fresh connection
            // with no active transaction.
            connection.setTransactionIsolation(
                    Connection.TRANSACTION_READ_COMMITTED);
            connection.setAutoCommit(false);

            try {
                // All transactions acquire row locks in a global order.
                long firstId = Math.min(fromId, toId);
                long secondId = Math.max(fromId, toId);
                long firstBalance = lockBalance(connection, firstId);
                long secondBalance = lockBalance(connection, secondId);

                long fromBalance = fromId == firstId
                        ? firstBalance : secondBalance;
                long toBalance = toId == secondId
                        ? secondBalance : firstBalance;

                // Record idempotency key in the SAME transaction
                // as the balance updates.
                if (!insertRequest(connection, requestId,
                        fromId, toId, amountCents)) {
                    verifySameRequest(connection, requestId,
                            fromId, toId, amountCents);
                    connection.commit();
                    return false;
                }

                if (fromBalance < amountCents) {
                    throw new IllegalArgumentException("Insufficient funds");
                }

                long targetBalance =
                        Math.addExact(toBalance, amountCents);

                updateBalance(connection,
                        fromId, fromBalance - amountCents);
                updateBalance(connection, toId, targetBalance);

                connection.commit();
                return true;
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

    private long lockBalance(Connection connection, long accountId)
            throws SQLException {
        String sql = """
                SELECT balance_cents
                FROM accounts
                WHERE id = ?
                FOR UPDATE
                """;
        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setQueryTimeout(queryTimeoutSeconds);
            ps.setLong(1, accountId);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new IllegalArgumentException(
                            "Account not found: " + accountId);
                }
                return rs.getLong(1);
            }
        }
    }

    private boolean insertRequest(
            Connection connection, UUID requestId,
            long fromId, long toId, long amountCents)
            throws SQLException {
        String sql = """
                INSERT INTO transfer_requests
                    (request_id, from_id, to_id, amount_cents)
                VALUES (?, ?, ?, ?)
                ON CONFLICT (request_id) DO NOTHING
                """;
        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setQueryTimeout(queryTimeoutSeconds);
            ps.setObject(1, requestId);
            ps.setLong(2, fromId);
            ps.setLong(3, toId);
            ps.setLong(4, amountCents);
            return ps.executeUpdate() == 1;
        }
    }

    private void verifySameRequest(
            Connection connection, UUID requestId,
            long fromId, long toId, long amountCents)
            throws SQLException {
        String sql = """
                SELECT from_id, to_id, amount_cents
                FROM transfer_requests
                WHERE request_id = ?
                """;
        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setQueryTimeout(queryTimeoutSeconds);
            ps.setObject(1, requestId);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()
                        || rs.getLong(1) != fromId
                        || rs.getLong(2) != toId
                        || rs.getLong(3) != amountCents) {
                    throw new IllegalArgumentException(
                            "Idempotency key reused with different payload");
                }
            }
        }
    }

    private void updateBalance(
            Connection connection, long id, long balance)
            throws SQLException {
        String sql = """
                UPDATE accounts
                SET balance_cents = ?
                WHERE id = ?
                """;
        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setQueryTimeout(queryTimeoutSeconds);
            ps.setLong(1, balance);
            ps.setLong(2, id);
            if (ps.executeUpdate() != 1) {
                throw new SQLException("Expected exactly one account row");
            }
        }
    }
}
```

### Notable Points in the Code

**One connection, one transaction.** Both `UPDATE` statements and the idempotency record commit or roll back together. There is no "debited but not credited" state when the transaction completes under PostgreSQL's contract.

**Fixed lock ordering.** Whether transferring `1 → 2` or `2 → 1`, the service always runs `SELECT ... FOR UPDATE` on the smaller ID first. This prevents **circular waits caused by acquiring the two account row locks in opposite directions** within this service. It **cannot** prove the entire database is deadlock-free if other transactions use different lock orders.

**No lost updates.** Each transaction acquires row locks before reading `balance_cents`, computing new balances, and writing them back; concurrent transactions touching the same account must wait rather than overwriting based on stale data.

**No floating point for money.** Balances are `long` cents; `Math.addExact` catches overflow. Using Java `long` assumes amounts fit within the chosen integer range and that the business defines currency/scale.

**Idempotency recorded in the same transaction.** If the first attempt commits but the response to the caller is lost, the caller can resend the same UUID/payload and receive `false` instead of debiting a second time. If the first attempt rolls back, the key record also rolls back and a retry can proceed.

**Every SQL statement has a local timeout.** `setQueryTimeout` is applied before `executeQuery`/`executeUpdate` on each `PreparedStatement`, rather than using thread sleeps to simulate JDBC timeouts.

**`PreparedStatement` prevents value-level SQL injection.** Every ID, amount, and UUID is bound as a parameter; user input is never concatenated into SQL. Table/column names are fixed in source, never accepted directly from requests.

**Rollback preserves the original failure.** If `rollback()` also throws an exception, the rollback failure is attached via `addSuppressed` instead of replacing the primary `failure`.

**Connection closes via try-with-resources.** The PostgreSQL driver may leave a connection broken after network/timeout failures; the scoped block closes the session. With a pool, configure proper reset/eviction policies for unhealthy connections.

### Limitations to Understand Before Production Use

- The service assumes `DataSource` yields a fresh/clean connection per transaction like `PGSimpleDataSource` in the lesson. With a connection pool, configure session-state resets (`autoCommit`, isolation, schema, session variables) per the pool's documentation.
- `queryTimeoutSeconds` is **not** an overall deadline for the entire transfer. Because multiple statements execute, total elapsed time can exceed this timeout.
- `READ_COMMITTED` and row locks protect the illustrated business rules; cross-row predicates, aggregate reports, or more complex invariants may require different isolation levels or additional DB constraints.
- `ON CONFLICT (request_id) DO NOTHING` is PostgreSQL syntax. Other RDBMS engines need equivalent syntax/strategies and dedicated integration tests.
- If `commit()` fails due to a dropped network connection, **you cannot know for sure** whether the server committed or not. The caller must query/retry with the same idempotency key once connectivity recovers, rather than generating a fresh UUID and retrying.
- This demo has no automatic retry for deadlock/serialization failures; if added, **retry the entire transaction** a bounded number of times with the same request ID, governed by the business contract and driver SQLSTATEs.
- An error or timeout does not imply automatic rollback across all RDBMS/drivers; explicitly `rollback`/close per contract and never continue using a failed transaction as if normal.

## 8. Real Integration Tests: PostgreSQL Container + JUnit Jupiter

A mock `DataSource` only tells you whether code invoked `commit()` or `rollback()`; it **does not** prove PostgreSQL enforces constraints, transaction visibility, lock waits, or SQL dialect rules properly. Integration tests must connect to a real DB and inspect data afterward.

Save the file at `src/test/java/example/jdbc/TransferServiceTest.java`. This class uses **Testcontainers 2.x** — package `org.testcontainers.postgresql.PostgreSQLContainer` — and **JUnit 6.1.3**:

```java
package example.jdbc;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;
import org.postgresql.ds.PGSimpleDataSource;
import org.testcontainers.postgresql.PostgreSQLContainer;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.UUID;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class TransferServiceTest {
    private final PostgreSQLContainer postgres =
            new PostgreSQLContainer("postgres:17.6");

    private PGSimpleDataSource dataSource;
    private TransferService service;

    @BeforeAll
    void startDatabase() {
        postgres.start();

        dataSource = new PGSimpleDataSource();
        dataSource.setURL(postgres.getJdbcUrl());
        dataSource.setUser(postgres.getUsername());
        dataSource.setPassword(postgres.getPassword());

        service = new TransferService(dataSource, 3);
    }

    @AfterAll
    void stopDatabase() {
        postgres.stop();
    }

    @BeforeEach
    void resetSchema() throws SQLException {
        // ONLY run against an isolated test PostgreSQL container!
        try (Connection c = dataSource.getConnection();
             Statement s = c.createStatement()) {
            s.execute("DROP TABLE IF EXISTS transfer_requests");
            s.execute("DROP TABLE IF EXISTS accounts");

            s.execute("""
                    CREATE TABLE accounts (
                        id BIGINT PRIMARY KEY,
                        balance_cents BIGINT NOT NULL
                            CHECK (balance_cents >= 0)
                    )
                    """);

            s.execute("""
                    CREATE TABLE transfer_requests (
                        request_id UUID PRIMARY KEY,
                        from_id BIGINT NOT NULL,
                        to_id BIGINT NOT NULL,
                        amount_cents BIGINT NOT NULL
                            CHECK (amount_cents > 0),
                        CHECK (from_id <> to_id)
                    )
                    """);

            s.execute("""
                    INSERT INTO accounts (id, balance_cents)
                    VALUES (1, 10000), (2, 10000)
                    """);
        }
    }

    @Test
    void commitUpdatesBothAccounts() throws SQLException {
        UUID requestId = UUID.randomUUID();

        assertTrue(service.transfer(requestId, 1, 2, 1_500));
        assertEquals(8_500L, balance(1));
        assertEquals(11_500L, balance(2));
        assertEquals(20_000L, balance(1) + balance(2));
        assertEquals(1L, requestCount());
    }

    @Test
    void insufficientFundsRollsBackEverything() throws SQLException {
        UUID requestId = UUID.randomUUID();

        assertThrows(IllegalArgumentException.class,
                () -> service.transfer(requestId, 1, 2, 50_000));

        assertEquals(10_000L, balance(1));
        assertEquals(10_000L, balance(2));
        assertEquals(0L, requestCount());
    }

    @Test
    void failureOnSecondUpdateRollsBackFirstUpdate()
            throws SQLException {
        // Force a real failure on the destination account UPDATE
        // after the source account has been UPDATED in the open transaction.
        try (Connection c = dataSource.getConnection();
             Statement s = c.createStatement()) {
            s.execute("""
                    ALTER TABLE accounts
                    ADD CONSTRAINT test_balance_ceiling
                    CHECK (balance_cents <= 12000)
                    """);
        }

        UUID requestId = UUID.randomUUID();
        assertThrows(SQLException.class,
                () -> service.transfer(requestId, 1, 2, 3_000));

        // Without rollback, account 1 could remain at 7000.
        assertEquals(10_000L, balance(1));
        assertEquals(10_000L, balance(2));
        assertEquals(0L, requestCount());
    }

    @Test
    void sameRequestIsAppliedOnlyOnce() throws SQLException {
        UUID requestId = UUID.randomUUID();

        assertTrue(service.transfer(requestId, 1, 2, 800));
        assertFalse(service.transfer(requestId, 1, 2, 800));

        assertEquals(9_200L, balance(1));
        assertEquals(10_800L, balance(2));
        assertEquals(1L, requestCount());
    }

    @Test
    void sameKeyWithDifferentPayloadIsRejected()
            throws SQLException {
        UUID requestId = UUID.randomUUID();

        assertTrue(service.transfer(requestId, 1, 2, 500));
        assertThrows(IllegalArgumentException.class,
                () -> service.transfer(requestId, 1, 2, 600));

        assertEquals(9_500L, balance(1));
        assertEquals(10_500L, balance(2));
        assertEquals(1L, requestCount());
    }

    @Test
    void concurrentOppositeTransfersKeepConsistentBalances()
            throws Exception {
        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {

            var forward = executor.submit(() ->
                    service.transfer(UUID.randomUUID(), 1, 2, 200));
            var backward = executor.submit(() ->
                    service.transfer(UUID.randomUUID(), 2, 1, 100));

            assertTrue(forward.get(10, TimeUnit.SECONDS));
            assertTrue(backward.get(10, TimeUnit.SECONDS));
        }

        assertEquals(9_900L, balance(1));
        assertEquals(10_100L, balance(2));
        assertEquals(20_000L, balance(1) + balance(2));
        assertEquals(2L, requestCount());
    }

    @Test
    void queryTimeoutCancelsLongRunningPostgresStatement()
            throws SQLException {
        try (Connection c = dataSource.getConnection();
             Statement s = c.createStatement()) {

            s.setQueryTimeout(1);
            // pg_sleep is a PostgreSQL-specific function, used intentionally.
            SQLException error = assertThrows(SQLException.class,
                    () -> s.execute("SELECT pg_sleep(4)"));

            assertNotNull(error.getSQLState());
        }
    }

    private long balance(long accountId) throws SQLException {
        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(
                     "SELECT balance_cents FROM accounts WHERE id = ?")) {
            ps.setLong(1, accountId);
            try (ResultSet rs = ps.executeQuery()) {
                assertTrue(rs.next(), "Account missing in test");
                return rs.getLong(1);
            }
        }
    }

    private long requestCount() throws SQLException {
        try (Connection c = dataSource.getConnection();
             Statement s = c.createStatement();
             ResultSet rs = s.executeQuery(
                     "SELECT COUNT(*) FROM transfer_requests")) {
            assertTrue(rs.next());
            return rs.getLong(1);
        }
    }
}
```

### What the Tests Actually Verify

| Test | Expected DB State | Failure Type Covered |
|---|---|---|
| `commitUpdatesBothAccounts` | 8,500 + 11,500 = 20,000, 1 request | Successful transaction commit |
| `insufficientFundsRollsBackEverything` | Both accounts remain 10,000, 0 requests | Business exception must roll back |
| `failureOnSecondUpdateRollsBackFirstUpdate` | Both accounts remain 10,000, 0 requests | Database CHECK constraint fails second UPDATE |
| `sameRequestIsAppliedOnlyOnce` | 800 transferred exactly once | Post-commit idempotency |
| `sameKeyWithDifferentPayloadIsRejected` | No second transfer | Prevents UUID reuse with different payload |
| `concurrentOppositeTransfersKeepConsistentBalances` | 9,900 + 10,100 = 20,000, 2 requests | Row locking + concurrent transactions |
| `queryTimeoutCancelsLongRunningPostgresStatement` | SQL cancelled by driver/server on timeout; data unchanged | JDBC statement timeout on PostgreSQL driver |

**Important detail on the timeout test:** PostgreSQL and pgJDBC may throw `SQLException` with a cancellation SQLSTATE (typically `57014`); **do not force every driver to return the exact same Java exception subtype** or message. The test only asserts a valid SQL error occurs when running `pg_sleep(4)` with a 1-second query timeout; add duration or specific SQLSTATE assertions once the driver, version, and CI environment are pinned.

The test class uses `@TestInstance(PER_CLASS)` to manage one container for the class; `@BeforeEach` resets data so each test begins with a clean state. **Do not enable parallel execution for tests sharing this schema**, because `@BeforeEach` runs `DROP/CREATE` before each test. When parallelizing tests, use a separate schema/database per test or equivalent isolation.

### Why Is It Called an Integration Test?

- Actually opens and closes **PostgreSQL sessions**.
- Actually executes `INSERT`, `SELECT ... FOR UPDATE`, `UPDATE`, and `COMMIT/ROLLBACK`.
- Actually catches `CHECK` constraints inside the database.
- Exercises isolation/row locks across **two connections** supplied by `PGSimpleDataSource`.
- Exercises `Statement.setQueryTimeout` against a real driver and database.

Mock-based unit tests remain useful for input validation or pure policy logic, but **do not replace** the checks above.

## 9. Running the Integration Test Suite

Once all files and a Java 27-compatible Gradle Wrapper are set up in the learner's project:

```bash
java --version
./gradlew --version
./gradlew test
```

On Windows PowerShell:

```powershell
.\gradlew.bat test
```

Gradle stores test results under `build/test-results/test` and HTML reports under `build/reports/tests/test` under standard defaults. The `TransferServiceTest.java` filename with the `Test` suffix lets test discovery detect it; the class uses JUnit Jupiter's `@Test`.

**These commands are for learners/CI**, not commands executed while authoring this lesson. Per the Java-learning project's Worker task, this authoring step **does not create a side project, run Gradle/tests, or perform the specialist Content QA pass**.

### When Testcontainers Fails to Start

Common non-JDBC issues:

- Docker/container runtime is not running or the account lacks permissions.
- Image `postgres:17.6` cannot be pulled due to proxy/registry/network restrictions.
- The CI environment forbids Testcontainers from accessing the container runtime.
- Missing `org.postgresql:postgresql` driver despite having the Testcontainers module.
- Mismatch between Testcontainers 1.x and 2.x artifact coordinates or package imports.
- Gradle wrapper is too old to run on JDK 27.

**Never "fix" Testcontainers failures by pointing tests at a production DB.** Keep test databases separate, use credentials restricted strictly to the test environment, and control network/registry access. If a build environment lacks a container runtime, provision a managed equivalent test environment; never report "integration test PASS" based on mocks.

## 10. JDBC Timeouts: At Least Five Distinct Layers

An HTTP request with a 5-second deadline may need to borrow a connection, wait for locks, execute multiple SQL statements, commit, and serialize a response. Setting `Statement.setQueryTimeout(3)` alone does not guarantee the entire workflow finishes within 5 seconds.

| Timeout Kind | Common API/Config | Scope | When Expired |
|---|---|---|---|
| **Pool acquisition timeout** | Connection pool setting | Time waiting to borrow an idle connection | Pool rejects/warns per implementation |
| **Login/connect timeout** | `DataSource.setLoginTimeout`, pgJDBC `loginTimeout`/`connectTimeout` | DB handshake/connection setup | Connection creation fails; driver-specific |
| **Query timeout** | `Statement.setQueryTimeout(seconds)` | `execute`/`executeQuery`/`executeUpdate` of a single statement | Driver attempts to cancel SQL, typically `SQLException` |
| **Server statement/lock timeout** | PostgreSQL `statement_timeout`/`lock_timeout` | Server caps execution or lock waiting | PostgreSQL cancels statement with matching SQLSTATE |
| **Network/socket timeout** | JDBC `Connection.setNetworkTimeout`, pgJDBC `socketTimeout` | Waiting for DB response at socket/network level | Connection may be marked broken/closed |
| **Business deadline** | `Duration`/`System.nanoTime()`, cancellation policy | Entire workflow, retries, DB, and caller response | Application decides to reject/cancel/reconcile |

### `Statement.setQueryTimeout` Has Specific Semantics

```java
try (Connection c = dataSource.getConnection();
     PreparedStatement ps = c.prepareStatement(
             "SELECT balance_cents FROM accounts WHERE id = ?")) {
    ps.setQueryTimeout(3);  // seconds
    ps.setLong(1, 1L);
    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            System.out.println(rs.getLong(1));
        }
    }
}
```

- `0` means no **statement** limit; negative values are invalid.
- JDBC drivers must apply query timeout to `execute`/`executeQuery`/`executeUpdate` per contract; cancellation success and exact exceptions depend on driver and DB.
- Some drivers also apply timeouts while reading `ResultSet`, but **never assume** all drivers do so.
- `setQueryTimeout(3)` across **five consecutive statements** does not equal a **3-second** deadline for the whole transaction.
- If a timeout hits mid-transaction, follow the rollback/close flow shown in the service; never blindly retry just the last statement while discarding earlier SQL decisions.

### PostgreSQL Server-Side Timeouts

Within a PostgreSQL transaction, specific policies can be applied:

```sql
SET LOCAL lock_timeout = '800ms';
SET LOCAL statement_timeout = '3s';
```

`SET LOCAL` is used **inside a transaction** and applies only for the duration of the current transaction. In the demo, JDBC query timeout is still applied per statement. In production, define **which mechanism owns** each bound: set `lock_timeout` shorter than `statement_timeout` if you want to distinguish lock waits from long-running queries. Avoid configuring conflicting timeouts that obscure root causes.

PostgreSQL's `statement_timeout` is not the same concept as client connection-wait time or the deadline of a multi-transaction workflow.

### Network Timeout Has Stronger Impact

Per JDBC `Connection.setNetworkTimeout(executor, milliseconds)`, when network wait exceeds the limit, the driver may mark the connection **closed and unusable**. It is a safeguard against prolonged network partitions, not a routine substitute for query timeouts. The supplied executor must be functional and have a managed lifecycle.

With pgJDBC, connection properties `connectTimeout`, `socketTimeout`, and `cancelSignalTimeout` serve distinct purposes. `socketTimeout` can sever the connection; `cancelSignalTimeout` governs sending cancel requests over a separate connection. When configuring them, consult the docs for the **exact driver version** deployed and test network faults in an isolated environment.

## 11. Timeouts, Cancellation, and Ambiguous Commit Outcomes

A transfer request may finish on the server right before the network connection drops. From the caller's side, merely seeing an exception is **not enough to conclude the money did not move**:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as TransferService
    participant D as PostgreSQL
    C->>S: transfer(requestId=X)
    S->>D: BEGIN, UPDATE accounts, INSERT request X
    S->>D: COMMIT
    D->>D: Transaction committed
    D--xS: Connection lost before acknowledgment
    S-->>C: SQLException / outcome unknown
    Note over C,D: Retry with same requestId X, do not generate a new UUID
    C->>S: transfer(requestId=X)
    S->>D: Query idempotency record X
    D-->>S: Already applied
    S-->>C: false (no double transfer)
```

This is an **illustrative model of ambiguous commit state**, not a guarantee that every server/driver exhibits this exact packet sequence. Key takeaways:

- A timeout or `SQLException` before the caller receives a response **does not mean** the server rolled back.
- If the first transaction committed while the acknowledgment was lost, generating a **new UUID** and retrying risks duplicating side effects.
- Keep `requestId` consistent across retries; lookup/replay in a fresh transaction can determine state after recovery.
- Across multiple systems or non-DB side effects, in-DB idempotency alone is **insufficient**; use outbox/saga or purposeful coordination protocols.
- Never automatically retry every `SQLException`. Some failures indicate invalid input, constraint violations, or logic bugs that must be fixed, not transient faults.

### `Future.cancel(true)` Is Not "SQL Rollback"

If wrapping a JDBC call in `ExecutorService.submit` and calling `future.cancel(true)`, Java may **interrupt the thread**, yet a blocking driver/JDBC call is **not required** to respond like `Thread.sleep`. Never treat a cancelled `Future` as proof that the database rolled back.

When cross-thread query cancellation is needed, JDBC offers `Statement.cancel()`, though the driver/DB may not support it or may not cancel instantaneously. More durable operations rely on **query/DB server timeouts**, connection management, and explicit policies for indeterminate states after network errors.

## 12. Isolation Levels and Preserving Invariants Under Concurrency

JDBC `Connection.setTransactionIsolation(...)` supports constants such as `READ_COMMITTED`, `REPEATABLE_READ`, and `SERIALIZABLE` depending on DB/driver capabilities. Exact isolation and row-lock contracts still depend on the database.

| Isolation Level | General Goal | Notes |
|---|---|---|
| `READ_COMMITTED` | No dirty reads; PostgreSQL acquires a fresh snapshot per statement | Read-modify-write operations need explicit locking/atomic updates |
| `REPEATABLE_READ` | Keeps read consistency within a transaction per DB rules | PostgreSQL uses specific snapshot semantics; may raise serialization failures |
| `SERIALIZABLE` | DB strives for results equivalent to a serial schedule under its model | Can abort transactions with SQLSTATE `40001` for full-transaction retry |
| `READ_UNCOMMITTED` | Constant exists in JDBC, but actual DB semantics vary | PostgreSQL treats it as `READ_COMMITTED`; never assume dirty reads |

In `TransferService`, we choose **PostgreSQL READ COMMITTED + `SELECT ... FOR UPDATE`** to lock the two rows directly. Doing only:

```text
T1: SELECT balance = 10000
T2: SELECT balance = 10000
T1: UPDATE balance = 9000
T2: UPDATE balance = 9500  <-- overwrites T1's decision
```

can lose updates because both compute from stale snapshots. `SELECT ... FOR UPDATE` holds row locks for the transaction so subsequent read-write transactions wait for the earlier one.

### Lock Ordering Reduces Deadlock Risk

Suppose two tasks:

- T1 transfers `1 → 2`.
- T2 transfers `2 → 1`.

If locks are acquired in transfer direction, T1 may hold account 1 waiting for 2 while T2 holds account 2 waiting for 1. Because the service always locks `min(ID)` before `max(ID)`, it avoids circular waits **across pairs of account locks**.

This is not an absolute guarantee against every database deadlock: triggers, foreign keys, index locks, or unrelated transactions can lock resources in different orders. When encountering PostgreSQL SQLSTATE `40P01`, inspect lock graphs and enforce controlled retry policies.

### Retrying Serialization/Deadlock Failures Must Start a New Transaction

PostgreSQL uses `40001` for `serialization_failure` and `40P01` for `deadlock_detected`. For retryable errors, **never** repeat only the last `UPDATE`:

1. Roll back the failed transaction.
2. Close broken connections or return them to the pool per policy.
3. Open a **fresh** transaction.
4. Re-read data/locks and rerun the **entire decision logic**.
5. Keep the same idempotency key.
6. Enforce a retry cap, backoff/jitter, and overall deadline.

Never unconditionally retry `23514` (CHECK violation), `23503` (foreign key), or `23505` (unique violation); classify whether it is a business error, idempotency hit, or transient conflict.

## 13. A Single Transaction Cannot Span Multiple Connections

Structurally wrong:

```java
try (Connection first = dataSource.getConnection();
     Connection second = dataSource.getConnection()) {
    // Debit and credit on 2 connections do not share a local transaction.
    // first.commit() DOES NOT cover statements run on second.
}
```

Even when both connections target the **same PostgreSQL server**, they are two distinct database sessions with independent transactions. `commit`/`rollback` on one session does not affect the other.

With a local transaction:

```text
Controller
  └── TransferService.transfer()
        └── Connection c (owner)
              ├── SELECT account 1 FOR UPDATE
              ├── SELECT account 2 FOR UPDATE
              ├── INSERT transfer_requests
              ├── UPDATE account 1
              ├── UPDATE account 2
              └── COMMIT or ROLLBACK
```

When designing multiple DAO classes, pass `Connection c` into internal repository/DAO methods, or use a supported transaction manager; never let individual DAOs call `getConnection()` and commit independently when they must participate in **one** business transaction.

### Do Not Treat a Local Database Transaction as a Distributed Transaction

If an operation also sends an email, makes an HTTP call, or publishes a Kafka event, those side effects **do not roll back** with JDBC. If the email succeeds and the DB rolls back, the systems diverge. In real integrations, consider transactional outbox, eventual consistency, or sagas; avoid making outbound HTTP calls while holding database row locks whenever possible.

## 14. `SQLException`, SQLSTATE, and Suppressed Exceptions

In JDBC, `SQLException` can carry:

- `getSQLState()`: standard/driver-specific status code.
- `getErrorCode()`: vendor error code.
- `getNextException()`: chained related exceptions from the driver.
- `getCause()` and `getSuppressed()`: Java root cause and suppressed errors.

Controlled inspection example:

```java
static void logSqlException(SQLException error) {
    for (SQLException current = error;
         current != null;
         current = current.getNextException()) {

        System.err.println("SQLSTATE=" + current.getSQLState()
                + ", errorCode=" + current.getErrorCode());
    }
}
```

This snippet is for diagnostic tooling—**never log raw SQL, passwords, tokens, or PII values** from real applications. PostgreSQL's official documentation groups SQLSTATEs into classes such as `08xxx` (connection exceptions), `23xxx` (integrity constraint violations), `40xxx` (transaction rollback), and `57xxx` (operator intervention/cancellation).

| Common PostgreSQL SQLSTATE | Interpretation | Preliminary Action |
|---|---|---|
| `23514` | Check violation | Business/schema invalid; do not retry immediately |
| `23505` | Unique violation | May be duplicate request/key; verify |
| `40001` | Serialization failure | Retry **entire transaction** if idempotent |
| `40P01` | Deadlock detected | Bounded whole-transaction retry when appropriate |
| `57014` | Query cancelled, including server query timeout | Check timeout budget/cancel policy, roll back |
| `08xxx` | Connection problem | Commit state may be unknown; reconcile by request ID |

Do not rely solely on **message text**, which varies by locale, driver version, and database. Conversely, do not treat SQLSTATE alone as sufficient for every retry decision; consider operation type and idempotency as well.

### Rollback Can Fail — Preserve the Initial Error

If SQL fails and aborts the transaction while the network also drops before `rollback()`, rollback itself may throw `SQLException`. Pattern in the service:

```java
catch (SQLException | RuntimeException failure) {
    try {
        connection.rollback();
    } catch (SQLException rollbackFailure) {
        failure.addSuppressed(rollbackFailure);
    }
    throw failure;
}
```

The caller still sees the **initial cause**, while debugging retains the rollback failure. Closing the connection via try-with-resources can also attach close errors as suppressed exceptions if a primary exception is already propagating.

If `commit()` throws an exception, calling `rollback()` afterward **does not verify** that commit failed: server state may be indeterminate. Hence, an idempotency/reconciliation strategy is essential rather than assuming "rollback succeeded" means commit never happened.

## 15. Connection Pools: Performance, Ownership, and Transaction Leakage

`PGSimpleDataSource` opens a new connection per call; this is appropriate for learning and integration tests, but suboptimal for an API serving hundreds of concurrent requests. A production service typically uses a **pooled `DataSource`** managed by a framework or maintained library.

When using a pool, manage:

| Setting | Meaning | Misconfiguration Risk |
|---|---|---|
| Maximum pool size | Maximum physical DB connections | Too large overwhelms DB; too small lengthens queues |
| Connection acquisition timeout | Time caller waits to borrow a connection | Requests stall even when SQL is fast |
| Idle/max lifetime | Reuse and rotate aging connections | Stale sessions, unexpected closed sockets |
| Validation | Verify connection is still usable | Borrowing connections already closed by server/network |
| Auto-commit reset | Restore default session state after transaction | Next request accidentally joins wrong transaction |
| Isolation/schema/read-only reset | Clear side effects from previous request | Reading wrong schema or unexpected isolation |
| Leak detection/metrics | Detect unreturned connections | Pool exhaustion stalls all requests |

**Never** create a new pool per transfer. Share the configured `DataSource`, and have each request borrow a `Connection` briefly and close (return) it in `finally`/try-with-resources.

### Transaction Ownership Directly Drives State Reset

In `TransferService`, we call `connection.setTransactionIsolation(...)` and `setAutoCommit(false)`. With `PGSimpleDataSource`, a new physical connection is created per operation and closed afterward. If replaced by a pool, ensure the pool **knows about and resets session state**, or apply a proper transaction-manager pattern to:

1. Never return a connection with an open transaction to the pool.
2. Never let a previous caller's `autoCommit=false` affect the next caller.
3. Reset isolation, schema, read-only, and modified session properties.
4. Evict connections that are broken or cannot be rolled back safely.
5. Never hand out a connection in an unknown state to the next request.

Never blindly call `setAutoCommit(true)` in `finally` unless you know the transaction has already ended: per JDBC, switching from false to true can **commit an active transaction**. That is a serious anti-pattern when cleaning up an error.

## 16. Security: SQL Injection, Secrets, and Database Privileges

`PreparedStatement` with parameters prevents SQL injection through **values**:

```java
String sql = "SELECT balance_cents FROM accounts WHERE id = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, accountId);
    // execute and consume ResultSet as in the service.
}
```

Do not write:

```java
// Wrong: concatenating user input into SQL.
String sql = "SELECT * FROM accounts WHERE id = " + userInput;
```

This lesson uses only fixed SQL identifiers; if a tool must construct dynamic table/column names, `?` placeholders **cannot** represent identifiers. Use a **structural allowlist** and dialect-appropriate quoting rather than raw input concatenation.

Other vital controls:

- Use a **least-privilege** database user: CRUD on required tables only; do not grant `SUPERUSER`/DDL to the runtime account.
- Separate the **schema migration** user from the application runtime user.
- Never log raw SQL containing sensitive data, passwords, or JDBC URLs with embedded credentials.
- Retrieve secrets from a vault or protected deployment config; never hardcode production passwords in source or test fixtures.
- Enable TLS and verify the PostgreSQL server identity per policy (never use `sslmode=disable` to "fix" real-environment issues).
- Enforce business-level authorization: is the caller permitted to debit this account? `requestId` is **not a credential**.
- For multi-tenant services, include tenant ID in query predicates/keys and schemas to prevent cross-tenant transfers.
- Limit and monitor transaction rates, query load, amounts, and retry frequency; connection pooling and virtual threads do not automatically shield the database from overload.

In this lesson, the test database and credentials provisioned by Testcontainers live in an isolated environment; there is **no reason** to run `resetSchema()` against a non-test database.

## 17. Schema Migrations and Differences Between Demo and Production

In the integration test, `@BeforeEach` runs `DROP TABLE`/`CREATE TABLE` to establish a clean state on an isolated container. In production, **never** invoke this kind of reset on service startup.

Instead, use a maintained migration tool (such as Flyway or Liquibase where appropriate), following these principles:

1. Version, review, and compatibility-check all migrations.
2. Separate DDL execution privileges from application runtime privileges.
3. Run migrations as part of the release workflow, not racing across multiple app instances.
4. Design schema rollouts so old and new app versions can coexist (expand/migrate/contract).
5. Test migrations against representative data copies with a sound rollback plan.
6. Account for index/constraint build times, DDL locking, and production impact.
7. When adding a unique key for idempotency, account for historical data, existing duplicates, and transition handling.

**Do not** use the demo schema as a complete accounting ledger: the `transfer_requests` table currently stores request IDs and payloads to prevent replay, not an immutable double-entry audit ledger. Production designs need transaction IDs, business statuses, timestamps, reconciliation, events/outbox, and strict access controls.

## 18. Observability: Knowing What Transactions Did Without Leaking Data

Instrumentation should separate:

- **Connection acquisition latency**: waiting on the DataSource/pool.
- **Transaction duration**: from transaction start to commit/rollback.
- **Query/lock wait duration**: per statement and blocking time.
- **Outcome**: newly committed / already applied / business rejected / DB failure / retryable failure / outcome unknown.
- **SQLSTATE**: record status codes and categories, avoiding raw SQL containing input.
- **Rollback failures**: record suppressed exceptions and connection state where possible.
- **Pool usage**: active, idle, pending, timeouts, leaks.
- **DB indicators**: deadlocks, long-running transactions, slow queries, WAL/disk, connection count.

Measuring duration **from the caller's side**:

```java
long startedNanos = System.nanoTime();

try {
    boolean newlyApplied =
            service.transfer(requestId, fromId, toId, amountCents);
    System.out.println("newlyApplied=" + newlyApplied);
} finally {
    long elapsed = System.nanoTime() - startedNanos;
    System.out.println("transferElapsedMillis="
            + elapsed / 1_000_000.0);
}
```

`service` and parameters in this snippet are already configured at the caller. Do not use `System.currentTimeMillis()` to measure durations within a process when immunity to wall-clock adjustments is needed. `System.nanoTime()` is suited for measuring elapsed durations.

**Never log real account numbers, tokens, or customer UUID request IDs to public logs.** When tracing across services, use correlation IDs/trace contexts governed by appropriate access controls and retention limits; request IDs themselves may still be protected data.

## 19. Protecting the Overall Business Deadline

`Statement.setQueryTimeout(3)` enforces a cap per **individual** statement per the JDBC contract; a transaction executing 5 statements can take longer than 3 seconds. APIs with SLAs need an overall budget policy.

A simple approach computes **remaining budget** from a monotonic clock:

```java
long started = System.nanoTime();
long budgetNanos =
        java.time.Duration.ofSeconds(8).toNanos();

long elapsedNanos = System.nanoTime() - started;
long remainingNanos = budgetNanos - elapsedNanos;

if (remainingNanos <= 0) {
    throw new IllegalStateException("Business deadline exceeded");
}
```

This is a **budget-measurement pattern**, not a full rewrite of `TransferService`. In an advanced version:

- Callers pass an explicit deadline/budget.
- Before each blocking operation, compute remaining time (avoiding excessive rounding up).
- Pool acquisition, DB statements, and retries must draw from the remaining budget.
- Never start a new transaction if the deadline has already expired.
- On timeout, rollback/close must still run safely, even if slightly exceeding the initial budget.
- If side effects committed while the response timed out, return an indeterminate status and reconcile via request ID rather than assuming it never ran.

**A Java deadline does not automatically cancel running SQL.** Combine DB query/server/network timeouts with supported cancellation mechanisms rather than merely checking `if (elapsed > budget)` after a SQL call has already blocked indefinitely.

## 20. Common Pitfalls When Testing JDBC

### 20.1. Only Checking Mock `Connection.commit()`

Mocks verify a method was invoked; they do not prove DB constraints, transaction atomicity, or row locks. Use unit tests for pure logic and integration tests against a real DB for database behavior.

### 20.2. Each DAO Opening and Closing Its Own Connection

Statements thought to share a transaction actually run on separate sessions. Place the transaction boundary at the service/transaction manager and pass the same connection.

### 20.3. Forgetting `setAutoCommit(false)`

Two `UPDATE` statements may commit independently, breaking invariants if the second statement fails.

### 20.4. Catching Only `SQLException` and Missing Runtime Exceptions

Business validation, `Math.addExact`, or mappers can throw runtime exceptions mid-transaction. The demo catches `SQLException | RuntimeException` to trigger rollback.

### 20.5. Rollback Failure Masking the Original Exception

Use `addSuppressed`, while ensuring the connection is closed or evicted by the pool if the session is unhealthy.

### 20.6. Using `double` for Money

Binary floating-point introduces rounding errors on many decimal values. Use integer minor units per currency or `BigDecimal` with explicit scale/rounding policies.

### 20.7. Treating `Statement.setQueryTimeout` as a Whole-Transaction Timeout

Each statement has its own cap. Callers and DB servers need separate deadlines/timeouts for multi-statement workflows.

### 20.8. Confusing JDBC `setNetworkTimeout` with Query Timeout

Network timeout can close the connection. Set it generously and coordinate it with pool, driver, and query timeouts; do not arbitrarily use it as the primary business limit.

### 20.9. Catching an Exception and Retrying with a New UUID

If the initial commit succeeded while the client lost the acknowledgment, retrying with a new key can debit money twice.

### 20.10. Retrying Only the Last SQL Statement of a Failed Transaction

For serialization/deadlock failures, **roll back and rerun the entire transaction logic** with fresh reads and a retry cap.

### 20.11. Sharing One `Connection` Across Two Virtual Threads

Lightweight virtual threads do not make a JDBC connection thread-safe; a shared mutable connection can scramble transaction/session state. Each task must borrow its own connection.

### 20.12. Running Integration-Test `DROP TABLE` Against a Real DB

This reset technique is strictly for isolated, managed test containers. Production requires versioned migrations and runtime accounts without DDL privileges.

### 20.13. Running Tests in Parallel Against the Same Reset Schema

Tests can drop each other's tables when `@BeforeEach` runs concurrently. Isolate schemas/databases per test or disable parallelism in the demo scope.

### 20.14. Assuming In-Memory H2 Tests Substitute for PostgreSQL

H2 is useful for fast SQL checks, yet PostgreSQL has distinct `ON CONFLICT`, `FOR UPDATE`, SQLSTATE, isolation, and locking behavior. Release integration tests must include the **actual target RDBMS/dialect**.

### 20.15. Dropping `PreparedStatement` Parameterization for "Easier Debugging"

Concatenating SQL from input opens SQL injection risks and hurts query parsing/plan caching. Keep parameters and log safe metadata instead.

## 21. Test Case Coverage Matrix

| Case | Expected Result | Reference |
|---|---|---|
| Transfer 1,500 cents | A=8,500, B=11,500; 1 request | `commitUpdatesBothAccounts` |
| Transfer exceeding balance | A/B unchanged; 0 requests | `insufficientFundsRollsBackEverything` |
| DB constraint fails on second UPDATE | First UPDATE also rolled back; 0 requests | `failureOnSecondUpdateRollsBackFirstUpdate` |
| Resend same UUID and payload | Second call returns false, balances unchanged | `sameRequestIsAppliedOnlyOnce` |
| Same UUID, different payload | Rejected, no second transfer | `sameKeyWithDifferentPayloadIsRejected` |
| Concurrent bidirectional transfers | No lost updates, total conserved | `concurrentOppositeTransfersKeepConsistentBalances` |
| `pg_sleep(4)` with 1-second query timeout | Appropriate SQL/cancellation error | `queryTimeoutCancelsLongRunningPostgresStatement` |
| Non-existent account ID | Fails and rolls back | Extension exercise |
| `long` overflow on target account | Exception and rollback | Extension exercise |
| Connection lost during commit | Outcome unknown; retry/reconcile with same UUID | Advanced fault-injection test |
| Serialization failure `40001` | Rollback and bounded whole-transaction retry | Advanced fault-injection test |
| Deadlock `40P01` | Recorded/rolled back and controlled retry | Multi-transaction/scripted test |
| Pool exhausted | Bounded wait and clear error message | Dedicated stress test |
| Repeated test runs | Independent schema/data, no leaked state | `@BeforeEach` reset |
| CI lacks container runtime | Tests do not run; **no false PASS** | CI environment check |

You do not need to cram every fault-injection scenario into a single demo class. Tests that break networks, kill database processes, or provoke deadlocks need separate fixtures and teardown/deadline guards so the test runner never hangs.

## 22. Extension Exercises

**Exercise 1 — Successful transfer.** Set up the Gradle project, create `TransferService.java` and `TransferServiceTest.java` as shown above. Run the tests on Testcontainers PostgreSQL, then adjust the transfer amount and verify both balances.

**Exercise 2 — Transaction boundaries.** Intentionally set `autoCommit=true` and trigger a failure on the second UPDATE in a **test-only** database. Observe why `rollback()` cannot undo an already-committed statement. Restore the proper design.

**Exercise 3 — Missing account.** Add an integration test transferring from ID 999 to 2 and vice versa. Assert no balances change and no `transfer_requests` row is inserted. Analyze what error type should surface through an API.

**Exercise 4 — Integer overflow.** Seed a target account near `Long.MAX_VALUE` in a test. Invoke a transfer overflowing `long`, observe `Math.addExact` throwing `ArithmeticException`, and verify rollback. Note that schema `CHECK` constraints alone do not catch Java-side overflow if checks are omitted.

**Exercise 5 — Idempotency under concurrency.** Submit two concurrent tasks with the **same UUID and same payload**. One transfer must commit while the other sees it was already applied; total balance changes by only one transfer. Next, test same UUID with a different payload.

**Exercise 6 — Query timeout.** Vary `pg_sleep` and `setQueryTimeout` in tests, record `SQLException`/SQLSTATE, and measure actual elapsed time. Explain why asserting "must finish in exactly 1000 ms" on busy CI runners is fragile.

**Exercise 7 — Server lock timeout.** In one test transaction, hold a row lock with `SELECT ... FOR UPDATE`; in another transaction, run `SET LOCAL lock_timeout = '500ms'` and attempt to lock the same row. Ensure both transactions tear down cleanly without hanging the runner.

**Exercise 8 — Raising isolation.** Compare `READ_COMMITTED` and `SERIALIZABLE` in PostgreSQL under a complex predicate contention scenario. Design a bounded retry on SQLSTATE `40001`, rerunning full logic while preserving the idempotency key.

**Exercise 9 — Transaction manager.** Split `TransferService` into a service and DAOs while ensuring the **same `Connection`** spans the entire transaction. Write a test proving the two DAOs do not commit separately.

**Exercise 10 — Pooling.** Replace `PGSimpleDataSource` with an approved connection pool. Configure max pool size, acquisition timeout, validation, and state reset. Write a test borrowing and returning connections repeatedly to verify auto-commit/isolation state does not leak across requests.

**Exercise 11 — Fault injection.** Simulate a dropped connection after the DB may have committed using an isolated network-fault test tool. Explain why the outcome is unknown, and how retrying/reconciling with the **same UUID** avoids double transfers.

**Exercise 12 — Audit/outbox.** Add an `outbox_events` table and insert an event in the **same transaction** as both UPDATEs. Post-commit, have a separate worker publish events using an idempotency key, handling redelivery. Explain why calling HTTP directly while holding row locks is risky.

**Exercise 13 — Tenant isolation.** Add a tenant ID column to tables and all SQL queries, plus authorization at the API boundary. Write negative tests proving accounts from two tenants cannot transfer across tenant boundaries.

**Exercise 14 — CI gate.** Design a pipeline running Testcontainers on a capable runner, archiving JUnit results, and blocking deployment whenever rollback/idempotency/concurrency tests fail. Add a case where the runner lacks a container runtime to confirm the pipeline **never falsely reports** all tests PASSED.

## 23. Suggested Project Structure When Scaling Up

Once the foundational lab works, code can be separated by responsibility:

```text
example.jdbc
├── api/
│   ├── TransferRequest.java
│   └── TransferResponse.java
├── application/
│   └── TransferService.java
├── persistence/
│   ├── AccountRepository.java
│   ├── TransferRequestRepository.java
│   └── JdbcTransactionRunner.java
└── infrastructure/
    ├── DataSourceConfiguration.java
    └── DatabaseMigrations.java
```

This is a **suggested architecture**, not files created in this Worker task. When splitting into separate classes:

- Keep the business transaction boundary in the **application service** or transaction runner.
- Repositories accept the `Connection` provided by the runner and **never commit/rollback/close it**.
- Return domain/DTO data; never leak `ResultSet` or `Connection` outside the scope.
- Classify exceptions cleanly: business rejections vs. SQL failures vs. unknown outcomes.
- Define timeout/retry policies at the caller/service boundary rather than letting each DAO retry SQL differently.
- Adopt a maintained connection pool and migration tool when moving to production.
- Keep real transaction integration tests even when writing unit tests with test doubles for pure logic.

### How Should an API Endpoint Handle Results?

| Service Result | Possible API Behavior | Notes |
|---|---|---|
| `true` | Return newly committed response | Log/audit safely and return transaction identifier |
| `false` | Return "already processed" for the same idempotency key | Do not return "rejected" when it actually committed earlier |
| Input/business exception | Return appropriate validation/insufficient-funds error | Do not leak SQL/schema details |
| Retryable `SQLException` | Return temporary status / schedule budgeted retry | Keep request ID, never retry indefinitely |
| `SQLException` on commit with network failure | Outcome unknown; query status again | Do not claim the transfer did not happen |
| Database constraint violation | Classify risk/invariant, alert on anomalies | Do not assume every CHECK violation is user error |

The API table above only suggests how to **translate outcomes**; it does not prescribe a mandatory standard HTTP API. In real deployments, distinguish status codes, correlation IDs, authorization checks, and response payloads per your team's approved contract.

## 24. Practice Completion Checklist

### Transactions and Correctness

- [ ] Does one business transaction use exactly **one `Connection`**?
- [ ] Is `setAutoCommit(false)` called before executing transaction statements?
- [ ] Does `commit()` run only after **all** validation and SQL succeed?
- [ ] Is `rollback()` called on SQL or runtime exceptions mid-transaction?
- [ ] If rollback also fails, is the primary cause preserved?
- [ ] Does `PreparedStatement` bind every input parameter?
- [ ] Are `ResultSet`/`Statement`/`Connection` closed according to ownership?
- [ ] Are both accounts locked and updated in a fixed order?
- [ ] Does money arithmetic use exact integer/decimal math with overflow protection?
- [ ] Are the idempotency key and updates committed/rolled back **together**?
- [ ] Are duplicate same-payload retries distinguished from UUID reuse with a different payload?

### Timeouts, Retries, and Connections

- [ ] Are query timeouts set on statements that could run long?
- [ ] Is it understood that query timeout is **not** a transaction/business deadline?
- [ ] Are pool acquisition, login/connect, and network timeouts planned for production?
- [ ] On SQL timeout, are connections/transactions handled per driver/DB contract?
- [ ] When a commit acknowledgment is lost, do you avoid retrying with a **new** request ID?
- [ ] When retrying serialization/deadlock failures, is the **entire transaction** retried with a bound?
- [ ] Does the production pool reset session state and evict broken connections?
- [ ] Are outbound HTTP calls avoided while holding database row locks wherever possible?

### Testing, Operations, and Security

- [ ] Do integration tests run against **real PostgreSQL**, not solely mocks/H2?
- [ ] Are commit, business-failure rollback, and DB-constraint rollback tested?
- [ ] Are idempotency, concurrent transfers, and timeouts tested?
- [ ] Are test databases and credentials strictly isolated from production?
- [ ] Do tests use clean schemas without racing under parallel runs?
- [ ] Are JDK/Gradle/JUnit/Testcontainers/driver versions still supported and pinned?
- [ ] Does CI avoid treating "container failed to run" as a PASS test result?
- [ ] Does the application DB account have least privilege and no DDL migration rights?
- [ ] Are metrics collected for transaction duration, timeouts, lock waits, pool, and SQLSTATE?
- [ ] Are migrations, audit/outbox, reconciliation, and security reviews planned before production?

## 25. Official References

### JDBC — Java SE 27

- [`java.sql.Connection` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/Connection.html): `setAutoCommit`, `commit`, `rollback`, isolation, `setNetworkTimeout`, and session lifecycle.
- [`java.sql.Statement` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/Statement.html): `setQueryTimeout`, `cancel`, execute semantics, and SQL timeouts.
- [`java.sql.PreparedStatement` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/PreparedStatement.html): parameter binding, SQL execution, and statement handling.
- [`java.sql.ResultSet` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/ResultSet.html): reading rows and cursor lifecycle management.
- [`java.sql.SQLException` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/SQLException.html): SQLSTATE, vendor codes, and exception chaining.
- [`javax.sql.DataSource` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/javax/sql/DataSource.html): standard JDBC connection source, login timeout.
- [`java.util.concurrent.Executors` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executors.html): virtual-thread-per-task executor used in concurrency tests.

### PostgreSQL and JDBC Driver

- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): isolation levels and visibility/locking.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): `FOR UPDATE`, row/table locks, and deadlocks.
- [PostgreSQL — Serialization Failure Handling](https://www.postgresql.org/docs/current/mvcc-serialization-failure-handling.html): whole-transaction retry for `40001`, considerations for `40P01`.
- [PostgreSQL — Runtime Configuration: Client Connection Defaults](https://www.postgresql.org/docs/current/runtime-config-client.html): `statement_timeout`, `lock_timeout`, and related settings.
- [PostgreSQL — Error Codes](https://www.postgresql.org/docs/current/errcodes-appendix.html): SQLSTATEs, especially `23514`, `23505`, `40001`, `40P01`, `57014`.
- [pgJDBC — Using the Driver](https://jdbc.postgresql.org/documentation/use/): `connectTimeout`, `loginTimeout`, `socketTimeout`, `queryTimeout`, and cancellation.
- [pgJDBC — Connection Pools and Data Sources](https://jdbc.postgresql.org/documentation/datasource/): `PGSimpleDataSource`, DataSource management, and pooling.

### Testing and Building on Java 27

- [Testcontainers — PostgreSQL Module](https://java.testcontainers.org/modules/databases/postgres/): `PostgreSQLContainer`, 2.x artifact coordinates, and usage.
- [Testcontainers — JUnit 5 / Jupiter](https://java.testcontainers.org/test_framework_integration/junit_5/): container lifecycle in tests; the lesson uses manual lifecycle management.
- [JUnit — User Guide](https://docs.junit.org/current/user-guide/): `@Test`, `@BeforeAll`, `@BeforeEach`, and assertions.
- [Gradle — Java Testing](https://docs.gradle.org/current/userguide/java_testing.html): `Test` task, test reports, and JUnit Platform.
- [Gradle — Java Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html): Gradle versions supporting running/building with Java 27.

**Conclusion:** a reliable JDBC layer in Java 27 needs more than working `SELECT`/`UPDATE` queries. It requires **explicit transaction boundaries**, a single connection per unit of work, **error-safe commit/rollback**, parameterized SQL, concurrency control via locks/isolation, and **idempotency** for indeterminate commit outcomes. Timeouts must be layered across connection, statement, network, and business deadlines rather than relying on one flag. Above all, **integration tests must verify real database state** after commit, rollback, constraint violations, timeouts, and concurrent transactions. That forms the foundation for evolving an exercise into a verifiable, production-grade data access layer.
