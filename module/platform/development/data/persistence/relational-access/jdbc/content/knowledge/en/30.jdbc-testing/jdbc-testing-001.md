# Distinguishing Mapping Logic Testing from Driver Integration Testing in JDBC

A Java method that reads data with JDBC typically performs **two different jobs**: converting values from a `ResultSet` into Java objects, and actually communicating with the database through `Connection`, `PreparedStatement`, the JDBC driver, and SQL. These two jobs may sit together in just a few lines of code, yet they require **two types of tests with different goals**.

For example, a repository class reads a `credit_limit` column of type `NUMERIC` into a `BigDecimal`, and reads `referrer_id` of type `BIGINT NULL` into a `Long`. A unit test can verify the rule "SQL NULL must become Java `null`" using fake data. However, that test **does not prove** that the real driver converts the type properly, that the SQL query is valid on PostgreSQL, that the table exists, or that transactions roll back as expected.

This lesson belongs to the **JDBC Testing** chapter of the JDBC module. We will clearly distinguish **mapping logic testing (unit tests)** from **driver integration testing (integration tests)**, design test boundaries, write Java and JUnit examples, choose test data and databases, verify transactions, data types, parameterized SQL, and examine differences that only surface when running with a real driver.

## 1. Two Types of Tests Verify Two Contracts

A typical data access flow:

```text
Service / business logic
        |
        v
CustomerRepository
        |
        +---- SQL + PreparedStatement + Connection ----> JDBC driver
        |                                                   |
        |                                                   v
        |                                              Real DBMS
        |                                                   |
        +<--------------------------- ResultSet -------------+
        |
        v
CustomerRowMapper / mapping function
        |
        v
Customer (domain object)
```

Key boundaries:

- **Mapping logic** decides which columns to read, how to interpret `NULL`, which Java types to construct the object with, and which data validation rules to enforce.
- **Driver integration** decides whether the SQL can execute, what values/metadata the driver returns, which JDBC APIs are supported, how transactions behave, and whether resources are closed properly.

| Criterion | Mapping Logic Unit Test | Integration Test with Real JDBC Driver |
|---|---|---|
| Goal | Prove Java data transformations/branches are correct | Prove Java + driver + SQL + DBMS work together properly |
| Depends on a running database | No | Yes |
| Subject under test | Pure functions, mappers, sometimes a mocked `ResultSet` | Real `DataSource`, `Connection`, `PreparedStatement`, `ResultSet` |
| Speed | Usually fast; easy to run thousands of tests | Slower due to DB startup, connections, DDL, and I/O |
| Ease of simulating edge values | Very easy: `null`, large numbers, unusual states | Requires representative schema and fixtures |
| Detects invalid SQL syntax / wrong binding | Not guaranteed | Yes |
| Detects data type / driver differences | Not guaranteed | Yes |
| Detects unexpected rollback / commit behavior | Not guaranteed | Yes, if the test is designed properly |
| Confidence for production | Limited to simulated logic | Higher if DBMS/driver/configuration match production |

**Do not choose one to eliminate the other.** Unit tests quickly pinpoint mapper bugs; integration tests verify the real boundary where many critical JDBC bugs occur.

## 2. Why Mocking `ResultSet` Cannot Replace a Driver

Suppose we have this code:

```java
long referrerId = rs.getLong("referrer_id");
Long value = rs.wasNull() ? null : referrerId;
```

In JDBC, `getLong(...)` returns `0` when the SQL column is `NULL`; `wasNull()` reports whether **the value just read** was SQL NULL. A unit test using mocks can verify that the mapper calls `wasNull()` immediately after `getLong(...)`.

With a mock, however, you can configure:

```java
when(rs.getLong("referrer_id")).thenReturn(0L);
when(rs.wasNull()).thenReturn(true);
```

The test author **chose** both return values themselves. The test does not access a real SQL `BIGINT NULL` column, does not confirm that the driver supports `getLong("referrer_id")`, and does not catch a misspelled column label in the SQL.

Look at each part of the verification:

```text
Problem: SQL NULL -> Java null

Unit test:
  simulate rs.getLong(...) == 0 and rs.wasNull() == true
  -> mapper must return Long null
  -> verifies conditional logic and read ordering

Integration test:
  INSERT a row with referrer_id IS NULL on a real DB
  -> SELECT using a real PreparedStatement
  -> real ResultSet returns the value and wasNull()
  -> repository returns Customer.referrerId() == null
  -> verifies driver, column name, SQL, schema, and mapper together
```

A unit test proves **if the input matches what was simulated, the Java code handles it properly**. An integration test proves **real input from the DB matches the contract the code expects**.

## 3. Which Parts Should Be Separated for Testability?

You do not need to build a custom framework just to test JDBC, but you should separate two small responsibilities:

1. `CustomerMapping`: converts read data into `Customer`, including validation rules.
2. `CustomerRepository`: holds the SQL, acquires connections, binds parameters, closes resources, and invokes the mapping.

This separation lets you write **database-free** unit tests for pure rules, and integration tests for the **end-to-end** JDBC path.

Suppose the test schema is:

```sql
CREATE TABLE customers (
    id          BIGINT PRIMARY KEY,
    full_name   VARCHAR(100) NOT NULL,
    credit_limit NUMERIC(14, 2) NOT NULL
        CHECK (credit_limit >= 0),
    referrer_id BIGINT NULL
);
```

Mapping contract:

| SQL Column | Type in Sample DB | Java Field | Testing Notes |
|---|---|---|---|
| `id` | `BIGINT NOT NULL` | `long id` | Primary key and integer bounds |
| `full_name` | `VARCHAR(100) NOT NULL` | `String fullName` | Unicode, blank strings, distinct from `NULL` |
| `credit_limit` | `NUMERIC(14,2) NOT NULL` | `BigDecimal creditLimit` | Precision, scale, do not use `double` |
| `referrer_id` | `BIGINT NULL` | `Long referrerId` | Distinguish SQL NULL from value 0 |

### 3.1. Domain Object

Example using a Java **record** (Java 16+, suitable for Java 17 and above):

```java
import java.math.BigDecimal;
import java.util.Objects;

public record Customer(
        long id,
        String fullName,
        BigDecimal creditLimit,
        Long referrerId) {

    public Customer {
        if (id <= 0) {
            throw new IllegalArgumentException("id must be positive");
        }
        if (fullName == null || fullName.isBlank()) {
            throw new IllegalArgumentException("Customer name is missing");
        }
        Objects.requireNonNull(creditLimit, "creditLimit");
        if (creditLimit.signum() < 0) {
            throw new IllegalArgumentException(
                    "Credit limit must not be negative");
        }
    }
}
```

Validation in the constructor is **Java logic**, so it needs no database to test. The `CHECK` constraint in the DB is a **database contract** that must be verified separately. Both may guard the same invariant, but they report errors at different layers.

### 3.2. Mapper: One Pure Function and One `ResultSet` Extractor

```java
import java.math.BigDecimal;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class CustomerMapping {
    private CustomerMapping() {}

    // Pure part: does not depend on Connection, ResultSet, or driver.
    public static Customer toDomain(
            long id, String name, BigDecimal credit,
            Long referrerId) {

        String normalized = name == null ? null : name.trim();
        return new Customer(id, normalized, credit, referrerId);
    }

    // JDBC boundary: reads each column from ResultSet.
    public static Customer fromResultSet(ResultSet rs)
            throws SQLException {

        long id = rs.getLong("id");
        String name = rs.getString("full_name");
        BigDecimal credit = rs.getBigDecimal("credit_limit");

        long rawReferrerId = rs.getLong("referrer_id");
        // Must be called immediately after getLong("referrer_id").
        Long referrerId = rs.wasNull() ? null : rawReferrerId;

        return toDomain(id, name, credit, referrerId);
    }
}
```

We have **two kinds of rules** to test:

- `toDomain(...)`: trims the name, rejects negative credit limits, and preserves exact `BigDecimal` and `null` values.
- `fromResultSet(...)`: uses the right column labels, getter APIs, `wasNull()` call order, and propagates JDBC exceptions to the caller.

If `fromResultSet(...)` reads the wrong column name, a mock can still be configured to "agree" with that mistake. Only a real integration test proves that the real query returns `full_name` and the other columns according to contract.

## 4. Unit Testing Pure Mapping Logic with JUnit

When a function does not need a `DataSource`, do not spin up a database just to test it.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class CustomerMappingUnitTest {

    @Test
    void trimsNameAndPreservesNullReferrer() {
        Customer customer = CustomerMapping.toDomain(
                7L, "  Mai An  ",
                new BigDecimal("123.40"), null);

        assertEquals(7L, customer.id());
        assertEquals("Mai An", customer.fullName());
        assertEquals(new BigDecimal("123.40"),
                customer.creditLimit());
        assertNull(customer.referrerId());
    }

    @Test
    void rejectsNegativeCreditLimit() {
        assertThrows(IllegalArgumentException.class, () ->
                CustomerMapping.toDomain(
                        8L, "Binh",
                        new BigDecimal("-0.01"), null));
    }

    @Test
    void keepsZeroDifferentFromNull() {
        Customer zero = CustomerMapping.toDomain(
                9L, "Lan", BigDecimal.ZERO, 0L);

        assertEquals(Long.valueOf(0L), zero.referrerId());
    }

    @Test
    void requiresNameAfterNormalization() {
        assertThrows(IllegalArgumentException.class, () ->
                CustomerMapping.toDomain(
                        10L, "   ", BigDecimal.ZERO, null));
    }
}
```

These tests are fast, deterministic, and independent of database state. They do **not** verify `SQL SELECT`, `PreparedStatement`, transactions, or the JDBC driver.

Note: the example keeps `referrerId=0` to distinguish it from `null` in Java logic; if a real schema has a foreign key to customers, a value of `0` may be invalid. Business rules and DB constraints should align in a real design.

## 5. Unit Testing the `ResultSet` Extractor with Mocks

You can use **Mockito** to test the `ResultSet` extraction boundary without a database. Mockito is an **external test library outside the JDK**, not a JDBC API; the corresponding test dependency must be configured.

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;
import java.sql.ResultSet;
import java.sql.SQLException;
import org.junit.jupiter.api.Test;
import org.mockito.InOrder;

class CustomerResultSetMapperTest {

    @Test
    void mapsSqlNullFromMockResultSet() throws SQLException {
        ResultSet rs = mock(ResultSet.class);

        when(rs.getLong("id")).thenReturn(51L);
        when(rs.getString("full_name")).thenReturn("  Hoa  ");
        when(rs.getBigDecimal("credit_limit"))
                .thenReturn(new BigDecimal("500.00"));

        when(rs.getLong("referrer_id")).thenReturn(0L);
        when(rs.wasNull()).thenReturn(true);

        Customer actual = CustomerMapping.fromResultSet(rs);

        assertEquals(51L, actual.id());
        assertEquals("Hoa", actual.fullName());
        assertEquals(new BigDecimal("500.00"),
                actual.creditLimit());
        assertNull(actual.referrerId());

        // Verify the mapper checks NULL immediately after reading
        // the referrer_id value.
        InOrder order = inOrder(rs);
        order.verify(rs).getLong("referrer_id");
        order.verify(rs).wasNull();
    }

    @Test
    void mapsNonNullReferrer() throws SQLException {
        ResultSet rs = mock(ResultSet.class);

        when(rs.getLong("id")).thenReturn(52L);
        when(rs.getString("full_name")).thenReturn("Nam");
        when(rs.getBigDecimal("credit_limit"))
                .thenReturn(new BigDecimal("0.00"));
        when(rs.getLong("referrer_id")).thenReturn(7L);
        when(rs.wasNull()).thenReturn(false);

        Customer actual = CustomerMapping.fromResultSet(rs);

        assertEquals(Long.valueOf(7L), actual.referrerId());
    }

    @Test
    void propagatesJdbcReadFailure() throws SQLException {
        ResultSet rs = mock(ResultSet.class);

        when(rs.getLong("id")).thenReturn(53L);
        when(rs.getString("full_name")).thenReturn("Lan");
        when(rs.getBigDecimal("credit_limit"))
                .thenThrow(new SQLException("Column read error"));

        assertThrows(SQLException.class,
                () -> CustomerMapping.fromResultSet(rs));
    }
}
```

**What makes this test meaningful:** it specifically verifies that the mapper uses `wasNull()` to distinguish `0` from `NULL`. With `getLong(...)`, checking too late will no longer reflect the target column, because `wasNull()` only reports the status of the most recent read.

**However, mocks have clear limitations:**

- No real SQL and no real schema.
- Does not verify `ResultSetMetaData`, JDBC types, precision/scale, or encoding.
- Cannot tell whether `getBigDecimal("credit_limit")` is supported by the driver for the real column.
- Does not detect SQL syntax differences across PostgreSQL, MySQL, Oracle, or SQL Server.
- Does not test connection pools, commits, rollbacks, locks, or timeouts.

Do not over-rely on assertions like `verify(ps).setLong(1, id)` to conclude a repository is correct. Those mock interactions only prove **Java method calls**, not that the SQL executed safely or produced the right data.

## 6. Real Repository: The Boundary Needing Integration Tests

To see the full JDBC path, build a real repository backed by a `DataSource`. It keeps parameterized SQL, closes resources via `try-with-resources`, and delegates to `CustomerMapping.fromResultSet(...)`.

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Types;
import java.util.Objects;
import java.util.Optional;

public final class CustomerRepository {
    private final DataSource dataSource;

    public CustomerRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(
                dataSource, "dataSource");
    }

    public void insert(Customer customer) throws SQLException {
        String sql = "INSERT INTO customers "
                + "(id, full_name, credit_limit, referrer_id) "
                + "VALUES (?, ?, ?, ?)";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {

            ps.setLong(1, customer.id());
            ps.setString(2, customer.fullName());
            ps.setBigDecimal(3, customer.creditLimit());

            if (customer.referrerId() == null) {
                ps.setNull(4, Types.BIGINT);
            } else {
                ps.setLong(4, customer.referrerId());
            }

            if (ps.executeUpdate() != 1) {
                throw new SQLException("Did not INSERT exactly one customer");
            }
        }
    }

    public Optional<Customer> findById(long customerId)
            throws SQLException {

        String sql =
                "SELECT id, full_name, credit_limit, referrer_id "
                + "FROM customers WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {

            ps.setLong(1, customerId);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }
                Customer customer =
                        CustomerMapping.fromResultSet(rs);

                if (rs.next()) {
                    throw new SQLException(
                            "Primary key query returned more than one row");
                }
                return Optional.of(customer);
            }
        }
    }

    public Optional<Customer> findByName(String name)
            throws SQLException {

        String sql =
                "SELECT id, full_name, credit_limit, referrer_id "
                + "FROM customers WHERE full_name = ? ORDER BY id";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {

            ps.setString(1, name);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }
                return Optional.of(
                        CustomerMapping.fromResultSet(rs));
            }
        }
    }

    public int changeCreditLimit(long id, BigDecimal value)
            throws SQLException {

        String sql = "UPDATE customers SET credit_limit = ? "
                + "WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {

            ps.setBigDecimal(1, value);
            ps.setLong(2, id);
            return ps.executeUpdate();
        }
    }
}
```

**Transaction scope of the example:** each method executes **one SQL statement per call**, using the default auto-commit mode of the acquired connection. In an application with multi-step transactions, let the service layer own **one shared connection**, disable auto-commit, and manage commit/rollback; do not combine multiple methods that each open their own connection and treat them as an atomic transaction.

This repository contains things pure unit tests cannot verify: the SQL query, `?` binding order, `BIGINT` and `NUMERIC` parameter types, `executeUpdate()` counts, real driver `ResultSet` values, DB constraints, and closing real connections.

## 7. What Is Driver Integration Testing?

**Driver integration testing** must travel through the real JDBC path:

```text
JUnit test
  |
  +-> DataSource / DriverManager
       |
       +-> Real JDBC driver
            |
            +-> Running real DBMS
                 |
                 +-> schema, constraints, transactions, types
```

Tests should use **the same DBMS family** as the deployment target when verifying product-specific features. For instance, if the application targets PostgreSQL, there should be at least one integration test suite running against PostgreSQL and **pgJDBC**, rather than relying solely on H2 in PostgreSQL compatibility mode.

An in-memory database can still be useful for fast repository checks or testing basic CRUD flows, but **it does not replace** verifying the driver, SQL dialect, types like `TIMESTAMPTZ`, constraints/locking, and transactions on the target DBMS.

### 7.1. Options for Provisioning a Test Database

| Approach | Advantages | Limitations |
|---|---|---|
| DBMS installed in CI/lab environment | Close to real systems; deep configuration control | Requires lifecycle management, isolation, and data management |
| Temporary database container | Starts a clean environment; easy per-suite isolation | Requires Docker/container runtime and matching images |
| Shared test database | Has large schemas/datasets; convenient for benchmarks | Risk of tests interfering with each other; requires schema, user, cleanup |
| H2/SQLite/fake driver | Fast, minimal infrastructure | **Does not prove** behavior of real PostgreSQL/MySQL/Oracle drivers |

**Testcontainers** is one option for running database containers in Java integration tests, though it is a library outside the JDK and requires an active container runtime. The next example uses PostgreSQL + Testcontainers + JUnit Jupiter, so the corresponding test dependencies and PostgreSQL driver must be on the classpath. Dependency versions are not pinned here because you should pick a compatible set for your project.

## 8. Integration Test Example with PostgreSQL, Testcontainers, and JUnit 5

This example uses a PostgreSQL 16 container in an isolated test environment. The image tag is illustrative; projects should pin a version close to production and track security updates.

### 8.1. Starting the Container and Schema

```java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;
import javax.sql.DataSource;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.postgresql.ds.PGSimpleDataSource;

@Testcontainers
class CustomerRepositoryPgIT {

    @Container
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    private DataSource dataSource;
    private CustomerRepository repository;

    @BeforeEach
    void setUp() throws SQLException {
        PGSimpleDataSource pgDataSource = new PGSimpleDataSource();
        pgDataSource.setURL(postgres.getJdbcUrl());
        pgDataSource.setUser(postgres.getUsername());
        pgDataSource.setPassword(postgres.getPassword());

        dataSource = pgDataSource;
        repository = new CustomerRepository(dataSource);

        // Independent schema fixture for each test in this class.
        try (Connection connection = dataSource.getConnection();
             Statement st = connection.createStatement()) {

            st.execute("DROP TABLE IF EXISTS customers");
            st.execute("""
                CREATE TABLE customers (
                    id BIGINT PRIMARY KEY,
                    full_name VARCHAR(100) NOT NULL,
                    credit_limit NUMERIC(14, 2) NOT NULL
                        CHECK (credit_limit >= 0),
                    referrer_id BIGINT NULL
                )
                """);
        }
    }

    @Test
    void mapsNullFromRealPostgresResultSet()
            throws SQLException {

        repository.insert(new Customer(
                101L, "Mai An",
                new BigDecimal("123.40"), null));

        Customer actual = repository.findById(101L)
                .orElseThrow();

        assertEquals(101L, actual.id());
        assertEquals("Mai An", actual.fullName());
        assertEquals(
                new BigDecimal("123.40"), actual.creditLimit());
        assertNull(actual.referrerId());
    }

    @Test
    void mapsNonNullReferrerAndDecimalScale()
            throws SQLException {

        repository.insert(new Customer(
                102L, "Lan",
                new BigDecimal("50.00"), 101L));

        Customer actual = repository.findById(102L)
                .orElseThrow();

        assertEquals(Long.valueOf(101L), actual.referrerId());
        assertEquals(0,
                new BigDecimal("50.00")
                        .compareTo(actual.creditLimit()));
    }

    @Test
    void parameterizedSearchTreatsInputAsData()
            throws SQLException {

        repository.insert(new Customer(
                103L, "Binh", new BigDecimal("0.00"), null));

        String maliciousLookingName = "' OR 1=1 --";

        assertTrue(repository
                .findByName(maliciousLookingName)
                .isEmpty());

        assertTrue(repository.findByName("Binh").isPresent());
    }

    @Test
    void databaseConstraintRejectsNegativeCredit()
            throws SQLException {

        repository.insert(new Customer(
                104L, "Chi", BigDecimal.ZERO, null));

        SQLException error = assertThrows(
                SQLException.class,
                () -> repository.changeCreditLimit(
                        104L, new BigDecimal("-1.00")));

        assertNotNull(error.getSQLState());
        assertEquals(
                BigDecimal.ZERO.setScale(2),
                repository.findById(104L)
                        .orElseThrow().creditLimit());
    }
}
```

These snippets live inside the same `CustomerRepositoryPgIT` class; they rely on `Customer`, `CustomerMapping`, and `CustomerRepository` from earlier sections. SQL text blocks `"""` require Java 15+; because the example uses records, Java 17+ is appropriate.

**What is genuinely verified:**

- PostgreSQL accepts `CREATE TABLE` with `NUMERIC(14,2)` and `CHECK`.
- pgJDBC maps `NUMERIC` to `BigDecimal` and reads the value from `ResultSet`.
- SQL `NULL` in `referrer_id` passes through `getLong` + `wasNull` to become `null`.
- `PreparedStatement.setNull(4, Types.BIGINT)` actually writes a NULL value.
- SQL with `?` treats strings containing SQL-like syntax as **data**, not SQL commands.
- The `CHECK` constraint is enforced by the DB; a real `SQLException` occurs, not one fabricated by a mock.
- Try-with-resources closes real statements, result sets, and connections along execution paths.

**Limitation of the example:** `PGSimpleDataSource` creates connections through the driver directly, **not a production connection pool**. This test checks the driver, SQL, and repository. If the system uses HikariCP or another pool, add tests with the **real pool and real configuration** to verify connection borrowing/returning, state reset, and connection error handling.

### 8.2. Why Does Setup Use a Clean Database?

Integration tests can fail intermittently if they inherit data from other tests. In this example, `@BeforeEach` drops and recreates the table inside a container dedicated to the test class.

In large projects with parallel tests, **do not share a single schema and run `DROP TABLE` concurrently**. Instead, you can:

- Use a separate schema per test or test class.
- Use an independent container/database per test group.
- Run migrations and then clean fixtures in a controlled order.
- Enable parallel execution only after an isolation strategy is guaranteed.

Running real migrations using the project's migration tool in integration tests is usually better than copying a `CREATE TABLE` that differs from production. The example here uses short DDL so the lesson stays **self-contained** and easy to inspect.

## 9. How Fast Unit Tests Differ from Integration Tests in Determining Expectations

Suppose a unit test writes:

```java
when(rs.getBigDecimal("credit_limit"))
        .thenReturn(new BigDecimal("125.50"));
assertEquals(new BigDecimal("125.50"),
        CustomerMapping.fromResultSet(rs).creditLimit());
```

This result only shows that the mapper returns the exact object the mock supplied. It **does not prove** that the DB stores `125.50` or that the driver preserves two decimal places properly.

In an integration test, the expected value must come from the **data contract**, not from the function under test itself:

```java
repository.insert(new Customer(
        200L, "Thu", new BigDecimal("125.50"), null));

Customer actual = repository.findById(200L).orElseThrow();

assertEquals(0, new BigDecimal("125.50")
        .compareTo(actual.creditLimit()));
```

This snippet is inside a test method where `repository` is configured as in the previous section. It verifies the real write/read round-trip, yet if both methods share a symmetric bug, a round-trip test could still pass. When higher confidence is needed, **verify with an independent SQL query** or a fixture created directly by the test:

```java
try (Connection c = dataSource.getConnection();
     Statement st = c.createStatement();
     ResultSet rs = st.executeQuery(
             "SELECT credit_limit FROM customers WHERE id = 200")) {

    assertTrue(rs.next());
    assertEquals(0, new BigDecimal("125.50")
            .compareTo(rs.getBigDecimal(1)));
}
```

That is why integration tests should have assertions **relatively independent of production code** rather than only checking that "writing with function A and reading back with function A gives the same object."

## 10. Testing NULL, Money, and Date/Time: Bugs Only Visible with a Driver

### 10.1. `NULL` and Primitives

With `ResultSet.getLong(...)`:

```java
long value = rs.getLong("referrer_id");
Long referrer = rs.wasNull() ? null : value;
```

A test should cover at least three cases:

1. SQL `NULL` → Java `null`.
2. SQL `0` → Java `0L`, **not null**.
3. Positive SQL integer → matching Java value.

If a table has a foreign key that makes `0` invalid, test the zero case on another schema/column that permits it or in a pure unit test; do not modify test data by disabling all production constraints.

The API `rs.getObject("referrer_id", Long.class)` can be convenient if the driver supports the typed getter properly, but that also requires an **integration test with the specific driver**. Do not assume every `getObject(..., Class<T>)` conversion is supported by all drivers.

### 10.2. `BigDecimal` and Precision/Scale

For `NUMERIC(14,2)`, tests should check:

- `0.00`.
- Values with two decimal digits, such as `123.40`.
- Values near the precision limit.
- Values with more decimal digits than the column can store.
- Negative values when a `CHECK` constraint exists.

`BigDecimal.equals(...)` checks scale as well, whereas `compareTo(...)` compares numerical value. For monetary rules, pick the assertion that matches the contract: check scale when the API **promises a scale**, or use `compareTo` when only numerical equality is required.

Never use `double` to check exact binary-represented currency values; representation error can mask mapping bugs.

### 10.3. Date/Time Types and Time Zones

Suppose PostgreSQL has a table:

```sql
CREATE TABLE event_times (
    id BIGINT PRIMARY KEY,
    occurred_at TIMESTAMPTZ NOT NULL
);
```

With JDBC 4.2 and a supporting driver, you can write and read `OffsetDateTime`:

```java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

Instant expected = Instant.parse("2026-11-15T09:30:00Z");
OffsetDateTime toStore =
        OffsetDateTime.ofInstant(expected, ZoneOffset.UTC);

try (Connection c = dataSource.getConnection()) {
    try (PreparedStatement ps = c.prepareStatement(
            "INSERT INTO event_times(id, occurred_at) VALUES (?, ?)")) {
        ps.setLong(1, 1L);
        ps.setObject(2, toStore);
        ps.executeUpdate();
    }

    try (PreparedStatement ps = c.prepareStatement(
            "SELECT occurred_at FROM event_times WHERE id = ?")) {
        ps.setLong(1, 1L);

        try (ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                throw new SQLException("Event not found");
            }

            OffsetDateTime actual =
                    rs.getObject(1, OffsetDateTime.class);

            // With the chosen timestamp at second precision,
            // PostgreSQL does not need to round nanoseconds.
            assertEquals(expected, actual.toInstant());
        }
    }
}
```

This illustration sits inside a test that already has `DataSource dataSource` and JUnit's `assertEquals` imported. The corresponding test must create the `event_times` table in an independent fixture.

**Why compare `Instant` instead of `OffsetDateTime.equals(...)`?** PostgreSQL `TIMESTAMPTZ` stores an instant in time, not the original input time-zone offset. The driver may return an `OffsetDateTime` with a different offset that still represents the same instant. If an input has nanoseconds beyond supported precision (PostgreSQL typically stores microseconds), the test must define the specific rounding/truncation rule instead of asserting all nanoseconds remain intact.

Test under different JVM time zones and different DB session time zones if the product runs across regions; in-memory or mock tests do not verify these DB semantics.

## 11. Testing Transactions: Must Use a Real Connection

A mock can verify:

```java
verify(connection).rollback();
```

Yet this assertion **only proves `rollback()` was called**, not that earlier updates were actually undone by the DBMS. A transaction integration test must observe data state **after the transaction ends** on an independent connection.

### 11.1. Real Rollback Test

After creating the `customers` table as shown earlier:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Types;
import org.junit.jupiter.api.Test;

@Test
void rollbackDiscardsUncommittedInsert() throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            try (PreparedStatement ps = connection.prepareStatement(
                    "INSERT INTO customers "
                    + "(id, full_name, credit_limit, referrer_id) "
                    + "VALUES (?, ?, ?, ?)")) {

                ps.setLong(1, 301L);
                ps.setString(2, "Rollback Demo");
                ps.setBigDecimal(3, BigDecimal.ZERO);
                ps.setNull(4, Types.BIGINT);
                assertEquals(1, ps.executeUpdate());
            }

            connection.rollback();

        } catch (SQLException | RuntimeException failure) {
            try {
                connection.rollback();
            } catch (SQLException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        }
    }

    // Repository opens ANOTHER connection after rollback.
    assertTrue(repository.findById(301L).isEmpty());
}
```

This is a test method inside the `CustomerRepositoryPgIT` class that already declares `dataSource` and `repository`, not a standalone Java program.

Key points:

- `executeUpdate() == 1` only indicates that the SQL affected one row inside the transaction, **not that it was committed**.
- `rollback()` is called on the exact `Connection` that executed the `INSERT`.
- After closing the connection, querying via the repository uses a new connection and **sees no record**.

To test multi-step transactions, update two tables/objects within the same transaction, intentionally trigger a failure midway, and verify that all uncommitted changes are discarded. Each step must run on **the same connection**; if a DAO opens a new connection per SQL statement, the test must catch that transaction-boundary violation.

### 11.2. Testing Data Constraints and `SQLException`

A real driver lets you observe `SQLState`:

```java
SQLException error = assertThrows(
        SQLException.class,
        () -> repository.insert(new Customer(
                101L, "Trung",
                new BigDecimal("20.00"), null)));

// The fixture must ensure ID 101 already exists beforehand.
System.out.println("SQLState: " + error.getSQLState());
System.out.println("Vendor code: " + error.getErrorCode());
```

On PostgreSQL, a unique violation typically has SQLState `23505`, but you should not assert this exact code for MySQL/Oracle or for every kind of error. If a test intentionally targets PostgreSQL behavior, it can assert the code documented by the DBMS; note that error messages may change across versions and locales.

## 12. Testing Parameterized SQL vs. Testing Input Strings

When using `PreparedStatement`:

```java
String sql = "SELECT id FROM customers WHERE full_name = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "' OR 1=1 --");
    try (ResultSet rs = ps.executeQuery()) {
        assertFalse(rs.next());
    }
}
```

This test runs against a real DB that already holds at least one row with a different name than the payload. It proves that this query path does not treat the payload as SQL syntax. However, **a single payload test does not prove every SQL path in the application is free of injection**.

You also need to check:

- Correct parameter binding order and correct data types.
- `NULL` sent properly via `setNull` or an equivalent API.
- No direct concatenation of user input into SQL.
- Dynamic table/column names (**identifiers**) restricted by an allowlist and properly quoted; `?` placeholders **cannot bind table names**.
- Dynamic SQL inside stored procedures must also be safe, because merely calling `CallableStatement` does not eliminate injection inside routines.

A mocked `PreparedStatement` usually only records calls to `setString`; only an integration test proves the driver safely transmits values to the DB over the real protocol.

## 13. Which Driver Differences Must Be Verified?

Several JDBC features are defined generically but vary significantly across drivers and DBMSs:

| Topic | What Unit Tests Can Check | Integration Test Required When Using Feature |
|---|---|---|
| `BigDecimal` | Calculations/validation with given values | Precision/scale from real `NUMERIC/DECIMAL` |
| `NULL` and primitive getters | Calling `wasNull()` in right logic order | What getter returns when real DB column is NULL |
| `OffsetDateTime`/`LocalDateTime` | Time-zone conversion rules in Java | `TIMESTAMPTZ`, `TIMESTAMP`, precision, DB session time zone |
| `PreparedStatement` | Are bind calls using right indexes? | Does SQL compile/execute and use right bind types |
| `executeBatch()` | Chunk-splitting logic and fake count handling | Partial success, `BatchUpdateException`, update counts |
| `getGeneratedKeys()` | Reading valid simulated results | Whether driver returns keys, order, completeness in batch |
| Scrollable/updatable `ResultSet` | Logic selecting type/concurrency | Driver support and whether query is updatable |
| `CallableStatement` + `REF_CURSOR` | Mapping flow from fake cursor | `OUT` types, driver capability, cursor lifecycle |
| Commit/rollback/savepoint | Branch selection and appropriate API calls | Whether DB truly commits/discards and preserves isolation |
| Lock/deadlock/timeout | Retry policy and backoff calculations | SQLState, timeout timing, transaction state |
| Connection pool | How `close()` is called | State reset, physical connection reuse, eviction |
| Metadata | Pattern building and escaping given inputs | `getSearchStringEscape()`, identifier case, real catalog/schema |

This is not a reason to write integration tests for **every small Java branch**. Use unit tests for pure decision branches, and focus integration tests on **contracts with the driver and DBMS** that mocks cannot prove.

### Example: `ResultSet.TYPE_SCROLL_INSENSITIVE`

A unit test can confirm the code requests:

```java
connection.prepareStatement(
        sql,
        ResultSet.TYPE_SCROLL_INSENSITIVE,
        ResultSet.CONCUR_READ_ONLY);
```

But only testing against the real driver reveals what `rs.getType()` returns after `executeQuery()`, whether `rs.previous()` works, or whether the driver rejects or downgrades the request. `DatabaseMetaData.supportsResultSetType(...)` reports general capability; you still need to verify the `ResultSet` of the specific query.

## 14. When Is Mocking `DataSource` Appropriate?

Not every test using JDBC mocks is useless. For instance, a service has branches:

```text
If customer ID is invalid -> do not call repository
If valid -> call repository.findById(...)
If not found -> return NOT_FOUND
If found -> apply business policy
```

In service unit tests, mock the **repository interface** rather than constructing an entire chain of `DataSource → Connection → PreparedStatement → ResultSet`. Mocking too deeply into JDBC makes tests brittle: switching implementation from `getObject(...)` to `getBigDecimal(...)` breaks the test even when business behavior has not changed.

Mocking `DataSource`, `Connection`, or `PreparedStatement` makes sense when checking a **specific interaction branch**:

- Ensuring resources are closed on failure.
- Ensuring transaction logic invokes `rollback()` when a helper throws an exception.
- Ensuring bind parameters use the right indexes for a specific regression bug.
- Simulating rare errors hard to reproduce on a DB, such as `rollback()` also throwing `SQLException`.

Even so, these tests verify **JDBC control logic** and do not replace testing real commit/rollback and real drivers. In particular, `verify(connection).commit()` does not prove that committed data is right or visible from another connection.

## 15. Organizing a Fast, Reliable, and Runnable Test Suite

A balanced strategy:

```text
src/main/java
  Customer.java
  CustomerMapping.java
  CustomerRepository.java

src/test/java
  CustomerMappingUnitTest.java
  CustomerResultSetMapperTest.java

src/integrationTest/java (if the build supports a separate source set)
  CustomerRepositoryPgIT.java
  TransactionPgIT.java

CI pipeline
  1. Compile + fast unit tests
  2. Integration tests with real PostgreSQL / container
  3. Scheduled deep driver/pool/timezone/concurrency tests
```

This directory layout is only an example; projects do not have to use an `integrationTest` source set. You can use Maven Failsafe, Gradle source sets/test tasks, or JUnit tags to separate suites according to your build setup.

When choosing test suites:

| Layer | When to Run | Goal |
|---|---|---|
| Unit tests for mappers and pure logic | Every commit/PR | Fast feedback, pinpoint errors |
| CRUD repository integration tests with real DB | Regularly in CI if infrastructure allows | SQL, driver, type conversion, constraints |
| Transaction/locking/timezone/batching integration tests | Controlled CI configs or scheduled runs | DBMS differences and failure scenarios |
| Load/performance/chaos tests | Dedicated environment, periodic or pre-release | Lock contention, plans, pool, failover, throughput |

You do not need to put every slow test on every small code edit if it destabilizes the pipeline; however, critical data paths must be verified against a real DBMS **before production deployment**.

## 16. Fixtures and Test Isolation: Avoiding False Positives and Flaky Tests

A good integration test needs **clear inputs, DB state, and expected outcomes**.

Principles:

1. **Never use the production database.** Tests that create/drop tables and trigger SQL errors belong in an isolated environment.
2. **Use stable identifying data.** For example, use IDs 101–104 in tests and clean up before each test.
3. **Do not depend on test execution order.** Test B must never silently rely on test A running first.
4. **Avoid `Thread.sleep()` for general synchronization.** For concurrency/deadlock tests, use latches or controlled conditions.
5. **Do not assert only "no exception thrown."** Read back final data, row counts, null columns, and constraints.
6. **Use production-like migrations.** Hand-written test schemas are only a learning step; DDL differences can hide bugs.
7. **Control framework-managed transactions.** A test framework that rolls back after each test does not prove that a real service commits/rolls back properly.
8. **Keep resources properly closed.** Use `try-with-resources` for `ResultSet`, `Statement`, and `Connection`; inspect the pool when tests fail.
9. **Keep DB and driver aligned with production.** Upgrading driver versions requires re-running data type, cursor, batch, and timeout tests.
10. **Do not run parallel tests sharing the same fixture table.** If parallelism is needed, separate schemas/containers/DBs or design safe keys/cleanup.

### Is Wrapping Tests in an Auto-Rollback Transaction Enough?

Some frameworks open a transaction per test and roll it back at the end to clean up fixtures. This is convenient, yet it can defeat the purpose if you want to verify:

- A service that commits on its own.
- Data visibility across **two connections**.
- Locking, isolation, and deadlocks.
- Connection pool behavior once a transaction finishes.
- Post-commit events.

If a test needs to prove a real `commit()`, use the proper transaction scope and an **independent connection to observe**. A test passing because the framework rolled back the fixture does not prove production boundaries.

## 17. When an Integration Test Fails, How Do You Localize the Bug?

Use this diagnostic table:

| Symptom | Most Likely Location | Next Check |
|---|---|---|
| `toDomain(...)` unit test fails | Java rules/validation | No DB needed; fix the mapper |
| Mock `ResultSet` test fails `wasNull()` order | Mapper's JDBC extraction part | Check getter order and NULL check |
| Unit tests pass, integration cannot find column | SQL alias/schema mismatch with mapper | Inspect SELECT and `ResultSetMetaData` |
| PostgreSQL reports syntax error | SQL dialect or identifier name | Run real SQL, check SQLState |
| Java receives shifted date/time | Java/SQL types, JVM/session/server time zone | Test instant, offset, session time zone |
| Monetary value has different scale | Driver/DB precision and mapping | Check DDL, `BigDecimal`, assertions |
| INSERT does not roll back | Wrong connection/transaction scope | Query via new connection after rollback |
| Mock bind passes, query runs wrong | Bind order, bind type, or SQL | Use parameterized integration test |
| Test passes on H2, fails in production | DBMS/driver/dialect differences | Run on same DBMS family and real driver |
| Test passes sometimes, fails sometimes | Shared fixture, concurrency, cache, uncleaned transaction | Isolate DB and manage cleanup |
| CI does not run integration tests | Split task/tag skipped by pipeline | Check suite execution configuration |
| Query is correct but slow | DB plan, indexes, pool, fetch | Measure JDBC and inspect real EXPLAIN |

### Capturing SQLState and Driver Metadata

When errors happen, preserve full technical details, not just the message:

```java
import java.sql.SQLException;
import java.sql.DatabaseMetaData;
import java.sql.Connection;

public static void logJdbcContext(
        Connection connection, SQLException error)
        throws SQLException {

    DatabaseMetaData meta = connection.getMetaData();

    System.out.println("DB: "
            + meta.getDatabaseProductName()
            + " " + meta.getDatabaseProductVersion());

    System.out.println("Driver: "
            + meta.getDriverName()
            + " " + meta.getDriverVersion());

    for (SQLException current = error;
         current != null;
         current = current.getNextException()) {

        System.out.println("SQLState=" + current.getSQLState()
                + ", vendorCode=" + current.getErrorCode()
                + ", message=" + current.getMessage());
    }
}
```

This pattern assumes the connection is still usable; if a network error broke the connection, **do not force metadata calls on a broken connection just to log**. DB/driver details should usually be recorded during test setup and attached to failure reports. Never put usernames/passwords, URLs containing credentials, or personal data into logs.

## 18. Recommended Test Matrix for a JDBC Repository

When a repository handles multiple tables and data types, every row does not need its own test, but all critical requirements should be covered.

| Scenario | Unit Mapping | Driver Integration | Expectation |
|---|---|---|---|
| Name with whitespace | Yes | Yes if DB normalizes differently | Trimming rule works as designed |
| Vietnamese Unicode name | Yes | Yes | No character loss on write/read |
| SQL NULL in nullable column | Yes, mock/pure | **Required** | Java `null`, not turned into 0 |
| Value 0 distinct from NULL | Yes | Yes on schema that allows it | Both states distinguished |
| `NUMERIC(14,2)` | Yes | **Required** | Exact value and scale/precision |
| `TIMESTAMPTZ` | Java logic part | **Required** | Same instant, respecting DB precision |
| No row found | Business logic part | Yes | `Optional.empty()` or matching contract |
| Multiple rows when one expected | Decision logic part | Yes | Meaningful error or clear choice |
| Parameterized SQL with special input | Can mock bind | **Required** | Input not interpreted as syntax |
| Duplicate PK / FK / `CHECK` | Do not substitute DB | **Required** | DB rejects with appropriate SQLState |
| Commit/rollback | Can test control flow | **Required** | Final state verified on another connection |
| Batch partial failure | Test simulated counts handling | **Required** | Clear all-or-nothing / partial policy |
| Unsupported driver type/API | Cannot conclude with mock | **Required** | Transparent fallback or failure |
| Pool reset / tenant state | Test helper branches | **Required with real pool** | No state leakage across borrowers |
| Timeout / lock contention | Test pure retry policy | Specialized test | Clean up, accurate transaction state |

## 19. Self-Check Practice Exercises

### Exercise 1: Find the Limits of Unit Tests

Write unit tests for `CustomerMapping.toDomain(...)` with name `"  An  "`, amount `0.00`, negative limit, and `referrerId=null`. Name **at least three bugs** those tests cannot detect: for example, wrong SQL, wrong column name, and driver `NUMERIC` mapping differences.

### Exercise 2: Catch a `wasNull()` Bug

Intentionally move `rs.wasNull()` after another getter and run the mock test verifying call order. Why might the result be misinterpreted? Then fix the mapper to call `wasNull()` immediately after `getLong("referrer_id")`.

### Exercise 3: Run Tests Against Real PostgreSQL

Using Testcontainers or an isolated test DB, create the `customers` table and test the `referrer_id` NULL case. Confirm you used **real pgJDBC**, not H2 emulation.

### Exercise 4: Database-Enforced Constraints

Try inserting a customer with a negative credit limit using direct SQL in a test to verify `CHECK`, rather than relying only on the `Customer` constructor. Observe the real SQLState and verify no invalid data is stored.

### Exercise 5: Transaction Boundary

On a single connection with auto-commit disabled, INSERT a row and then roll back. Read from another connection and confirm no row exists. Intentionally break it by opening a new connection inside the DAO and explain why the outer rollback does not undo the other connection's changes.

### Exercise 6: Temporal Types

Add the `event_times` table, write `OffsetDateTime` via JDBC 4.2, and read it back. Compare `Instant` rather than only offset. Test a value with microsecond precision and confirm expectations match the DBMS.

### Exercise 7: Two Different Drivers/DBMSs

If the project must support PostgreSQL and MySQL, run the same **business contract** tests on each real driver while adjusting DDL and vendor-specific expectations. Record differences in SQLState, generated keys, temporal types, and isolation.

### Exercise 8: Verify the Pipeline

Mark unit and integration tests using clear naming/tagging conventions. Run the suites regularly in CI and ensure integration test failures fail the job rather than merely printing warnings.

## 20. Checklist Before Concluding a Repository Is Tested

1. **Java logic:** have mapping, validation, nulls, and error branches been tested with DB-free unit tests?
2. **JDBC boundary:** has at least one real read/write path run through a driver and DBMS equivalent to production?
3. **SQL schema:** do test DDL/migrations reflect the production schema?
4. **Data types:** have `BigDecimal`, `NULL`, typed `getObject`, dates/times, and time zones (if used) been verified?
5. **Parameterized SQL:** have special inputs been checked so they are not treated as SQL syntax?
6. **Transactions:** have commit and rollback been verified via final data on an independent connection?
7. **Resources:** are `ResultSet`, `PreparedStatement`, and `Connection` closed on both success and failure paths?
8. **Test isolation:** are fixtures independent, free from overwriting each other, and unaffected by test execution order?
9. **Driver differences:** have DBMS/driver versions been recorded and non-portable APIs used by the project been tested?
10. **CI:** are fast unit tests and integration tests run under a clear strategy without being skipped before release?

## Key Takeaways

- **Mapping logic unit tests** verify data transformations and Java branches with controlled inputs; they run fast without a DBMS.
- **A mocked `ResultSet` is not a JDBC driver.** It only returns test-configured values and does not prove SQL/schema/DB types actually work.
- **Driver integration tests** must use real `DataSource`/`Connection`/`PreparedStatement`/`ResultSet` against a suitable DBMS to verify protocol, data types, constraints, and transactions.
- **Separating mapping from the repository** keeps unit tests clear, yet integration tests are still needed to verify the contract between both parts.
- **H2 or fake drivers do not replace real PostgreSQL/MySQL/Oracle/SQL Server** when testing product-dependent behavior.
- **Do not test round-trips solely through the same two production methods**; add independent fixtures/assertions to catch symmetric bugs.
- **Check data after commit/rollback from another connection**, not just `verify(connection).rollback()` on a mock.
- **A good strategy combines both layers:** broad, fast unit tests, integration tests targeting key JDBC boundaries, plus specialized tests for concurrency, pooling, and driver errors.

Knowing how to distinguish these two test types helps Java teams avoid two opposite illusions: **"mocks pass means JDBC works"** and **"having DB tests means mapping logic doesn't need testing."** When unit tests guard Java rules and integration tests verify truth from the driver and database, JDBC repositories become easier to change, diagnose, and trust in production.
