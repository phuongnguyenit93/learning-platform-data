# Using Real Databases in Containers for Integration Testing

> **Chapter:** JDBC Testing  
> **Scope:** Java 17+, JDBC, `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, transactions, and Testcontainers with JUnit Jupiter. Hands-on examples use **PostgreSQL** in a container to test real SQL and driver behavior rather than a simulated database.

A DAO using `PreparedStatement` can pass every unit test with a mocked `ResultSet` yet fail in deployment: PostgreSQL rejects data due to a `CHECK` constraint, the driver returns an unexpected SQLState, an `INSERT` violates a foreign key, or a rollback fails to undo two earlier writes. These failures stem from **Java ↔ JDBC driver ↔ DBMS** interactions that mocks alone cannot verify.

The solution is running **JDBC integration tests against a real containerized database**: for each test run, tooling spins up an isolated PostgreSQL instance, builds the schema, loads fixtures, executes real JDBC calls, and checks database state. Afterward, the container cleans up according to the test lifecycle.

Lesson goals:

- Distinguish unit tests, real-database integration tests, and end-to-end tests.
- Run PostgreSQL via Testcontainers, connecting with the real PostgreSQL driver and a `DataSource`.
- Provision schemas/fixtures and test CRUD, keys, constraints, and transaction commit/rollback.
- Keep tests **repeatable, independent, and isolated from production databases**.
- Understand container lifecycles, dynamic ports, migrations, connection pools, concurrency, and CI.
- Recognize what container tests **prove** and what still needs testing in other environments.

Examples use **Testcontainers Java 1.x** (`org.testcontainers.containers.PostgreSQLContainer`) and **JUnit Jupiter 5.x**. When adopting Testcontainers 2.x or newer driver versions, verify packages/artifacts and migration guides rather than copying imports blindly. Dependency versions shown here form one compatible working set for practice, **not a claim about the latest releases**.

## 1. Why Mocks or In-Memory Databases Are Not Enough

When a repository reads or writes SQL, correctness spans multiple layers:

```mermaid
flowchart LR
    A["JUnit test"] --> B["Java Service / DAO"]
    B --> C["JDBC DataSource + real driver"]
    C --> D["PostgreSQL in container"]
    D --> E["Tables, constraints, locks, transactions"]
    E --> F["Real results returned to Java"]
```

Comparison table:

| Test Type | Real Components | Best For Verifying | What It Does Not Fully Prove |
|---|---|---|---|
| **Unit tests with JDBC fakes/mocks** | Test-supplied Java logic | Branching, input validation, mapping if mock honors contract | Whether SQL is valid on real DBMS, constraints, transactions, locking |
| **Tests with H2 or non-production in-memory DB** | In-memory DBMS and driver | Quick checks of simple queries and basic repository flows | SQL dialect, isolation, indexes, generated keys, or production SQLState |
| **Integration tests with real DBMS in container** | Real JDBC driver, DBMS, schema, transactions | Parameterized SQL, CRUD, constraints, rollback, batching, partial concurrency | Production latency, data volume, topology, or real network faults |
| **End-to-end tests** | API, auth, services, DB, infrastructure | Multi-component user flows | Exact JDBC root causes without lower-level tests |

**No need to discard unit tests.** Unit tests are fast and great for pure Java logic. Integration tests add verification right at the boundary where bugs often hide: driver, SQL, DBMS, and transactions.

For example, an `INSERT` that "succeeds" in a mock might violate a `FOREIGN KEY` in real PostgreSQL. Or a repository might omit `rollback()` on an error branch while a fake connection keeps returning expected rows. Container tests catch these issues immediately.

## 2. What Does "Real Database in a Container" Mean?

A PostgreSQL container runs a **real PostgreSQL server** on a Docker-compatible runtime. It is not a JDBC API emulator or fake embedded PostgreSQL. Testcontainers is a Java library orchestrating container creation/destruction, readiness checks, and connection details for tests.

Typical components:

- **Container runtime:** Docker Engine, Docker Desktop, or a compatible runtime supported by Testcontainers.
- **Database image:** e.g., `postgres:16-alpine`, pulled from a registry and run in isolation.
- **Testcontainers:** starts containers, waits for DB readiness, maps ports, cleans up resources.
- **Real JDBC driver:** e.g., PostgreSQL JDBC `org.postgresql:postgresql`.
- **JUnit Jupiter:** orchestrates setup, test execution, and teardown.
- **Schema/migrations:** creates tables and constraints matching the target environment.

```text
Test JVM
  ├── JUnit Jupiter
  ├── Testcontainers lifecycle
  └── DAO/Service under test
        └── JDBC driver
              └── localhost:hostMappedPort (runtime-assigned)
                    └── PostgreSQL container:5432
                          ├── accounts
                          └── transfer_log
```

**Never hardcode `localhost:5432`** when using Testcontainers. Container port `5432` maps to a **different host port on each run**. Read the URL/host/port from `PostgreSQLContainer` after it starts.

Containers make environments far more consistent, yet **do not automatically make every test deterministic**. Tests can still suffer from execution ordering, shared rows, wall-clock dependencies, unclosed transactions, and concurrency races.

## 3. Environment and Dependency Setup

To follow along, you need:

1. **JDK 17+** and Maven (or Gradle equivalent).
2. Container runtime accessible to the test process and able to run PostgreSQL images.
3. Access to pull the image initially or a pre-cached local image.
4. Dependencies for JUnit Jupiter, Testcontainers PostgreSQL/JUnit integration, and the PostgreSQL JDBC driver.

Minimal `pom.xml` example for practicing with **Testcontainers 1.x**:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>edu.jdbc</groupId>
    <artifactId>jdbc-container-integration</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.testcontainers</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>1.20.6</version>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.testcontainers</groupId>
            <artifactId>postgresql</artifactId>
            <version>1.20.6</version>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.postgresql</groupId>
            <artifactId>postgresql</artifactId>
            <version>42.7.5</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

These versions are **deliberate examples**, not permanent prescriptions. Production projects should manage versions via a BOM or centralized dependency management, tracking security updates and compatibility across Testcontainers, JUnit, drivers, and JDK. Here the PostgreSQL driver uses `scope=test` because only tests use it; apps running PostgreSQL in production must declare the driver in runtime scope.

Illustrative file layout:

```text
src/
  main/java/edu/jdbc/
    TransferService.java
  test/java/edu/jdbc/
    JdbcTransferIntegrationTest.java
```

Naming tests `*Test.java` lets Maven Surefire pick them up out of the box. If you name them `*IT.java` with Maven Failsafe, configure Failsafe explicitly and run `mvn verify`; do not expect `mvn test` to run `*IT.java` files by default.

### Container Permissions in CI

Testcontainers requires **access to a container runtime** from the test process. A CI runner lacking a Docker socket or compatible API cannot launch PostgreSQL. That is an **infrastructure failure**, not an `SQLException` from your DAO.

Never configure tests to fall back to a development or production database when Docker is absent. **Fail explicitly** when the runtime is missing, or separate test profiles intentionally under strict controls.

## 4. Obtaining Dynamic URLs and Ports from the Container

A PostgreSQL container for JUnit 5 tests:

```java
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class JdbcTransferIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("jdbc_it")
            .withUsername("it_user")
            .withPassword("it_password");

    // Tests and fixtures go in the following sections.
}
```

With `@Testcontainers` and `@Container`:

- **`static` field:** one container shared across the **test class**; the Testcontainers extension starts it before test methods run and stops it per class lifecycle.
- **Instance field:** creates and stops a fresh container per test method, maximizing isolation at higher startup cost.
- **`POSTGRES.getJdbcUrl()`:** returns the running container's JDBC URL including mapped host/port.
- **`POSTGRES.getUsername()` and `getPassword()`:** test credentials, never production credentials.

One way to open a connection:

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;

try (Connection connection = DriverManager.getConnection(
        POSTGRES.getJdbcUrl(),
        POSTGRES.getUsername(),
        POSTGRES.getPassword())) {
    // Run SQL using the real PostgreSQL driver.
}
```

To mirror application architectures using `DataSource`, configure `PGSimpleDataSource` with the container's **dynamic host and port**:

```java
import org.postgresql.ds.PGSimpleDataSource;
import javax.sql.DataSource;

PGSimpleDataSource source = new PGSimpleDataSource();
source.setServerNames(new String[] { POSTGRES.getHost() });
source.setPortNumbers(
    new int[] { POSTGRES.getMappedPort(5432) }
);
source.setDatabaseName(POSTGRES.getDatabaseName());
source.setUser(POSTGRES.getUsername());
source.setPassword(POSTGRES.getPassword());

DataSource dataSource = source;
```

`PGSimpleDataSource` is a **non-pooling DataSource** shipped by the PostgreSQL JDBC driver. It works cleanly for basic repository and transaction tests. When tests examine HikariCP behavior, connection reuse, or pool exhaustion, use the **real pool** in those tests rather than substituting `PGSimpleDataSource`.

**Important:** `getMappedPort(5432)` is only valid after the container has started. Initializing `DataSource` inside `@BeforeAll` guarantees correct lifecycle ordering; never invoke `getMappedPort()` during static field construction before the extension starts the container.

## 5. Real Schema: Constraints and Transactions to Verify

This practice uses a money transfer between accounts A and B:

1. Debit A's balance **if funds are sufficient**.
2. Credit B's balance.
3. Insert a transfer record with a unique `transfer_id`.
4. Commit **all three steps**; if any step fails, roll back everything.

PostgreSQL schema:

```sql
CREATE TABLE accounts (
    account_id BIGINT PRIMARY KEY,
    balance NUMERIC(14, 2) NOT NULL CHECK (balance >= 0)
);

CREATE TABLE transfer_log (
    transfer_id UUID PRIMARY KEY,
    source_account BIGINT NOT NULL REFERENCES accounts(account_id),
    target_account BIGINT NOT NULL REFERENCES accounts(account_id),
    amount NUMERIC(14, 2) NOT NULL CHECK (amount > 0)
);
```

What to test **against real PostgreSQL**:

- `NUMERIC(14,2)` and `BigDecimal` bind and read back accurately without binary floating-point rounding via `double`.
- `CHECK (balance >= 0)`, `CHECK (amount > 0)`, `PRIMARY KEY`, and `FOREIGN KEY` are enforced by the DBMS.
- `SQLException.getSQLState()` reflects genuine PostgreSQL codes—such as `23505` for unique/primary key violations and `23514` for CHECK violations.
- Both `UPDATE`s and the `INSERT` run on **the same connection with `autoCommit=false`** so rollback reverts the whole use case.
- Committed changes become visible on **another connection**; rolled-back attempts leave zero modifications behind.

**Choosing the right DBMS is essential.** Tests on H2 may accept different syntax or transaction behavior than PostgreSQL. A PostgreSQL container tests the real engine, though you should still align major versions, extensions, collations, and settings with deployment.

## 6. Application Code Under Test: Real JDBC Service

The service below has **zero knowledge of Testcontainers**. It depends only on `javax.sql.DataSource`, uses parameterized `PreparedStatement` queries, and manages local transactions. Thus **the exact same implementation** runs in both production and integration tests.

```java
package edu.jdbc;

import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;
import java.util.UUID;
import javax.sql.DataSource;

public final class TransferService {
    private final DataSource dataSource;

    public TransferService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void transfer(
            UUID transferId,
            long sourceAccount,
            long targetAccount,
            BigDecimal amount
    ) throws SQLException {
        Objects.requireNonNull(transferId, "transferId");
        Objects.requireNonNull(amount, "amount");

        if (sourceAccount == targetAccount
                || amount.signum() <= 0
                || amount.scale() > 2) {
            throw new IllegalArgumentException(
                "Invalid transfer request"
            );
        }

        try (Connection connection = dataSource.getConnection()) {
            // Example manages its own local JDBC transaction.
            if (!connection.getAutoCommit()) {
                throw new SQLException(
                    "Expected a fresh auto-commit connection"
                );
            }

            connection.setAutoCommit(false);
            boolean transactionEnded = false;
            Throwable primaryFailure = null;

            try {
                int debited = updateBalance(
                    connection,
                    """
                    UPDATE accounts
                    SET balance = balance - ?
                    WHERE account_id = ? AND balance >= ?
                    """,
                    sourceAccount, amount, true
                );
                if (debited != 1) {
                    throw new IllegalStateException(
                        "Source account missing or insufficient balance"
                    );
                }

                int credited = updateBalance(
                    connection,
                    """
                    UPDATE accounts
                    SET balance = balance + ?
                    WHERE account_id = ?
                    """,
                    targetAccount, amount, false
                );
                if (credited != 1) {
                    throw new IllegalStateException(
                        "Target account missing"
                    );
                }

                insertTransfer(
                    connection, transferId, sourceAccount,
                    targetAccount, amount
                );

                connection.commit();
                transactionEnded = true;

            } catch (SQLException | RuntimeException failure) {
                primaryFailure = failure;

                try {
                    connection.rollback();
                    transactionEnded = true;
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }

                throw failure;

            } finally {
                // Never re-enable auto-commit after a failed rollback:
                // setAutoCommit(true) may commit an unresolved transaction.
                if (transactionEnded) {
                    try {
                        connection.setAutoCommit(true);
                    } catch (SQLException resetFailure) {
                        if (primaryFailure != null) {
                            primaryFailure.addSuppressed(resetFailure);
                        } else {
                            throw resetFailure;
                        }
                    }
                }
            }
        }
    }

    private static int updateBalance(
            Connection connection,
            String sql,
            long accountId,
            BigDecimal amount,
            boolean checkAvailable
    ) throws SQLException {

        try (PreparedStatement statement =
                 connection.prepareStatement(sql)) {

            statement.setBigDecimal(1, amount);
            statement.setLong(2, accountId);

            if (checkAvailable) {
                statement.setBigDecimal(3, amount);
            }
            return statement.executeUpdate();
        }
    }

    private static void insertTransfer(
            Connection connection,
            UUID transferId,
            long sourceAccount,
            long targetAccount,
            BigDecimal amount
    ) throws SQLException {

        String sql = """
            INSERT INTO transfer_log (
                transfer_id, source_account, target_account, amount
            ) VALUES (?, ?, ?, ?)
            """;

        try (PreparedStatement statement =
                 connection.prepareStatement(sql)) {

            statement.setObject(1, transferId);
            statement.setLong(2, sourceAccount);
            statement.setLong(3, targetAccount);
            statement.setBigDecimal(4, amount);

            if (statement.executeUpdate() != 1) {
                throw new SQLException(
                    "Transfer log insert did not affect one row"
                );
            }
        }
    }
}
```

Key observations:

- `TransferService` imports neither Testcontainers nor JUnit; it uses only JDBC and `DataSource`.
- Every `PreparedStatement` closes via `try-with-resources`; the service owns the `Connection`.
- The debit includes `balance >= ?` at the SQL level to guard against negative balances under concurrency; the DBMS also enforces `CHECK`.
- If `insertTransfer()` fails **after both UPDATEs succeeded**, the service rolls back all three steps.
- `transfer_id` is constrained unique by `PRIMARY KEY`. On retries, callers must keep a **stable ID** and reconcile state if commit outcomes are unclear; this sample does not yet implement a full idempotency protocol.

**Limitations:** the service assumes `DataSource` supplies connections with `autoCommit=true` and owns the local transaction itself. Under framework/JTA-managed transactions, do not disable auto-commit or commit independently like this; join the transaction manager instead. If connectivity drops during `commit()`, subsequent `rollback()` cannot always prove the database's final state.

## 7. Complete JUnit Integration Test with Testcontainers

This example lives in `src/test/java/edu/jdbc/JdbcTransferIntegrationTest.java`. It starts PostgreSQL via Testcontainers 1.x, creates real tables in `@BeforeAll`, resets data before every test, and verifies both commit and rollback paths.

```java
package edu.jdbc;

import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.UUID;
import javax.sql.DataSource;

import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.postgresql.ds.PGSimpleDataSource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class JdbcTransferIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("jdbc_it")
            .withUsername("it_user")
            .withPassword("it_password");

    private static DataSource dataSource;
    private static TransferService service;

    @BeforeAll
    static void createSchema() throws SQLException {
        PGSimpleDataSource source = new PGSimpleDataSource();
        source.setServerNames(
            new String[] { POSTGRES.getHost() }
        );
        source.setPortNumbers(
            new int[] { POSTGRES.getMappedPort(5432) }
        );
        source.setDatabaseName(POSTGRES.getDatabaseName());
        source.setUser(POSTGRES.getUsername());
        source.setPassword(POSTGRES.getPassword());

        dataSource = source;
        service = new TransferService(dataSource);

        try (Connection connection = dataSource.getConnection();
             Statement statement = connection.createStatement()) {

            statement.execute("""
                CREATE TABLE accounts (
                    account_id BIGINT PRIMARY KEY,
                    balance NUMERIC(14, 2) NOT NULL
                        CHECK (balance >= 0)
                )
                """);

            statement.execute("""
                CREATE TABLE transfer_log (
                    transfer_id UUID PRIMARY KEY,
                    source_account BIGINT NOT NULL
                        REFERENCES accounts(account_id),
                    target_account BIGINT NOT NULL
                        REFERENCES accounts(account_id),
                    amount NUMERIC(14, 2) NOT NULL
                        CHECK (amount > 0)
                )
                """);
        }
    }

    @BeforeEach
    void resetFixture() throws SQLException {
        try (Connection connection = dataSource.getConnection();
             Statement statement = connection.createStatement()) {
            statement.execute(
                "TRUNCATE TABLE transfer_log, accounts"
            );
        }

        try (Connection connection = dataSource.getConnection();
             PreparedStatement insert = connection.prepareStatement(
                 "INSERT INTO accounts (account_id, balance) VALUES (?, ?)"
             )) {

            insert.setLong(1, 1L);
            insert.setBigDecimal(2, new BigDecimal("100.00"));
            assertEquals(1, insert.executeUpdate());

            insert.setLong(1, 2L);
            insert.setBigDecimal(2, new BigDecimal("25.00"));
            assertEquals(1, insert.executeUpdate());
        }
    }

    @Test
    void successCommitsAllSteps() throws SQLException {
        UUID transferId = UUID.randomUUID();

        service.transfer(
            transferId, 1L, 2L, new BigDecimal("10.00")
        );

        // Open ANOTHER connection to verify committed data.
        try (Connection verify = dataSource.getConnection()) {
            assertEquals(
                new BigDecimal("90.00"), balanceOf(verify, 1L)
            );
            assertEquals(
                new BigDecimal("35.00"), balanceOf(verify, 2L)
            );
            assertEquals(1, countTransfers(verify, transferId));
        }
    }

    @Test
    void insufficientBalanceRollsBack() throws SQLException {
        UUID transferId = UUID.randomUUID();

        assertThrows(
            IllegalStateException.class,
            () -> service.transfer(
                transferId, 1L, 2L, new BigDecimal("200.00")
            )
        );

        try (Connection verify = dataSource.getConnection()) {
            assertEquals(
                new BigDecimal("100.00"), balanceOf(verify, 1L)
            );
            assertEquals(
                new BigDecimal("25.00"), balanceOf(verify, 2L)
            );
            assertEquals(0, countTransfers(verify, transferId));
        }
    }

    @Test
    void duplicateTransferIdRollsBackBothUpdates()
            throws SQLException {

        UUID alreadyUsedId = UUID.randomUUID();

        // A transfer log row already committed before calling the service.
        // Fixture intentionally forces a PRIMARY KEY failure at the final step.
        try (Connection connection = dataSource.getConnection();
             PreparedStatement insert = connection.prepareStatement("""
                 INSERT INTO transfer_log (
                     transfer_id, source_account, target_account, amount
                 ) VALUES (?, 1, 2, 1.00)
                 """)) {

            insert.setObject(1, alreadyUsedId);
            assertEquals(1, insert.executeUpdate());
        }

        SQLException failure = assertThrows(
            SQLException.class,
            () -> service.transfer(
                alreadyUsedId, 1L, 2L, new BigDecimal("10.00")
            )
        );

        assertEquals("23505", failure.getSQLState());

        try (Connection verify = dataSource.getConnection()) {
            // Both UPDATEs ran BEFORE the failing INSERT,
            // yet both must be rolled back.
            assertEquals(
                new BigDecimal("100.00"), balanceOf(verify, 1L)
            );
            assertEquals(
                new BigDecimal("25.00"), balanceOf(verify, 2L)
            );
            assertEquals(1, countTransfers(verify, alreadyUsedId));
        }
    }

    @Test
    void checkConstraintIsEnforcedByRealPostgres()
            throws SQLException {

        try (Connection connection = dataSource.getConnection();
             PreparedStatement insert = connection.prepareStatement(
                 "INSERT INTO accounts (account_id, balance) VALUES (?, ?)"
             )) {

            insert.setLong(1, 3L);
            insert.setBigDecimal(2, new BigDecimal("-1.00"));

            SQLException failure = assertThrows(
                SQLException.class,
                insert::executeUpdate
            );

            assertEquals("23514", failure.getSQLState());
        }
    }

    private static BigDecimal balanceOf(
            Connection connection, long accountId
    ) throws SQLException {

        try (PreparedStatement statement = connection.prepareStatement(
                 "SELECT balance FROM accounts WHERE account_id = ?"
             )) {

            statement.setLong(1, accountId);

            try (ResultSet result = statement.executeQuery()) {
                assertTrue(result.next(), "Account must exist");
                return result.getBigDecimal("balance");
            }
        }
    }

    private static int countTransfers(
            Connection connection, UUID transferId
    ) throws SQLException {

        try (PreparedStatement statement = connection.prepareStatement(
                 "SELECT COUNT(*) FROM transfer_log WHERE transfer_id = ?"
             )) {

            statement.setObject(1, transferId);

            try (ResultSet result = statement.executeQuery()) {
                assertTrue(result.next());
                return result.getInt(1);
            }
        }
    }
}
```

**No pre-running PostgreSQL server is needed.** Once a container runtime is available, the extension starts the container; `@BeforeAll` reads the allocated host/port and builds the schema; `@BeforeEach` prepares deterministic data per test; and `@Container` manages container shutdown after the class finishes.

Running the exercise in a Maven project with the sample setup:

```bash
mvn test
```

**This is a run command for learners to execute on their own**, not an execution result observed inside this document. If tests fail before JDBC opens, inspect your Docker runtime, container API permissions, and image pull access before editing SQL.

### Why Is `duplicateTransferId...` So Important?

Inside that test transaction, both balance `UPDATE`s **already succeeded** before `INSERT transfer_log` was rejected for violating `PRIMARY KEY`. If the service lacked `rollback()` or re-enabled auto-commit too early, A and B's balances would fail to return to `100.00` and `25.00`. This test proves far more than mocking `Connection.rollback()` and calling `verify(mock).rollback()`: it **reads back real post-error data** to confirm business invariants.

Notice the test expects one existing log row after rollback because that row was committed **before** the failing transaction started. That is the intended result: rollback undoes only the failed transaction's mutations, leaving prior committed data intact.

## 8. Data Isolation Between Tests: One Container Is Not Enough

Even though a container isolates test DBs from external environments, tests **within the same class** still share the database inside that container. If test A leaves rows behind and test B expects empty tables, outcomes become order-dependent.

In the example above, `@BeforeEach`:

```java
try (Connection connection = dataSource.getConnection();
     Statement statement = connection.createStatement()) {

    statement.execute("TRUNCATE TABLE transfer_log, accounts");
}
```

starts every test from deterministic rows. `TRUNCATE` carries PostgreSQL-specific semantics, acquires heavy locks, and breaks if tests run **in parallel on the same schema**.

Common isolation strategies:

| Strategy | Advantages | Limitations |
|---|---|---|
| **`TRUNCATE`/delete fixtures in `@BeforeEach`** | Fast and clear for sequential tests | Race conditions under parallel tests; watch FKs and transactions |
| **Roll back test transaction** | Fast when all code shares one connection/transaction | Does not undo commits from services borrowing separate connections |
| **Dedicated schema per test** | Isolates parallel tests without separate containers | Must route schemas, migrations, and cleanup; watch search paths |
| **Dedicated database/container per test** | Strong isolation | Higher startup time and resource usage |
| **Reset DB from snapshot/migration + fixture** | High repeatability, close to real schema | Maintenance cost for snapshots and versions |

**Common trap:** annotating a test class `@Transactional` and assuming every service write rolls back afterward. If the service calls `DataSource.getConnection()` to borrow a **new connection outside the test's transaction**, it commits independently. Verify actual transaction ownership rather than trusting annotations blindly.

### Parallel Testing Needs an Explicit Strategy

JUnit Jupiter can be configured for parallel execution. If multiple tests run `TRUNCATE` concurrently on one table, test B can wipe test A's rows mid-flight. With shared fixtures, keep tests sequential, or isolate schemas/containers per test or group.

Never "fix flaky tests" by adding `Thread.sleep(1000)`. Identify data dependencies, ordering, locks, readiness signals, or async events and synchronize explicitly instead of sleeping arbitrarily.

## 9. Realistic Schema: Use Application Migrations, Not Only Hand-Written DDL

In the self-contained example, `@BeforeAll` creates tables via `Statement.execute()` so learners can read the constraints directly. Production projects normally use **Flyway/Liquibase** or another migration tool.

Run **the exact same migrations used by the real app** against the test container:

```text
PostgreSQL container started
    |
    v
Migration tool applies schema V1...Vn
    |
    v
Fixture inserts deterministic test records
    |
    v
DAO/service tests
    |
    v
Verify DB state and cleanup
```

Benefits:

- Catches out-of-order migrations or SQL broken on the real DBMS.
- Tests actual indexes, unique constraints, foreign keys, defaults, and triggers.
- Avoids test-only DDL drifting away from production and creating false greens.
- Catches incompatibilities when upgrading PostgreSQL JDBC drivers or server versions.

**Never build schemas by copying outdated definitions manually** when verifying the current schema. In CI, containers normally start blank, so migrations verify fresh builds from empty DBs to the current version. For upgrade-migration tests, seed older schema/data versions and run the upgrade path separately; an empty DB does not cover upgrade edge cases.

### When to Use Seed SQL or Init Scripts?

Testcontainers supports initialization scripts per module/version. However, baking large shared fixtures into container startup can leave tests coupled to mutable shared state. Separate cleanly:

- **Schema migrations:** applied once per container lifecycle.
- **Fixture data:** inserted before each test or scoped into isolated datasets.
- **Test-generated data:** created per test with unique IDs and cleaned per strategy.

Never bake passwords, tokens, or real customer records into test images or init fixtures.

## 10. What Else to Test Against Real PostgreSQL Beyond Basic CRUD?

### 10.1. SQL Dialects, Data Types, and Mapping

Strong integration targets:

- `UUID` ↔ `java.util.UUID`, `NUMERIC` ↔ `BigDecimal`.
- `TIMESTAMPTZ` ↔ `OffsetDateTime`/`Instant` depending on API and driver.
- `NULL` and `ResultSet.wasNull()`; never treat `getInt() == 0` as NULL when 0 is valid.
- `BYTEA`/BLOB or CLOB with streaming payloads.
- PostgreSQL `INSERT ... RETURNING ...` or `getGeneratedKeys()` per driver behavior.
- SQL arrays, `JSONB`, enums, or extensions your app actually uses.

`NULL` test example:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement("""
             SELECT CAST(NULL AS INTEGER) AS optional_value
             """);
     ResultSet result = statement.executeQuery()) {

    assertTrue(result.next());
    int value = result.getInt("optional_value");

    assertEquals(0, value); // Primitive getter returns 0 for NULL.
    assertTrue(result.wasNull()); // This is the real NULL check.
}
```

This verifies real `ResultSet` driver behavior. For nullable numeric columns, application code may use `getObject("optional_value", Integer.class)` when supported by the driver to avoid confusing NULL and 0.

### 10.2. Constraints and SQLState

Tables with `PRIMARY KEY`, `UNIQUE`, `CHECK`, and `FOREIGN KEY` should be tested for:

- Valid data accepted.
- Constraint-violating data rejected.
- Target-database `SQLState` (e.g., PostgreSQL `23505`, `23503`, `23514`).
- Post-error transaction handling (some DBMSs like PostgreSQL mark transactions aborted until rollback).

**Never base assertions on raw `SQLException.getMessage()` text** when `SQLState`, vendor codes, constraint names, or postconditions work instead. Messages change across versions, locales, and drivers.

### 10.3. Batches and Update Counts

For `PreparedStatement.addBatch()`/`executeBatch()`:

- Verify input-to-`getUpdateCounts()` mapping order.
- Distinguish row count `0`, `Statement.SUCCESS_NO_INFO`, and `Statement.EXECUTE_FAILED`.
- On `BatchUpdateException`, inspect update counts and `getNextException()`.
- Test rolling back the entire batch in a service-owned transaction when all-or-nothing is required.

Never use fake drivers to "guess" how PostgreSQL JDBC handles batches; settings like batch rewrite alter driver behavior and must be tested directly. Update counts alone never prove commit.

### 10.4. Locks, Isolation, and Concurrency

A PostgreSQL container also lets you open **two real connections** to test locks and transactions:

```java
try (Connection first = dataSource.getConnection();
     Connection second = dataSource.getConnection()) {

    first.setAutoCommit(false);
    second.setAutoCommit(false);

    // In a full test:
    // 1. first UPDATEs a row and keeps its transaction uncommitted.
    // 2. second attempts to UPDATE the same row with a bounded lock timeout.
    // 3. Evaluate exception/SQLState and postconditions.
    // 4. Roll back in finally and close both connections.
}
```

This is an **organizational skeleton**, not a full concurrency test. To avoid test self-deadlock, use executors/synchronizers, statement/server timeouts, and `finally` rollbacks on both connections. Never block indefinitely on one thread waiting for a lock held by another test thread.

Real concurrency tests expose lost updates, deadlocks, phantoms, and broken transaction boundaries depending on isolation and DBMS configuration. Never infer multi-request thread safety from sequential tests.

## 11. Testing Connection Pools with Container Databases

If production uses HikariCP or another pool, keep **an integration group using the real pool** alongside basic `PGSimpleDataSource` tests.

Configuration principle:

```java
// Use only when HikariCP is declared in project dependencies.
HikariConfig config = new HikariConfig();
config.setJdbcUrl(POSTGRES.getJdbcUrl());
config.setUsername(POSTGRES.getUsername());
config.setPassword(POSTGRES.getPassword());
config.setMaximumPoolSize(2);
config.setConnectionTimeout(1_000);

try (HikariDataSource pool = new HikariDataSource(config)) {
    // Verify borrow/close, timeout when both connections are held,
    // rollback, and autoCommit/isolation reset across borrows.
}
```

`HikariConfig` and `HikariDataSource` belong to **HikariCP**, not the JDK or Testcontainers; add the dependency when practicing this snippet. When testing pools:

- After `Connection.close()`, the logical handle returns to the pool; never call `pool.close()` inside a DAO.
- Hold all connections and try borrowing another to verify acquisition timeout.
- Trigger SQL errors and confirm rollback/state resets and zero leaked borrows.
- For broken connections, verify pool eviction/validation per driver rather than restarting Docker or killing the DB in every normal test.

When testing for **connection leaks**, use time-bounded scopes, `try-with-resources`, and pool metrics. Any test deliberately holding an unclosed connection must clean everything up in `finally` so later tests stay intact.

## 12. Container Lifecycles and Test Execution Speed

Containers need time to pull images, boot the database, pass health checks, and run migrations. You do not need to start a fresh PostgreSQL instance for **every single assertion**.

| Management Style | Isolation | Cost | Best For |
|---|---|---|---|
| Class-level static `@Container` | Shared DB within class with fixture resets | Starts once per class | Medium test suites |
| Method-level instance `@Container` | Isolated container per test | Multiple startups | State-sensitive or high-isolation tests |
| Shared container across test group | Needs explicit schema/dataset isolation | Fewer startups | Large suites with disciplined lifecycle control |
| Reusable container across local runs | Can retain leftover state | Faster once configured | Local development; **not default in CI** |

**Testcontainers reuse** is optional and has version-specific lifecycle semantics. Never enable reuse blindly in CI for speed: tests can inherit stale state and resources may not tear down cleanly.

To speed up suites safely:

1. Pick compact images and cache them in CI where supported.
2. Minimize startups with appropriate container scoping.
3. Trim bloated fixture data.
4. Separate DB-dependent tests from pure-Java unit tests.
5. Use transaction/schema isolation where feasible instead of launching new containers every time.
6. Enable parallelism only when test state is isolated and the DB has headroom.

Never "optimize" by replacing the production DBMS with a different DB and claiming full JDBC coverage.

## 13. Integrating Container Tests Safely into CI

A CI pipeline can run:

```text
Checkout code
   |
   v
Install/select JDK + Maven
   |
   v
Ensure Docker-compatible runtime is accessible
   |
   v
mvn test
   |
   v
Testcontainers pulls/starts PostgreSQL
   |
   v
Migrate schema, load fixtures, run integration tests
   |
   v
JUnit reports + container cleanup
```

Operational requirements:

- CI workers have enough CPU, RAM, disk, and container runtime access.
- Network/registry policy permits image pulls or provides a reliable mirror.
- **No production DB passwords needed:** credentials are generated for the test container.
- Pin image tags/digests and dependency sets to prevent drift. For instance, `postgres:16-alpine` pins the major version without **pinning every patch release**; pin exact tags or digests per policy for strict reproducibility.
- Never expose raw Docker sockets to untrusted environments without proper isolation; container runtime privileges carry high security risk.
- Collect test/container logs on failure without exposing secrets or sensitive data.
- Monitor orphaned containers, clean up canceled jobs, and avoid mounting production volumes/DBs.
- If Docker is unavailable, report a **test infrastructure failure** rather than falling back to a database holding real data.

Testcontainers includes resource cleanup mechanisms (such as a resource reaper in many environments/versions), yet never rely on cleanup to protect production. **Strict URL/credential isolation in test configuration** is the primary safeguard.

### Why Not Hardcode a Database URL Fallback in CI?

This pattern easily hits the wrong environment:

```java
// Wrong for an integration test expected to launch its own container:
String url = System.getenv().getOrDefault(
    "JDBC_URL", "jdbc:postgresql://localhost:5432/app"
);
```

If the environment variable is missing or misconfigured, the test silently connects to an unintended local or shared database. With Testcontainers, pass `POSTGRES.getJdbcUrl()` directly to the test DataSource with zero fallback to a "close enough" database.

## 14. Diagnosing Failures: Infrastructure vs. Business Logic

Failures can occur before or after SQL runs:

| Stage | Symptom | What to Check |
|---|---|---|
| Docker/runtime | Testcontainers fails to launch container | Docker daemon/socket, permissions, disk space, CI runner |
| Image pull | Timeout / pull denied | Registry, proxy, network policy, image tag |
| Container start | PostgreSQL misses readiness deadline | Container logs, image, CPU/RAM, health check |
| JDBC connect | `SQLException` opening connection | URL/mapped port, credentials, driver version |
| Migration/schema | Missing table/column/constraint | Migration order, DB/schema name, role/GRANTs |
| Fixture | Constraint violation or leftover state | Reset order, FK order, parallelism |
| DAO SQL | Syntax/type mismatch, PostgreSQL SQLState | SQL query, bind parameters, schema, mapping |
| Transaction test | Post-error data unexpected | Connection ownership, auto-commit, rollback/commit |
| Cleanup | Container/connection left open | `try-with-resources`, JUnit lifecycle, canceled runs |

On `SQLException`, log bounded `getSQLState()`, `getErrorCode()`, `getCause()`, `getNextException()`, and `getSuppressed()`. Never compare message strings directly or log SQL containing sensitive payloads. For timeout/deadlock tests, log the exact stage (acquisition, execute, fetch, commit, rollback) so network errors are not misclassified as constraint violations.

### Flaky Tests Are Not Always Container Faults

Other frequent culprits:

- Assertions running **before async operations finish**.
- Tests A and B concurrently wiping shared fixtures.
- Relying on unfixed system clocks, dates, or time zones.
- Reading from another connection before commit finished.
- `SELECT` lacking `ORDER BY` while asserting deterministic list order.
- Hardcoded ports colliding with another process.
- Mismanaged pool/container startup/teardown order.
- SQL depending on environment-specific default collations/locales/schemas.

Fix root causes with deterministic data/sync, ordered queries, proper transaction scopes, and reproducible DBMS configs—never just bump timeouts.

## 15. Extended Practice Exercises

1. **Boot a real DB:** create a Java 17/JUnit Jupiter/Testcontainers project, launch `PostgreSQLContainer`, and print `getJdbcUrl()` and the test DB name (never the password). Explain why host ports must not be hardcoded.
2. **Reuse DataSource:** configure `PGSimpleDataSource` from dynamic host/port and inject it into `TransferService`. Prove the service does not import Testcontainers.
3. **Test commit:** transfer `10.00` from A to B, read from a new connection, and verify both balances and one `transfer_log` row.
4. **Test rollback:** pre-insert a conflicting `transfer_id`, invoke the service to fail on the final step, and verify balances remain **unchanged**. Distinguish the error's SQLState from final transaction state.
5. **Real constraints:** try inserting a negative balance, duplicate `transfer_id`, and nonexistent FK reference. Record PostgreSQL SQLStates without relying on exception message text.
6. **Generated keys:** add a table `users(id BIGINT GENERATED BY DEFAULT AS IDENTITY)`, use `RETURN_GENERATED_KEYS` or `INSERT ... RETURNING`, and check returned IDs.
7. **Batching:** use `addBatch()` on one connection with a unique-violating row, inspect `BatchUpdateException.getUpdateCounts()`, and verify rollback per business requirements.
8. **NULL and temporal types:** test `ResultSet.wasNull()`, `BigDecimal`, and `OffsetDateTime`/`TIMESTAMPTZ` at boundaries with explicit time zones.
9. **Test isolation:** intentionally omit cleanup in one test and observe its impact on another. Add `@BeforeEach` resets or separate schemas and re-run repeatedly.
10. **Compare with H2:** run a PostgreSQL-specific query on H2 and on the PostgreSQL container. Record differences instead of assuming H2 matches.
11. **Pool testing:** swap `PGSimpleDataSource` for HikariCP in a dedicated test with `maximumPoolSize=1` and test acquisition timeout while a connection is held.
12. **Concurrency:** use two JDBC connections to induce a lock wait in a test environment with timeouts and `finally` rollbacks/closes; ensure it never hangs forever.
13. **CI:** configure a runner with a container runtime, run `mvn test`, archive JUnit reports and failure logs. Test disabling Docker and verify tests fail clearly without falling back to another DB.
14. **Schema migrations:** replace `@BeforeAll` DDL with the app's real Flyway/Liquibase migrations; verify tests run cleanly from an empty database.

### Checklist Before Trusting an Integration Suite

- [ ] Uses a **real DBMS matching production's family and critical settings**.
- [ ] Uses the real JDBC driver—no mocks at the SQL/transaction layer under test.
- [ ] Connection URL/port/credentials come from the test container, never production.
- [ ] Schema matches current version or runs real application migrations.
- [ ] Fixtures are deterministic with no ordering or leftover-state dependencies.
- [ ] Tests verify **post-commit/rollback data postconditions**, not just mock calls.
- [ ] CRUD, `PRIMARY KEY`, `FOREIGN KEY`, `CHECK`, SQLState, and critical data types are tested.
- [ ] Service transactions share one connection or join a transaction manager per contract.
- [ ] Tests follow `try-with-resources` discipline for statements, result sets, and connections.
- [ ] Parallel tests isolate data and never collide on unexpected `TRUNCATE`s.
- [ ] Pool/timeout tests use the real pool and bounded timeouts.
- [ ] Container lifecycles are managed and images/dependencies follow pinning policies.
- [ ] CI has a container runtime and never falls back to unintended databases.
- [ ] Zero real customer data, production passwords, or tokens are used.
- [ ] Integration coverage is never replaced entirely by unit tests or trivial smoke checks.

**Completion criteria:** learners can run real PostgreSQL in containers using Testcontainers and JUnit Jupiter, read dynamic JDBC URLs/ports, supply `DataSource` to framework-agnostic DAOs/services, build repeatable schemas and fixtures, verify constraints and commit/rollback behavior against real data, and structure lifecycles, isolation, CI, and failure diagnostics for a dependable JDBC integration suite.
