# Distinguishing Business Testing from Persistence Integration Testing

One test can verify **“do not create an order with a negative quantity”** using only a Java service and a fake repository. Another test needs to verify **“when inserting the second order line fails, the order that was just INSERTed beforehand must also roll back on PostgreSQL”**. Both contribute to ensuring the correctness of the persistence layer, but they test **different risks**.

This lesson belongs to the **Persistence Testing** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The overall goal of the module is to understand and design durable data persistence in Java applications: data modeling, SQL, indexes, transactions, isolation, connection failure handling, schema evolution, security, backup, and performance. Here, the focus is on **when to test business rules with pure code**, **when to run through real SQL/driver/database**, and how to combine both to avoid false confidence.

Examples use **Java 17+, JUnit Jupiter, JDBC, and PostgreSQL**. Some code snippets illustrate individual parts of a project; dependencies, Java files, fixtures, and schemas must be wired together properly in a real project.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish the purpose of **business tests** from **persistence integration tests**.
2. Understand that **test intent** and **test scope** are two different axes: not every business test is a unit test, and not every integration test checks only infrastructure.
3. Choose fake/mock/stub repositories for domain rules, without confusing fake results with DBMS data durability.
4. Write JDBC/PostgreSQL tests that verify SQL, mapping, constraints, commit/rollback, and database state after failed operations.
5. Know when Testcontainers, real migrations, concurrency tests, isolation tests, retries, and connection pool tests are needed.
6. Avoid misleading tests caused by fake databases differing from production, auto-rolling-back test transactions, shared fixtures, or assertions that only check exceptions.
7. Design isolated test environments, data verification, cleanup, and stable CI pipelines.
8. Build a test matrix based on **persistence risk** instead of writing redundant tests covering the same functionality.

## 2. Two Questions That Must Not Be Conflated

**What is the test proving?** This is the **intent**. For example: amounts must be calculated accurately, do not create an empty order, do not partially persist a business operation.

**Which real components is the test running?** This is the **scope**. For example: a Java service with a fake repository, or a real service/repository/JDBC driver/PostgreSQL.

Therefore, the statement “business test = unit test; integration test = does not test business logic” is overly simplistic.

| Scenario | Objective | Real Components | Useful Classification |
|---|---|---|---|
| CreateOrderService rejects an empty order with a fake repo | Business validation | Java service | Business-focused unit test |
| Service calculates total price accurately with a fake repo | Domain rules | Java service | Business-focused unit test |
| JdbcOrderRepository inserts and reads back rows | SQL/mapping contract | JDBC + PostgreSQL | Persistence integration test |
| Child INSERT fails, verify parent rollback | Persistence atomicity | JDBC + PostgreSQL | Persistence integration test |
| HTTP API places an order against real PostgreSQL | End-to-end business logic and persistence | Controller, service, DB | Business integration/end-to-end test |
| Mockito throws a fake SQLException so the service reports the appropriate error | Error-handling branch | Java, mock | Unit test of error handling |

An integration test can still verify a business invariant; a unit test can still test a mapper function. The best classification is based on **the evidence the test actually provides**.

## 3. Comparing Two Common Test Groups

| Aspect | Business-focused unit test | Persistence integration test |
|---|---|---|
| Primary question | Does the service/domain make the right decision? | Do writes/reads via SQL, driver, and database behave correctly? |
| Repository | Fake/mock/stub | Real adapter |
| Database | Not required | Real database, preferably the same engine as production |
| Speed | Usually very fast | Slower due to DB/schema/I/O setup |
| Stability | High if pure code without random clocks | Requires control over data fixtures, timing, and transactions |
| SQL syntax/dialect | Not checked | Detected if real SQL is executed |
| Constraints/foreign keys | Only simulated by fake code | Verifies real constraints |
| Commit/rollback | Does not prove DB outcome | Verifies actual state after commit/rollback |
| Locks/isolation/deadlocks | Cannot be reliably simulated with a map | Can be tested in a real DB with multiple Connections |
| Connection leaks/timeouts | Not accurately simulated | Can be tested with driver/pool/DB |
| Business formula bugs | Very suitable, pinpoints exact cause | Can catch them too, but slower and broader in scope |
| Strengths | Fast, covers many boundary cases, easy to locate defects | Catches defects at real system boundaries |

**A fake returning the right data is evidence that the fake works as written**, not evidence that production SQL statements will succeed.

## 4. Diagram of the Two Testing Paths

~~~text
           HTTP / Scheduler
                  |
            Application Service
             (business rules)
                  |
             Repository Port
                 /    \
                /      \
        Fake Repository  JDBC Repository
               |              |
         Unit tests       DataSource/Driver
                                |
                           PostgreSQL
                                |
                      Integration tests
~~~

The repository port is the interface that the domain/service depends on. The adapter implements the port using SQL/JDBC.

With a fake, tests can verify that the service passes validated data and computes the total accurately. With a real database, tests verify how the adapter uses transactions, mappings, and DBMS constraints.

**A HashMap in the JVM has no WAL, SQLSTATE, indexes, locks, or failover.** A test that only sees data stored in a HashMap cannot prove data durability across a crash.

## 5. Running Example: Creating a Multi-Line Order

Suppose the business rules for creating an order for a tenant are:

- Tenant ID and operation ID must be valid.
- There must be at least one order line.
- SKU must be non-blank, quantity greater than 0, unitPrice non-negative.
- **total = sum of quantity × unitPrice** computed accurately using BigDecimal.
- Invalid data must be rejected **before calling the repository**.
- When actually persisted, the order record and **all order lines** must commit/roll back atomically.

Thus, there are two distinct contracts:

**Business contract:** validation and total calculation.

**Persistence contract:** correct parent/child INSERTs, foreign key and unique constraints enforced, entire transaction rolled back when an order line fails.

### 5.1. Domain types and repository port

~~~java
import java.math.BigDecimal;
import java.util.List;

public record OrderLine(
        String sku, int quantity, BigDecimal unitPrice) {}

public record NewOrder(
        long tenantId, String operationId, List<OrderLine> lines) {}

public interface OrderRepository {
    long create(NewOrder request, BigDecimal total);
}
~~~

Declarations are placed in appropriate Java files during implementation. **operationId** is a stable identifier for the request; it alone is not enough to prevent duplicate writes if the repository/database lacks a unique constraint and a reconciliation protocol.

### 5.2. Service owning business rules

~~~java
import java.math.BigDecimal;
import java.util.HashSet;
import java.util.Set;

public final class CreateOrderService {
    private final OrderRepository repository;

    public CreateOrderService(OrderRepository repository) {
        this.repository = repository;
    }

    public long create(NewOrder request) {
        if (request == null || request.tenantId() <= 0
                || request.operationId() == null
                || request.operationId().isBlank()
                || request.lines() == null
                || request.lines().isEmpty()) {
            throw new IllegalArgumentException("Invalid order");
        }

        BigDecimal total = BigDecimal.ZERO;
        Set<String> seenSku = new HashSet<>();

        for (OrderLine line : request.lines()) {
            if (line == null || line.sku() == null
                    || line.sku().isBlank()
                    || line.quantity() <= 0
                    || line.unitPrice() == null
                    || line.unitPrice().signum() < 0
                    || !seenSku.add(line.sku())) {
                throw new IllegalArgumentException("Invalid order line");
            }

            total = total.add(line.unitPrice()
                    .multiply(BigDecimal.valueOf(line.quantity())));
        }

        return repository.create(request, total);
    }
}
~~~

The service does not import JDBC, does not open a Connection, and does not know PostgreSQL table names. It can be tested quickly with plain Java.

**Example limitations:** a real system also needs currency, rounding policy, tenant authorization, whether the product exists, discount/tax, and order status. These are also business rules that should have separate tests.

## 6. Business Unit Tests with a Fake Repository

A minimal fake to record calls:

~~~java
import java.math.BigDecimal;

public final class CapturingOrderRepository implements OrderRepository {
    int calls;
    NewOrder lastRequest;
    BigDecimal lastTotal;

    @Override
    public long create(NewOrder request, BigDecimal total) {
        calls++;
        lastRequest = request;
        lastTotal = total;
        return 1001L;
    }
}
~~~

JUnit Jupiter:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.util.List;
import org.junit.jupiter.api.Test;

class CreateOrderServiceTest {
    @Test
    void sumsPriceAndCallsRepositoryOnce() {
        var fake = new CapturingOrderRepository();
        var service = new CreateOrderService(fake);

        long id = service.create(new NewOrder(
            7L, "request-001", List.of(
                new OrderLine("BOOK", 2, new BigDecimal("12.50")),
                new OrderLine("PEN", 3, new BigDecimal("1.20"))
            )
        ));

        assertEquals(1001L, id);
        assertEquals(1, fake.calls);
        assertEquals(0, fake.lastTotal.compareTo(
                new BigDecimal("28.60")));
        assertEquals("request-001", fake.lastRequest.operationId());
    }

    @Test
    void rejectsZeroQuantityWithoutCallingRepository() {
        var fake = new CapturingOrderRepository();
        var service = new CreateOrderService(fake);

        assertThrows(IllegalArgumentException.class, () ->
            service.create(new NewOrder(
                7L, "request-002", List.of(
                    new OrderLine("BOOK", 0, new BigDecimal("12.50"))
                )
            ))
        );

        assertEquals(0, fake.calls);
    }

    @Test
    void rejectsDuplicateSkuBeforePersistence() {
        var fake = new CapturingOrderRepository();
        var service = new CreateOrderService(fake);

        assertThrows(IllegalArgumentException.class, () ->
            service.create(new NewOrder(
                7L, "request-003", List.of(
                    new OrderLine("BOOK", 1, BigDecimal.ONE),
                    new OrderLine("BOOK", 2, BigDecimal.ONE)
                )
            ))
        );

        assertEquals(0, fake.calls);
    }
}
~~~

These tests prove that the service **calculates the total correctly**, rejects invalid input, and does not call the repository when invalid.

They **do not prove** that the SQL INSERT works, foreign keys are valid, NUMERIC preserves values on storage, Connections are closed, or the transaction rolls back if inserting the second order line fails.

### 6.1. Fake, mock, stub, and spy

- **Stub:** provides canned responses to test a specific branch.
- **Fake:** a simplified working implementation, such as storing in an in-memory map.
- **Mock:** tracks and verifies expected interactions.
- **Spy:** observes calls on a real implementation or wrapped object.

There is no need to use Mockito for everything. A short fake is often easier to read. When using mocks, verify **meaningful interactions**, not every internal call that would make tests break on harmless refactors.

## 7. Questions That Require Running a Real Database

To prove the following points, tests must go through the relevant components:

1. Are the PostgreSQL syntax, placeholders, and generated keys correct?
2. Does mapping between Java BigDecimal and PostgreSQL NUMERIC preserve exact values?
3. Do UNIQUE, FOREIGN KEY, and CHECK constraints actually reject invalid data?
4. Does a child INSERT failure roll back the parent and all preceding children?
5. Do parameterized PreparedStatements prevent SQL injection in value positions?
6. How do READ COMMITTED, SERIALIZABLE, and SELECT FOR UPDATE actually behave?
7. Does transaction retry open a **new attempt** and re-read fresh data?
8. Do production migrations create the tables/constraints the repository expects?
9. Does the connection pool return slots after an exception without leaking session settings?
10. Does the query use an appropriate index given realistic data and statistics?

A unit test using a fake cannot verify the JDBC driver contract or the DBMS transaction mechanism.

### 7.1. A fake database with a different engine can give false greens

An H2/in-memory database can be very convenient for simple tests, but it does not necessarily match PostgreSQL regarding:

- INSERT ... RETURNING, ON CONFLICT, JSONB, arrays, and engine-specific syntax.
- Generated keys, sequences, type casting, timestamps/timezones.
- Constraints, collations, isolation, row locks, deadlocks, and SQLSTATEs.
- Transactional DDL, CREATE INDEX CONCURRENTLY, and migrations.
- Optimizer, statistics, execution plans, and performance.

H2 is not useless; just **do not use H2 results to claim with certainty that PostgreSQL-specific features are correct**. For risks that must be verified on PostgreSQL, use actual PostgreSQL in an isolated test environment.

## 8. Illustrative Schema for Testing the JDBC Adapter

~~~sql
CREATE TABLE orders (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    operation_id TEXT NOT NULL UNIQUE,
    total_amount NUMERIC(14, 2) NOT NULL
        CHECK (total_amount >= 0)
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL REFERENCES orders(id),
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(14, 2) NOT NULL
        CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, sku)
);

CREATE INDEX orders_tenant_id_idx
    ON orders (tenant_id, id);
~~~

**Real risks to test:**

- Duplicate operation_id will be rejected by the unique constraint.
- Two lines in the same order with the same SKU violate PRIMARY KEY(order_id, sku).
- order_items referencing a non-existent order violates FOREIGN KEY.
- The order and its order lines must COMMIT/ROLLBACK together.
- NUMERIC(14,2) must not be implicitly treated as a Java double.

In production, this schema should come from **real versioned migrations**. The DDL here illustrates the contract to test, and does not replace testing the project's migration chain.

## 9. JDBC Adapter: Inserting Parent and Children in One Transaction

To test transactions properly, we need an adapter that actually uses SQL, Connections, and commit/rollback. This example implements OrderRepository on PostgreSQL using **INSERT ... RETURNING id**.

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class JdbcOrderRepository implements OrderRepository {
    private final DataSource dataSource;

    public JdbcOrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    @Override
    public long create(NewOrder request, BigDecimal total) {
        try (Connection connection = dataSource.getConnection()) {
            if (!connection.getAutoCommit()) {
                throw new IllegalStateException(
                        "This adapter requires a fresh transaction");
            }
            connection.setAutoCommit(false);

            boolean commitAttempted = false;
            boolean transactionEnded = false;
            try {
                long orderId;
                String insertOrder = """
                    INSERT INTO orders
                        (tenant_id, operation_id, total_amount)
                    VALUES (?, ?, ?)
                    RETURNING id
                    """;

                try (PreparedStatement stmt =
                             connection.prepareStatement(insertOrder)) {
                    stmt.setLong(1, request.tenantId());
                    stmt.setString(2, request.operationId());
                    stmt.setBigDecimal(3, total);

                    try (ResultSet rows = stmt.executeQuery()) {
                        if (!rows.next()) {
                            throw new IllegalStateException(
                                    "DB did not return an order ID");
                        }
                        orderId = rows.getLong("id");
                    }
                }

                String insertItem = """
                    INSERT INTO order_items
                        (order_id, sku, quantity, unit_price)
                    VALUES (?, ?, ?, ?)
                    """;

                try (PreparedStatement stmt =
                             connection.prepareStatement(insertItem)) {
                    for (OrderLine line : request.lines()) {
                        stmt.setLong(1, orderId);
                        stmt.setString(2, line.sku());
                        stmt.setInt(3, line.quantity());
                        stmt.setBigDecimal(4, line.unitPrice());
                        stmt.executeUpdate();
                    }
                }

                commitAttempted = true;
                connection.commit();
                transactionEnded = true;
                return orderId;

            } catch (SQLException | RuntimeException failure) {
                if (!commitAttempted) {
                    try {
                        connection.rollback();
                        transactionEnded = true;
                    } catch (SQLException rollbackFailure) {
                        failure.addSuppressed(rollbackFailure);
                    }
                }
                throw new PersistenceException(
                        "Unable to save order", failure);
            } finally {
                if (transactionEnded) {
                    connection.setAutoCommit(true);
                }
            }
        } catch (SQLException failure) {
            throw new PersistenceException(
                    "JDBC connection or cleanup error", failure);
        }
    }
}

final class PersistenceException extends RuntimeException {
    PersistenceException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

**Significance of the example:**

- INSERT orders and INSERT each order_items row use **the same Connection/transaction**.
- When a child INSERT fails **before commit**, the adapter attempts to roll back and leaves no inserted parent order behind.
- PreparedStatement binds values, ResultSet reads the generated ID, and try-with-resources closes resources.
- If an error occurs **during commit**, the outcome may be unknown. The example does not unconditionally mark it as rolled back or blindly retry. Production code must classify unknown commit outcomes, reconcile operation_id, and manage untrusted connections according to the pool/driver.
- When using Spring **@Transactional**, do not manually call commit/rollback on a Connection owned by the Spring transaction manager. The adapter should participate in the framework's transaction.

**The example focuses on the JDBC contract** and is not yet sufficient for complete idempotency in order placement. UNIQUE(operation_id) is a necessary condition; upon receiving a duplicate request, the payload must be compared and the previous result returned according to the contract, rather than merely throwing an exception.

### 9.1. A mistake unit tests do not catch

If an adapter uses:

~~~text
Connection A: INSERT orders -> COMMIT
Connection B: INSERT order_items line 1 -> COMMIT
Connection B: INSERT order_items line 2 -> UNIQUE error
~~~

then the parent and line 1 may remain persisted. A unit test only sees that repository.create() was called once; it **does not prove** whether the actual data remains consistent.

A proper persistence integration test must inspect **the database state after failure**, rather than stopping at assertThrows having caught an exception.

## 10. Real PostgreSQL Environment with Testcontainers

**Testcontainers** allows the test runner to spin up an isolated PostgreSQL container, obtain its JDBC URL and user/password, and execute migrations/fixtures. A dedicated PostgreSQL test instance can be used instead, provided isolation, resets, and permissions are managed safely.

~~~text
JUnit Jupiter
       |
       v
Testcontainers PostgreSQL
       |
       +-- Apply production migrations
       +-- Seed fixture
       |
       v
JdbcOrderRepository -> JDBC Driver -> PostgreSQL
       |
       v
Verify via SELECT using a separate Connection
       |
       v
Cleanup / Container stop
~~~

**Do not run destructive integration tests against production or shared staging**. Commands like TRUNCATE, DROP TABLE, or deadlock tests belong exclusively in a test database with dedicated credentials.

### 10.1. Illustrative dependencies

Gradle Kotlin DSL:

~~~kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.postgresql:postgresql")

    implementation("org.flywaydb:flyway-core")
    runtimeOnly("org.flywaydb:flyway-database-postgresql")
    runtimeOnly("org.postgresql:postgresql")
}

tasks.test {
    useJUnitPlatform()
}
~~~

**Note:** these are example dependency names; compatible versions/BOMs and the PostgreSQL module matching your actual Flyway/Testcontainers version are required. Some major versions of Testcontainers change the package/module of PostgreSQLContainer. Check imports against your project version. Database images should be pinned to a version matching production, rather than inadvertently using floating tags.

### 10.2. Starting the test database and running real migrations

Example using the common **Testcontainers 1.x** API. On newer versions, imports/APIs may differ.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.List;
import javax.sql.DataSource;

import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.postgresql.ds.PGSimpleDataSource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class JdbcOrderRepositoryIntegrationTest {
    @Container
    static PostgreSQLContainer<?> pg =
            new PostgreSQLContainer<>("postgres:16-alpine");

    static DataSource dataSource;

    @BeforeAll
    static void prepareDatabase() {
        PGSimpleDataSource ds = new PGSimpleDataSource();
        ds.setURL(pg.getJdbcUrl());
        ds.setUser(pg.getUsername());
        ds.setPassword(pg.getPassword());
        dataSource = ds;

        Flyway.configure()
                .dataSource(dataSource)
                .locations("classpath:db/migration")
                .load()
                .migrate();
    }

    @BeforeEach
    void clearBusinessTables() throws SQLException {
        try (Connection connection = dataSource.getConnection();
             Statement stmt = connection.createStatement()) {
            stmt.execute(
                "TRUNCATE TABLE order_items, orders RESTART IDENTITY CASCADE");
        }
    }

    @Test
    void insertsParentAndAllChildren() throws SQLException {
        var repo = new JdbcOrderRepository(dataSource);
        var draft = new NewOrder(
                7L, "op-success-1", List.of(
                    new OrderLine("BOOK", 2, new BigDecimal("12.50")),
                    new OrderLine("PEN", 3, new BigDecimal("1.20"))
                ));

        long id = repo.create(draft, new BigDecimal("28.60"));

        try (Connection c = dataSource.getConnection();
             PreparedStatement stmt = c.prepareStatement("""
                  SELECT o.total_amount, COUNT(i.sku) AS item_count
                  FROM orders o
                  LEFT JOIN order_items i ON i.order_id = o.id
                  WHERE o.id = ? AND o.tenant_id = ?
                  GROUP BY o.id, o.total_amount
                  """)) {
            stmt.setLong(1, id);
            stmt.setLong(2, 7L);
            try (ResultSet rows = stmt.executeQuery()) {
                assertTrue(rows.next());
                assertEquals(0, rows.getBigDecimal("total_amount")
                        .compareTo(new BigDecimal("28.60")));
                assertEquals(2L, rows.getLong("item_count"));
                assertFalse(rows.next());
            }
        }
    }

    @Test
    void rollsBackParentWhenChildViolatesUniqueKey()
            throws SQLException {
        var repo = new JdbcOrderRepository(dataSource);

        // Call adapter directly with invalid input to test
        // DB constraints/rollback, bypassing service validation.
        var draft = new NewOrder(7L, "op-rollback-1", List.of(
                new OrderLine("BOOK", 1, BigDecimal.ONE),
                new OrderLine("BOOK", 2, BigDecimal.ONE)
        ));

        assertThrows(PersistenceException.class,
                () -> repo.create(draft, new BigDecimal("3.00")));

        try (Connection c = dataSource.getConnection();
             PreparedStatement stmt = c.prepareStatement(
                "SELECT COUNT(*) FROM orders WHERE operation_id = ?")) {
            stmt.setString(1, "op-rollback-1");
            try (ResultSet rows = stmt.executeQuery()) {
                assertTrue(rows.next());
                assertEquals(0L, rows.getLong(1));
            }
        }
    }
}
~~~

**Important conditions for running the example:**

- NewOrder, OrderLine, JdbcOrderRepository, and PersistenceException from earlier sections are placed in the appropriate source/test classpath.
- Migrations in **classpath:db/migration** actually create the two tables/constraints as shown in section 8; this example **does not create migration files automatically**.
- The test environment has a container engine supporting Testcontainers and dependencies/imports matching the version.
- Run this class **sequentially or with separate isolation**; TRUNCATE in BeforeEach is unsafe when multiple tests share the database and run in parallel.
- The test account has DDL/migration and TRUNCATE privileges scoped to the test database; do not use production credentials.

### 10.3. What did the tests prove?

The **insertsParentAndAllChildren** test proves that the adapter can write via JDBC to PostgreSQL with a real schema and an independent read Connection can read back the parent/children with the exact amount.

The **rollsBackParentWhenChildViolatesUniqueKey** test proves that the child INSERT with a duplicate SKU is rejected by the DB and the parent inserted in the failed transaction no longer exists **after the method ends and the Connection is closed**.

**Only checking assertThrows is not enough**: an adapter with a transaction bug can still throw an exception while the parent has already been committed. The SELECT COUNT = 0 assertion directly verifies the state after failure.

To be even more thorough, you can specifically check **SQLSTATE 23505** in the cause chain, verify the child count is 0, and verify that after the failure a new valid order can still be written; however, do not couple tests rigidly to error messages that may change across drivers/localizations.

## 11. Testing Schema Migrations Alongside the Repository

A proper test schema should not create minimal tables completely different from production. If production uses Flyway/Liquibase, integration tests must apply **the exact migration chain** that the application will use upon deployment.

Two necessary test directions:

**Bootstrap test:** create an empty database, run V1...Vn, and verify that the service/repository works and constraints are correct.

**Upgrade test:** start from a schema/fixture representative of production at Vn-1 (or a supported milestone), run the remaining migrations, and verify that legacy data is preserved and new code works.

Examples of bugs only caught when upgrading from legacy data:

- A new column is changed to NOT NULL while old rows still have NULL.
- Creating a UNIQUE index fails because existing data has duplicates.
- ALTER COLUMN loses precision or cannot cast certain values.
- Legacy views/triggers depend on a renamed/dropped column.
- The app reads a new column before backfill completes.
- Old app instances are still running during an expand-migrate-contract phase.

If integration tests only run against a schema manually created in BeforeEach and never run migrations, they **do not prove that the production schema deployment path is valid**.

### 11.1. When is read/write compatibility testing needed?

During a rolling deployment, **App v1 and v2 may both read/write the same database**. Tests should cover scenarios where:

1. App v1 continues to operate with the newly expanded schema.
2. App v2 writes both old/new columns or syncs properly as planned.
3. Backfilled data is compatible with both versions during the deployment window.
4. Only after app v1 and legacy jobs no longer depend on it is the contract migration executed.

This is both a test of the **cross-version business contract** and an integration test against the real schema.

## 12. Transaction Tests: What Can Be Masked?

### 12.1. Auto-rolling-back test frameworks do not replace real commit checks

Some frameworks allow marking tests with **@Transactional** so the test transaction automatically rolls back upon completion. This is convenient for data cleanup but can **mask commit-time errors** or test the wrong transaction scope.

For example:

~~~java
// Illustrative with Spring Test.
// If the test is already inside an auto-rolling-back transaction,
// it may never have tested the application's real COMMIT.
@Transactional
@Test
void createsOrder() {
    service.create(...);
    // assert right inside the test's transaction
}
~~~

An active transaction can see its own uncommitted data. When you need to prove post-commit visibility, run **without wrapping the entire test in an auto-rolling-back outer transaction**, or intentionally end the transaction and verify via an **independent Connection**.

### 12.2. Checking post-rollback state with a different Connection

For transaction tests:

1. Invoke the adapter operation that intentionally fails between SQL statements.
2. Ensure the adapter completes cleanup (or returns an error).
3. Open a **new Connection** to the same test DB.
4. Use SELECT to verify that neither parent nor child exists.
5. Verify that a subsequent valid operation still succeeds.

Do not treat “a mock received rollback()” as proof that the database actually rolled back. A mock only proves the rollback() method was called, not that the preceding statements shared the right Connection.

### 12.3. Multiple Connections are not one transaction

If a service opens Connection A to insert the order and Connection B to insert items, each auto-committing separately, attaching the same correlation ID does not put them in the same transaction. Integration tests with a failure between the two INSERTs can catch partially committed data.

### 12.4. Failures near COMMIT and unknown outcomes

When a client sends COMMIT and loses the connection, **an SQLException does not prove the DB did not commit**. Network-drop tests can produce an unknown state; the application needs a **stable operation_id, UNIQUE constraint, and reconciliation**.

If a test merely mocks commit() to always throw an exception, it tests the Java error-handling branch but **does not prove** whether the real DB committed or not. To test resilience, controlled fault injection and verification of data/operation IDs after the cluster stabilizes are required.

## 13. Testing SQL Constraints, Mapping, and Boundary Data

A test case table should be built around DB properties:

| Subject | Data/Scenario | Assertion |
|---|---|---|
| BIGINT ID | Value larger than int max | Java reads exact long |
| NUMERIC money | 0.01, 999999.99, various scales | Exact BigDecimal, rounding matches contract |
| VARCHAR/TEXT | Accented Unicode, quotes, emoji | Stored/read accurately and PreparedStatement is safe |
| Nullable column | NULL and 0/empty string | SQL NULL not confused with default values |
| UNIQUE | Duplicate operation_id | Properly rejected by DB with no partial write |
| FOREIGN KEY | Child referencing non-existent parent | No orphan created |
| CHECK | quantity = 0 or negative | Rejected by DB |
| TIMESTAMPTZ | Timestamps in different timezones | Instant/timezone rules are correct |
| JSONB/array if any | Nested JSON, missing keys, null | PostgreSQL mapping and querying work properly |
| Generated key | INSERT ... RETURNING | Matches ID of newly saved record |
| ORDER BY/pagination | Multiple rows sharing the same timestamp | Pagination does not drop/duplicate rows per contract |
| Tenant filter | Two tenants having the same entity ID | Does not read/modify the wrong tenant |

Verify using **assertions on re-read values**, not just the row count JDBC reports as updated. For financial reconciliation, do not use double equality for decimal values with monetary significance.

### 13.1. SQL injection and dynamic queries

A test using strings containing quotes like **O'Brien** helps catch escaping bugs; however, a test running against a mock repository does not prove SQL injection is prevented. JDBC tests need to execute real queries via PreparedStatement and read back the exact record.

Standard JDBC placeholders are for **values**, not table/column names or ORDER BY clauses. For dynamic queries, test that inputs not in a whitelist are rejected at the application layer before constructing SQL.

### 13.2. Type mapping differences when the DBMS changes

If a test on a fake database assumes TIMESTAMP maps to LocalDateTime while production uses TIMESTAMPTZ with Instant, timezone shifts can occur. Integration testing on the real driver/DBMS with fixed timezone conventions helps catch this.

## 14. Isolation and Concurrency Cannot Be Verified by a Single-Threaded Fake Map

Bugs such as **lost updates, write skew, deadlocks, and serialization failures** require observing multiple real transactions. A sequential unit test with a HashMap only tests value-processing logic and cannot reproduce PostgreSQL's locking/snapshot mechanisms.

### 14.1. Example: two concurrent inventory decrements

A table:

~~~sql
CREATE TABLE inventory (
    sku TEXT PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity >= 0)
);

INSERT INTO inventory(sku, quantity)
VALUES ('SKU-1', 1);
~~~

Two requests both want to decrement one unit. A safer SQL statement than reading first and writing based on a stale snapshot:

~~~sql
UPDATE inventory
SET quantity = quantity - 1
WHERE sku = ?
  AND quantity >= 1
RETURNING quantity;
~~~

The **?** sign is a JDBC placeholder. Concurrency tests must ensure:

- Both requests start close together on **two independent Connections**.
- Both attempt to decrement SKU-1 when initial quantity = 1.
- Under the chosen protocol and isolation, only one actually succeeds in decrementing; the final result is non-negative.
- If a request updates no rows or encounters a conflict, the service handles it per contract rather than reporting a false success.

### 14.2. Coordinating with latches instead of sleep

In Java concurrency tests, use **CountDownLatch, CyclicBarrier, or CompletableFuture** to coordinate start times; do not use Thread.sleep assuming threads always execute in order after N milliseconds.

However, a Java-level barrier alone is not enough to guarantee the database has acquired a lock. For lock-specific tests, you can:

1. Transaction A UPDATEs the row and keeps the transaction open.
2. Confirm step A has finished executing the UPDATE, before COMMIT.
3. Transaction B attempts to UPDATE the same row with a controlled timeout.
4. Observe lock waiting via pg_stat_activity/pg_blocking_pids if needed.
5. COMMIT A and verify B proceeds according to the chosen isolation level.

Set timeouts on tests to avoid hanging the suite indefinitely. Do not induce deadlocks or network drops on shared databases.

## 15. Testing Connection Failures, Pools, and Resilience

Infrastructure bugs that can be missed if only business rules are tested:

- Acquiring a Connection from the pool times out when all slots are in use.
- Driver throws SQLException when the network resets.
- A Connection is closed yet the repository still tries to reuse it.
- A transaction is aborted by statement timeout or deadlock.
- A Connection is leaked after an exception, preventing subsequent requests from getting a slot.
- COMMIT is sent but the response is lost, leading to an **unknown commit outcome**.
- The application retries too many times, further overloading a slow database.

### 15.1. Unit tests for error policies, integration tests for real failure events

Using a mock/stub to force a dependency to throw an error is appropriate when testing **service-layer policies**, for example:

- Does it retry at most 3 attempts?
- Is there backoff/jitter outside the transaction?
- Does it stop retrying when the deadline expires?
- Does it map database errors to appropriate HTTP statuses?
- Does it keep the operation ID stable across attempts?

However, a mock throwing SQLException does not prove which SQLSTATE the real driver/DBMS returns, whether the pool resets session state properly, or whether a transaction committed before the connection dropped.

**Use both:** unit tests to cover many policy branches quickly; integration/fault-injection tests to verify that real conditions can be triggered and cleaned up properly.

### 15.2. Which failures should be created with DB fixtures?

| Risk | How to create in a dedicated test DB | Result to prove |
|---|---|---|
| Unique violation | INSERT the same operation_id twice | No duplicate business effect |
| Foreign key violation | INSERT child without parent | DB rejects, no orphan |
| Check violation | Negative quantity or amount | Real constraint works |
| Statement timeout | Controlled waiting query with short timeout | Timeout classified, Connection cleaned up |
| Lock wait | Hold lock on Connection A, B waits | Wait limit enforced, test does not hang |
| Deadlock | Two transactions acquire locks in reverse order | DB detects, app rolls back/retries properly |
| Serialization failure | Controlled concurrent read/write schedule | Entire transaction retried when safe |
| Pool exhaustion | Hold enough Connections in a small test pool | Borrow timeout and proper recovery |
| Network disconnect | Proxy cuts network in an isolated test | System handles broken connection; does not blindly retry COMMIT |
| Read replica lag | Use appropriate test replica topology | Read-your-writes flows do not read stale outside contract |

Do not use random sleeps or shut down all of PostgreSQL just to test a CHECK constraint. Each test should target a **specific failure mode** with the smallest possible blast radius.

### 15.3. Checking for Connection leaks

With a bounded test pool, a test case can:

1. Call the repository multiple times, alternating between failures and successes.
2. Monitor active/pending Connection counts.
3. Ensure Connections are returned after transactions finish.
4. Run a new query after the failures to confirm the pool is still functional.
5. Set a test timeout and close the pool in teardown.

**Checking that the method returns without an exception is not enough.** Connection leaks often surface only after multiple calls or sufficiently high concurrency.

### 15.4. COMMIT failures require a reconciliation protocol

If a client sends COMMIT and times out, the DB state may already be committed. A test that only asserts Java throws an exception does not prove the business operation rolled back.

A sound design stores **operation_id within the same transaction** with a unique constraint. After an unknown-outcome failure, the application reconciles against an authoritative data source and returns the appropriate status. When using an asynchronous replica, not finding the record on the replica does not guarantee the commit did not happen on the primary.

Do not assume a network proxy can achieve a 100% probability of hitting the exact moment where **the server committed but the client did not receive the response**. If a test cannot precisely control that timing, state clearly which connection-failure path it proves rather than claiming it fully proved unknown commit outcomes.

## 16. Persistence Performance Testing vs. Business Benchmarks

A functional integration test should not fail simply because a query takes 12 ms instead of 10 ms on different CI machines. Conversely, changes that introduce **N+1 queries**, drop indexes, or hold transactions for seconds can cause production failures even when the final data is correct.

Separate into:

- **Functional persistence integration tests:** verify data, SQL, constraints, and transactions are correct.
- **Performance/regression tests:** measure throughput, p95/p99, query counts, lock waits, index plans, and pools under representative load.
- **Resilience tests:** verify recovery, idempotency, timeouts, and behavior when the DB is slow/disconnected.

### 16.1. The N+1 trap

~~~text
SELECT orders for 100 customers: 1 query
SELECT items for each order: 100 queries
=> 101 round trips
~~~

Business unit tests with fakes typically miss the 101 SELECTs. Integration tests can count SQL queries via instrumentation, or benchmark round trips when increasing orders from 1 to 100, thereby catching N+1.

Do not make query counts overly brittle assertions if valid batching/fetch-plan changes do not hurt SLOs. What matters is catching **abnormal growth and real bottlenecks**.

### 16.2. EXPLAIN and representative data

PostgreSQL example:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, tenant_id, operation_id
FROM orders
WHERE tenant_id = 7
ORDER BY id DESC
LIMIT 20;
~~~

**EXPLAIN ANALYZE executes the SQL statement**; for SELECT tests it usually does not modify data, but for DML it modifies data and must run in a controlled transaction. Execution plans depend on statistics, table size, and environment. A test table with only 3 rows does not reflect query behavior on a production table with millions of rows.

Test with data of realistic distribution and scale, control permissions, and never run destructive load tests on a shared database.

### 16.3. Layer-by-layer observability

| Metric | Detects |
|---|---|
| Query count per request | N+1, redundant queries |
| JDBC query duration | Slow SQL, mapping, or network |
| Pool connection acquire time | Pool exhaustion, connection leaks |
| Transaction duration | Holding locks/snapshots too long |
| Lock wait p95/p99 | Data contention |
| Rows read/returned | Overly broad queries, improper pagination |
| WAL/replication lag | Impact of large batch/write transactions |
| API latency p95/p99 | User-perceived impact |

Metric names are observability concepts, not default names from any specific framework. The goal is to separate **logic bugs**, **integration bugs**, and **workload-induced slowdowns**.

## 17. Test Data, Isolation, and Cleanup

An integration test that passes locally on a developer's machine but fails randomly on CI is more often due to **shared state** than wrong SQL.

### 17.1. Fixtures must be deterministic

Test data should be created via code or fixed migrations/seeds, avoiding reliance on:

- Leftover data from previous test runs.
- Current wall-clock time altering conditions.
- Identity IDs always equaling 1 when suites run in parallel.
- SELECT ordering without an ORDER BY clause.
- Default timezone of the CI runner.
- Random data without logging seeds for reproduction.
- External services containing uncontrolled data.

For example, a pagination test must specify ORDER BY on a stable column plus a tie-breaker. Row positions cannot be asserted if the query has no defined order.

### 17.2. Four common isolation strategies

| Strategy | Advantages | Considerations |
|---|---|---|
| Separate database/container per test class | High isolation | Takes time and resources |
| Separate schema per test | Easier to run in parallel | Migrations and search_path must be configured properly |
| TRUNCATE/DELETE in BeforeEach | Simple when suite runs sequentially | Careful with foreign keys, identities, and parallel tests |
| Rollback test transaction | Fast cleanup for some integration tests | Can mask real commits and does not cover writes on Connections outside the test |

Do not choose auto-rollback by default for **every** test. Tests that need to prove COMMIT/rollback must end the real application transaction and verify using an independent Connection.

### 17.3. Parallel test execution

If two tests both TRUNCATE orders in a shared database, test A can wipe test B's fixture while B is querying. The result easily turns into flaky tests.

How to handle: separate test databases/schemas, or disable parallel execution for test groups sharing a DB. Do not increase JUnit retry counts to mask isolation bugs.

### 17.4. Cleanup when tests fail

Use lifecycle hooks or framework resource management to clean up Connections, DataSources, containers, executor threads, and network proxies **even when assertions fail**.

If a transaction is intentionally kept open to test lock waits, teardown must roll back/close all Connections and cancel running Futures so blocked backends do not affect subsequent tests.

## 18. Repository Contract Testing and Choosing Test Doubles

When multiple adapters exist (JDBC, JPA, in-memory, remote store), a shared **repository contract test** can be defined: every implementation must satisfy basic rules like create/read, duplicate handling, or isolation according to the contract.

However, the shared contract should only contain guarantees actually **promised by both implementations**. Do not force an in-memory HashMap fake to accurately simulate all SQLSTATEs, MVCC, or crash recovery. Those properties require dedicated integration tests for the database adapter.

### 18.1. Example matrix

| Contract | Fake | JdbcOrderRepository + PostgreSQL |
|---|---|---|
| Service only calls save when data is valid | Yes | No need to repeat identically |
| Returns ID assigned by repository | Possible | Yes |
| Persists/reads exact amount | Possible | Mandatory |
| UNIQUE operation_id | Fake can simulate | Mandatory real DB |
| Parent/child foreign key | Cannot reliably simulate | Mandatory real DB |
| Rollback after second failure | Does not prove DB | Mandatory real DB |
| SQL injection/mapping | No | Mandatory real DB |
| Pool cleanup/network errors | No | Separate adapter/pool/resilience tests |

**Principle:** test at the lowest layer sufficient to prove the risk, and add integration tests wherever infrastructure boundaries can fail.

## 19. From Requirements to Test Cases: Recommended Matrix

Suppose the business requirement is **“place an order with accurate value and never create an order missing its lines”**. A matrix more complete than a single happy-path test:

| Requirement/Risk | Appropriate Test | Why |
|---|---|---|
| Orders without lines must be rejected | Business unit test | No DB needed to test validation |
| Quantity <= 0 must not be accepted | Business unit + DB CHECK integration | Domain and DB are two layers of defense |
| Accurate total price calculation | Business unit + mapping test | Formula and NUMERIC type conversion |
| Only one repository call from service | Interaction unit test | Verifies service decision |
| SQL creates order and items properly | Persistence integration | Requires PostgreSQL |
| Child failure must roll back parent | Persistence integration | Requires real transaction |
| Duplicate operation ID does not create two operations | Integration + idempotency flow | Requires UNIQUE and replay handling |
| Old app does not break during expand migration | Upgrade/compatibility integration | Requires schema and two code versions |
| Two competing requests do not break invariants | Concurrency integration | Requires multiple Connections/isolation |
| Pool does not leak after errors | Pool integration/resilience | Requires real driver/pool |
| Fast queries at large data scale | Performance regression | Requires representative workload/plan/metrics |

A business scenario can be verified **at multiple layers** when different risks exist. For instance, positive quantity needs validation for clear feedback and a DB CHECK so no write path bypasses the invariant.

## 20. CI/CD: Which Tests Run at Which Stage?

~~~text
Developer / Pull Request
       |
       +-- Domain/service unit tests
       |      fast, run frequently
       |
       +-- Repository integration tests
       |      PostgreSQL/Testcontainers + migrations
       |
       +-- Static SQL/schema checks
       |      migration order, checksum, lint
       |
       v
Merge / Staging
       |
       +-- Upgrade tests from representative production schema
       +-- API + PostgreSQL end-to-end smoke tests
       +-- Concurrency/transaction recovery tests
       |
       v
Release qualification
       |
       +-- Performance/lock/pool tests on representative synthetic data
       +-- Controlled fault injection
       +-- Backup/restore and migration recovery drills when needed
~~~

Exact cadence depends on CI budget and risk level; not every pull request needs to spin up an HA cluster and inject network partitions.

### 20.1. Optimizing speed without losing evidence

- Business unit tests do not start Spring context/DB if unnecessary.
- Reuse containers **within a controlled suite scope** when it does not make tests interdependent.
- Run database integration tests in a separately tracked group.
- Keep fixture data minimal enough to expose the risk, while performance tests use representative data.
- Cache dependencies/images appropriately; pin DB/driver versions when repeatability matters.
- Use test tags such as unit, integration, slow, and resilience to orchestrate the pipeline.
- When tests fail, capture **SQLSTATE, safe query context, migration version, and container logs**, without leaking passwords/PII.

### 20.2. Completion criteria instead of test count alone

A high number of JUnit methods does not equate to good tests. Evaluate:

1. Do tests verify **critical invariants** or merely verify method calls?
2. Does the DB boundary run on an engine and schema equivalent to production?
3. Are **failure paths** tested alongside happy paths?
4. Are states asserted **after COMMIT/ROLLBACK**?
5. Can failures be reproduced with the fixture/seed/migration version?
6. Can tests run independently, in parallel as designed, and without production data?
7. Do test results produce evidence matching the risks being mitigated?

## 21. Common Misconceptions

| Mistake | Why it is wrong | Right approach |
|---|---|---|
| “Mock repository tests are enough to prove SQL is right.” | Mocks do not run JDBC/SQL | Adapter integration tests with a real DB |
| “All business tests are unit tests.” | Business rules also have multi-layer tests | Separate intent from scope |
| “Integration tests don't check business logic.” | They can run full business workflows | Define objective and scope |
| “Green on H2 means PostgreSQL will definitely work.” | SQL dialects/isolation differ | Test on real PostgreSQL for PG risks |
| “assertThrows proves rollback.” | Partial commit could have occurred before the error | Query state back via an independent Connection |
| “Auto-rolling-back @Transactional test proves commit.” | The test may never have truly COMMITted | Use tests not masked by outer rollback |
| “One Connection is enough for concurrency tests.” | No two independent transactions | Use multiple Connections and coordination |
| “Sleep 100 ms makes race condition tests stable.” | Scheduler/DB timing is non-deterministic | Latches/barriers/timeouts and observation |
| “COUNT(*) = 0 always proves rollback.” | Could have queried the wrong tenant/schema or bad fixture | Use unique operation IDs, right DB, and full assertions |
| “Production migrations don't need to run in tests.” | Test schema may diverge from production | Run real migrations in integration tests |
| “Tests sharing a DB are safe in parallel.” | TRUNCATE/fixtures can overwrite each other | Schema/container isolation or sequential runs |
| “Commit SQLException means nothing was saved.” | Response may be lost after commit | Idempotency and reconciliation |
| “Performance tests should assert SQL < 10 ms on all CI.” | Resource noise across runners | Measure regression by appropriate workload/metrics |
| “Fakes must simulate deadlocks and MVCC too.” | Easy to build a model differing from real engine | Unit test policies, integration test DB |
| “Green tests mean production needs no observability.” | Load, data, and infra can differ | Metrics, tracing, backup/restore, and operations |

## 22. Case Study Exercises

### Exercise 1 — Is a mock enough?

A JUnit test mocks OrderRepository to return ID 101 and the service returns ID 101. Does this prove the orders table has data?

**Hint:** no. The test only proves the call and return value per the mock. You need an integration test running real SQL followed by SELECT.

### Exercise 2 — Validation and CHECK

The service rejects quantity = 0. Are a DB CHECK(quantity > 0) and constraint tests needed?

**Hint:** likely yes because write paths outside the service may exist. Unit tests protect business decisions; integration tests prove DB constraints.

### Exercise 3 — Child INSERT failure

Order INSERT succeeds, the first item succeeds, the second item has a duplicate SKU and fails. Is assertThrows alone enough?

**Hint:** not yet. Query with a new Connection to confirm both parent/child rolled back.

### Exercise 4 — @Transactional on tests

A Spring integration test has @Transactional, calls service.create, queries and sees the row, and finishes with an automatic rollback. Has it proved production COMMIT works?

**Hint:** not necessarily. Need a test that truly ends the transaction and reads via an independent Connection.

### Exercise 5 — H2 and PostgreSQL

The repository uses PostgreSQL ON CONFLICT and JSONB, but the unit suite uses H2. Why are PostgreSQL integration tests still needed?

**Hint:** syntax, types, and isolation may differ; H2 does not guarantee PG compatibility.

### Exercise 6 — Schema evolution

The application added a NOT NULL column. Tests only spin up an empty database and INSERT new data successfully. What risk remains untested?

**Hint:** legacy rows containing NULL; upgrade migrations could fail. Need tests starting from old schema/data versions.

### Exercise 7 — Concurrent update

A test uses a HashMap with two sequential method calls and claims there are no lost updates. Why is this insufficient?

**Hint:** no real transactions/snapshots/locks. Need two concurrent Connections and invariant assertions.

### Exercise 8 — Retry serialization

A unit test mocks SQLException SQLSTATE 40001 to verify the service retries 3 times. Does it prove the real SQL can safely retry?

**Hint:** no. It only proves the policy; integration tests are needed to check rollback, new transactions, and final data.

### Exercise 9 — Shared test data

Two integration tests run in parallel; one TRUNCATEs orders in BeforeEach while the other is SELECTing orders. Tests fail intermittently. How to fix?

**Hint:** give each test its own schema/database or run state-sharing groups sequentially; do not mask with JUnit retries.

### Exercise 10 — Commit timeout

The client sends COMMIT and loses the response. The test asserts that the service throws PersistenceException. What else must be verified?

**Hint:** the business operation may have committed. Need operation_id/idempotency, DB reconciliation, and no duplicate writes.

## 23. Summary and Application

**Business testing** asks *“does the application make the right decisions according to domain rules?”*. **Persistence integration testing** asks *“are those decisions and operations faithfully carried out across real JDBC, SQL, transactions, schemas, and DBMS?”*. These are two intersecting axes, not mutually exclusive labels.

Use **unit tests with fakes/mocks** to test validation, calculations, and policies quickly with clear failure diagnostics. Use **PostgreSQL integration tests** to prove SQL, mapping, constraints, rollback, migrations, and concurrency control; on failure paths, inspect **real post-failure data**, not just exceptions. Use isolated environments, real migrations, repeatable fixtures, and independent Connections when verifying commits.

**No single test type alone is enough to protect all of persistence.** A sound strategy matches the right test to the right risk, adds performance/resilience tests where needed, and ensures every conclusion drawn from tests aligns with the components that actually ran.

### 14.3. SQLSTATE matters more than the message

PostgreSQL can report **40001** for serialization failure and **40P01** for deadlock. Tests should check error types/states per contract rather than asserting exact exception text (which can vary by driver, version, and locale).

Retries must execute the **entire transaction on a new Connection** if the previous transaction was rolled back; do not retry only a final UPDATE using data read from a stale snapshot.
