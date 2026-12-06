# Core Terminology and Learning Sequence for JDBC

**JDBC (Java Database Connectivity)** is Java's standard API for working with relational databases: opening connections, sending SQL statements, receiving data, controlling transactions, and handling errors. When starting out, learners often encounter similar-sounding terms like *driver*, *connection*, *statement*, *result set*, *transaction*, and *data source*. Without distinguishing their roles, it is easy to memorize individual API calls without understanding how a query travels from a Java program to the database.

This lesson in the **Foundation** chapter builds a terminology map and an ordered learning path. The goal is to help you read JDBC code, write a small data operation yourself, and know what to learn next when a program faces correctness, security, or performance issues.

## 1. Grasp the Big Picture Before Memorizing Class Names

A Java application may need to look up customers, insert orders, or transfer money between two accounts. Data is managed by a **DBMS (Database Management System)** such as PostgreSQL, MySQL, or another relational system. Java does not directly edit the DBMS's data files; the application sends requests over a protocol supported by the DBMS.

JDBC provides a **common programming interface** so the application does not have to implement each DBMS's wire protocol itself. Driver vendors write concrete libraries to connect JDBC to their respective DBMSs.

~~~mermaid
flowchart TD
    A["Java code: service / repository"] --> B["JDBC API: java.sql / javax.sql"]
    B --> C["DBMS-specific JDBC driver"]
    C --> D["Connection and DBMS protocol"]
    D --> E[("Relational database")]
    E --> D
    D --> C
    C --> B
    B --> A
~~~

In a data-reading operation, the typical flow is:

1. The application acquires a connection to the DBMS, usually via `DataSource` or `DriverManager`.
2. The application creates a `PreparedStatement` for the SQL and binds query values.
3. The driver forwards the request using the DBMS protocol.
4. The DBMS checks permissions, parses and executes the SQL, and returns results.
5. The application reads each row through `ResultSet` and maps data into Java objects.
6. JDBC resources are closed or the connection is returned to the pool for reuse.

Key point: **JDBC is the communication layer; SQL specifies what data to read/modify; the DBMS handles storage and enforces data rules**.

## 2. Relational Data Terminology

Before calling JDBC, you need to know what objects you are accessing inside the DBMS.

| Term | Meaning | Example in a Sales App |
| --- | --- | --- |
| **Database** | Collection of data managed by a DBMS | Data for the ordering system |
| **Schema** | Namespace/structural definition of objects inside a DB; organization varies by DBMS | Schema `sales` containing order tables |
| **Table** | Collection of rows sharing defined columns | `customer`, `orders` |
| **Row / Record** | A single data entry in a table | A customer with `id = 42` |
| **Column** | Attribute with a data type | `customer_id`, `email`, `created_at` |
| **SQL data type** | Column data type understood by the DBMS | `BIGINT`, `VARCHAR`, `DECIMAL`, `DATE` |
| **Primary key (PK)** | Key uniquely identifying one row | `customer.id` |
| **Foreign key (FK)** | Constraint referencing a key in another table | `orders.customer_id` referencing `customer.id` |
| **Constraint** | Rule the DB requires data to satisfy | `NOT NULL`, `UNIQUE`, `CHECK`, FK |
| **Index** | Structure supporting faster search/sorting in certain cases | Index on `customer.email` |

An illustrative schema:

~~~sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE
);

CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    total_amount DECIMAL(14, 2) NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customer(id)
);
~~~

This is illustrative SQL: key generation syntax, type names, index statements, and some constraints can vary across DBMSs. Always check syntax for the DBMS you use.

### SQL and CRUD

**SQL (Structured Query Language)** is the language for querying and manipulating relational databases. At the introductory stage, distinguish these common operations:

| CRUD Action | Typical SQL | What to Understand |
| --- | --- | --- |
| **Create** (insert rows) | `INSERT INTO ... VALUES ...` | Insert rows, validate keys/constraints |
| **Read** | `SELECT ... FROM ... WHERE ...` | Filter and select needed columns |
| **Update** | `UPDATE ... SET ... WHERE ...` | Modify rows matching the predicate |
| **Delete** | `DELETE FROM ... WHERE ...` | Remove rows matching the predicate |

CRUD is a way to describe data operations, **not** the names of four JDBC classes. Beyond data manipulation SQL, you will also encounter **DDL** (*Data Definition Language* such as `CREATE TABLE`, `ALTER TABLE`) for altering structure. Category names are for learning; DBMSs can differ in how DDL participates in transactions.

## 3. JDBC Terminology and Each Object's Responsibility

Core classes and interfaces reside mostly in `java.sql`; `DataSource` resides in `javax.sql`.

| Component | Primary Role | When Encountered? |
| --- | --- | --- |
| **JDBC API** | Java contract for interacting with relational data | Every program using JDBC |
| **JDBC driver** | Library implementing JDBC communication for a specific DBMS | Configuring dependencies when setting up a project |
| **JDBC URL** | String identifying driver type and database location | `jdbc:postgresql://localhost:5432/shop` |
| **`DriverManager`** | Finds matching driver and creates a connection | Introductory examples, small tools |
| **`DataSource`** | Abstraction supplying connections; commonly paired with a pool | Service applications, web apps |
| **`Connection`** | A logical session/connection to the DBMS, tied to transactions | Before running SQL |
| **`Statement`** | Executes a provided SQL string | Fixed SQL; be cautious with string concatenation |
| **`PreparedStatement`** | Executes SQL containing `?` parameter markers | Almost all queries with inputs |
| **`CallableStatement`** | Calls stored procedures per driver/DBMS-supported syntax | Apps using stored procedures |
| **`ResultSet`** | Cursor-based result set from a `SELECT` | Iterating result rows |
| **`SQLException`** | Exception for JDBC/SQL failures | Connection or query issues |
| **`DatabaseMetaData`** | Info on DBMS/driver, tables, supported features | Inspection tools or dynamic programming |
| **`ResultSetMetaData`** | Info on query result columns | Reading column lists/names/types |

In this table, the **driver** is a library added to the application runtime; **Connection**, **PreparedStatement**, and **ResultSet** are objects your Java code interacts with at runtime.

### Distinguishing `DriverManager`, `DataSource`, and a Connection Pool

- `DriverManager.getConnection(...)` creates a connection from a URL and credentials. Good for learning JDBC mechanics on a small scale.
- `DataSource.getConnection()` acquires a connection via a preconfigured object. Application code depends on the `DataSource` interface instead of scattering URLs and credentials everywhere.
- **Connection pool** is a mechanism that holds and reuses connections to reduce the cost of opening new connections. Many `DataSource` implementations provide pooling, yet **not every `DataSource` automatically has a pool**.

A `Connection` borrowed from a pool is normally **returned to the pool when `close()` is called**, rather than closing the physical connection right away. Application code must still close it per contract so the pool does not run dry.

## 4. Commonly Confused SQL Execution Methods

`PreparedStatement` inherits capabilities from `Statement`, but the execution methods have distinct meanings.

| Method | Primary Purpose | Result |
| --- | --- | --- |
| `executeQuery()` | Query returning one `ResultSet`, usually `SELECT` | `ResultSet` |
| `executeUpdate()` | `INSERT`, `UPDATE`, `DELETE`, and some DDL commands | Affected row count or value per JDBC contract |
| `execute()` | SQL that may return a result set, update count, or multiple results | `boolean` indicating whether the first result is a `ResultSet` |
| `addBatch()` / `executeBatch()` | Groups repeated operations for batch execution | Array of results for the commands |

Never assume `executeUpdate()` always returns 1, or that `execute() == false` means the query failed. For `execute()`, `false` can mean the first result is an update count or there is no result; you must inspect `getUpdateCount()`/`getResultSet()` when using this API.

When starting out, use `executeQuery()` for read queries and `executeUpdate()` for updates; learn `execute()` only when you encounter statements with multiple result shapes.

## 5. Minimal Lifecycle of a JDBC Operation

Imagine an application needs to find a customer's name by ID. Input comes from the application, gets bound to SQL, and results come back from the DBMS.

~~~mermaid
sequenceDiagram
    participant App as Java application
    participant JDBC as JDBC driver
    participant DB as Database server
    App->>JDBC: getConnection(...)
    JDBC->>DB: Open connection and authenticate
    DB-->>JDBC: Connection ready
    JDBC-->>App: Connection
    App->>JDBC: prepareStatement(SQL with ?)
    App->>JDBC: setLong(1, customerId)
    App->>JDBC: executeQuery()
    JDBC->>DB: Execute query with parameter
    DB-->>JDBC: Result rows
    JDBC-->>App: ResultSet
    App->>App: while (rs.next()) / rs.getString(...)
    App->>JDBC: close() resources
~~~

### Complete Java Example

The example below assumes a `customer(id, full_name, email)` table already exists, the DBMS driver is on the classpath/runtime, and environment variables `JDBC_URL`, `DB_USER`, and `DB_PASSWORD` are configured.

~~~java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public class CustomerLookup {
    public static void main(String[] args) throws SQLException {
        String url = System.getenv("JDBC_URL");
        String user = System.getenv("DB_USER");
        String password = System.getenv("DB_PASSWORD");

        String sql = """
                SELECT id, full_name, email
                FROM customer
                WHERE id = ?
                """;

        try (Connection connection =
                     DriverManager.getConnection(url, user, password);
             PreparedStatement ps = connection.prepareStatement(sql)) {

            ps.setLong(1, 42L);

            try (ResultSet rs = ps.executeQuery()) {
                if (rs.next()) {
                    long id = rs.getLong("id");
                    String name = rs.getString("full_name");
                    String email = rs.getString("email");
                    System.out.println(id + " - " + name + " - " + email);
                } else {
                    System.out.println("Customer not found");
                }
            }
        }
    }
}
~~~

This example uses Java 15+ **text blocks** (`"""`); replace them with ordinary strings on older Java versions. In real applications, validate input configuration before opening connections and handle `SQLException` at an appropriate boundary. Never embed real passwords in source code.

From this snippet, pay attention to small yet frequent details:

1. `Connection` represents a DB session and must be closed promptly.
2. `?` is a parameter slot; `ps.setLong(1, 42L)` sets the **first** value. JDBC parameter indices start at **1**.
3. `ResultSet` starts **before the first row**. Call `rs.next()` to advance to a row; it returns `false` when no rows remain.
4. `getLong("id")` and `getString("full_name")` read columns of the current row; column names must match the SQL result.
5. `try-with-resources` closes `ResultSet`, `PreparedStatement`, and `Connection` in reverse order of declaration/acquisition.
6. Modern JDBC drivers are normally discovered via the service provider mechanism when the dependency is present. Calling `Class.forName("...Driver")` manually is useful knowledge for older apps/drivers, not a mandatory step for modern applications.

### Why Should You Use `PreparedStatement`?

When SQL accepts external data, pass that data using `setString`, `setLong`, `setObject`, etc. This keeps a boundary between **query syntax** and **input values**, preventing string-concatenation SQL injection.

~~~java
// Unsafe: input becomes part of the SQL statement.
String unsafe = "SELECT id FROM customer WHERE email = '" + email + "'";

// Safe for email values: SQL structure stays fixed.
String safe = "SELECT id FROM customer WHERE email = ?";
try (PreparedStatement ps = connection.prepareStatement(safe)) {
    ps.setString(1, email);
    try (ResultSet rs = ps.executeQuery()) {
        // Process data...
    }
}
~~~

A `?` parameter represents only a **value**, not a table name, column name, `ASC`/`DESC` keyword, or full SQL clause. When structural parts must vary, map user choices against a **predefined allowlist of names/syntax**, and still bind all remaining values.

## 6. Distinguishing Java and SQL Data Types

The DBMS has its own type system; Java code has its own type system. JDBC transmits values between the two sides, while the application must pick types with matching semantics.

| Data Meaning | Common SQL Type | Common Java Type | Notes |
| --- | --- | --- | --- |
| Large integer identifier | `BIGINT` | `long` / `Long` | Check range and NULL |
| Name, email | `VARCHAR` | `String` | Check length and encoding |
| Exact price/decimal value | `DECIMAL(p,s)` | `BigDecimal` | Avoid `double` when exact decimals are required |
| Boolean flag | `BOOLEAN` if supported by DB | `boolean` / `Boolean` | Boolean storage differs across DBs |
| Calendar date | `DATE` | `LocalDate` | Carries no time zone |
| Wall-clock time | `TIME` | `LocalTime` | Does not identify an instant |
| Date-time without time zone | `TIMESTAMP` | `LocalDateTime` | Requires convention if interpreted as UTC |
| Offset timestamp in SQL | `TIMESTAMP WITH TIME ZONE` if supported by DB | `OffsetDateTime` | Convert to `Instant` per business rules |

Standard `java.time` types are supported by JDBC 4.2 for specific mappings, though exact support should be verified against your driver and DBMS versions. Example:

~~~java
import java.math.BigDecimal;
import java.time.LocalDate;

String sql = """
        INSERT INTO product (id, product_name, price, available_from)
        VALUES (?, ?, ?, ?)
        """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, 101L);
    ps.setString(2, "Notebook");
    ps.setBigDecimal(3, new BigDecimal("25.50"));
    ps.setObject(4, LocalDate.of(2026, 11, 16));
    ps.executeUpdate();
}
~~~

What matters is not just `setXxx` method names: you must also distinguish `NULL` from default values, numeric/temporal precision, and how the driver converts data. In particular, calling `rs.getInt(...)`/`rs.getLong(...)` on a SQL `NULL` column returns primitive `0`; use `rs.wasNull()` to distinguish null, or use appropriate object mapping.

## 7. Transactions, Auto-commit, and Consistency

A **transaction** is a unit comprising one or more operations governed by commit/rollback boundaries. In JDBC, a `Connection` usually defaults to **auto-commit** mode: each completed SQL statement is committed according to driver/DBMS rules.

When business logic requires multiple statements to **all succeed or all fail together**, disable auto-commit for the transaction scope:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public static void transfer(
        Connection connection,
        long fromAccount,
        long toAccount,
        java.math.BigDecimal amount
) throws SQLException {
    if (amount.signum() <= 0 || fromAccount == toAccount) {
        throw new IllegalArgumentException("Invalid transaction");
    }

    boolean originalAutoCommit = connection.getAutoCommit();
    connection.setAutoCommit(false);

    try {
        String debitSql = """
                UPDATE account
                SET balance = balance - ?
                WHERE id = ? AND balance >= ?
                """;
        try (PreparedStatement debit = connection.prepareStatement(debitSql)) {
            debit.setBigDecimal(1, amount);
            debit.setLong(2, fromAccount);
            debit.setBigDecimal(3, amount);
            if (debit.executeUpdate() != 1) {
                throw new SQLException("Source account has insufficient funds or does not exist");
            }
        }

        String creditSql = """
                UPDATE account
                SET balance = balance + ?
                WHERE id = ?
                """;
        try (PreparedStatement credit = connection.prepareStatement(creditSql)) {
            credit.setBigDecimal(1, amount);
            credit.setLong(2, toAccount);
            if (credit.executeUpdate() != 1) {
                throw new SQLException("Destination account does not exist");
            }
        }

        connection.commit();
    } catch (SQLException | RuntimeException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    } finally {
        connection.setAutoCommit(originalAutoCommit);
    }
}
~~~

This example demonstrates organizing two modifications inside one transaction; real-world use also requires determining DBMS traits, isolation, locking, deadlocks, operation ordering, constraints, and retry strategies. Specifically, if restoring `autoCommit` throws an error, that exception must also be monitored appropriately.

Transaction terms to learn in order:

- **Commit:** confirm the transaction's changes.
- **Rollback:** undo uncommitted changes in the current transaction.
- **ACID:** the four properties *Atomicity, Consistency, Isolation, Durability* commonly used to describe relational DBMS transactions.
- **Isolation level:** isolation setting affecting what a transaction can observe from other transactions; for example, `READ_COMMITTED` or `SERIALIZABLE`.
- **Lock / Deadlock:** concurrency synchronization mechanism and situations where transactions wait on each other.
- **Savepoint:** a recovery point within a transaction if supported by the DB/driver.

You do not need to memorize every isolation phenomenon upfront. First, learn **when to disable auto-commit, when to commit, and how to roll back on failure**.

## 8. Error Handling, Resources, and Performance Boundaries

### What Does `SQLException` Contain?

Errors can arise when connecting, preparing statements, binding wrong types, executing SQL, or reading `ResultSet`. `SQLException` provides a message, **SQLState** (a standard/conventional error classification code), a vendor-specific error code, and sometimes chained exceptions.

~~~java
try (Connection connection =
             DriverManager.getConnection(url, user, password)) {
    // Perform JDBC operations.
} catch (SQLException ex) {
    System.err.println("SQLState: " + ex.getSQLState());
    System.err.println("Vendor code: " + ex.getErrorCode());
    // At the right layer: log safely and translate error to business context.
    throw ex;
}
~~~

Never assume every `SQLState` is populated by the driver or means the same thing across every DBMS; consult documentation when implementing retry policies. Never expose raw SQL, schema details, or credentials in API responses to end users.

### `try-with-resources` and Connection Leaks

`Connection`, `Statement`/`PreparedStatement`, and `ResultSet` are lifecycle-bound resources. Forgetting to close them can exhaust connections, hold server cursors/resources, or steadily degrade the system. Make `try-with-resources` your default and keep resource scopes as short as practical.

Never share a single `Connection` across all requests or threads without a clear thread-safety contract; applications normally borrow a connection from `DataSource` for one unit of work and return it to the pool.

### Performance: Terms to Recognize

| Term | Early-Stage Meaning to Remember |
| --- | --- |
| **Connection pool** | Reuses connections, cutting setup overhead |
| **Batch processing** | Groups repeated operations, potentially cutting DB round-trips |
| **Fetch size** | Hints how many rows to fetch per trip; behavior depends on driver/DB |
| **Query timeout** | Bounds execution duration via JDBC/driver mechanism; verify actual behavior |
| **Index / execution plan** | How the DBMS locates data; `EXPLAIN` is a diagnostic tool depending on DBMS |
| **N+1 query problem** | Many small repeated queries when iterating a list; requires better query design |

Avoid premature optimization by crafting giant SQL queries or holding connections indefinitely. First make results **correct, safe, and resource-clean**; then measure queries and evaluate batching, pooling, indexes, and fetch size.

## 9. Step-by-Step JDBC Learning Sequence

Learning JDBC works best when every stage yields a **runnable, verifiable result**. The stages below progress from relational foundations to multi-step operations and production readiness.

| Stage | Topics to Learn | Mini Exercise | Completion Criteria |
| --- | --- | --- | --- |
| **1. SQL and data modeling** | Tables/columns, PK/FK, `SELECT`/`INSERT`/`UPDATE`/`DELETE` | Create `customer` and `orders` tables, write filter queries | Understand affected rows and constraints |
| **2. Driver and connection** | JDBC URL, driver dependency, `DriverManager`, `DataSource` | Connect to DB and run `SELECT 1` if supported | Connects reliably; can distinguish URL/credential/driver errors |
| **3. Safe querying** | `PreparedStatement`, `?` markers, `ResultSet` | Find customer by ID/email and insert customer | Never concatenates request data into SQL; closes resources |
| **4. Data mapping** | `setXxx`/`getXxx`, SQL `NULL`, `BigDecimal`, `java.time` | Map a row to a Java object | Preserves data type semantics |
| **5. Complete CRUD** | DAO/repository, generated keys, affected count, basic batch | Insert/update/delete an order and verify result | Clear inputs, outputs, and not-found handling |
| **6. Transactions** | Auto-commit, commit/rollback, ACID, isolation | Update two tables inside one transaction | Failure on second step rolls back first step |
| **7. Reliability and performance** | `SQLException`, SQLState, timeout, pool, index, fetch size | Run multiple operations and measure query count/duration | No connection leaks, proper logging, error control |
| **8. Security and hardening** | DB privileges, SQL injection, data limits, secrets | Audit all dynamic SQL and DB permissions | Values bound safely, dynamic syntax allowlisted |

Stages can overlap during practice, yet **connecting successfully does not mean you know JDBC**. You must be able to write parameterized queries, understand `ResultSet`, close resources cleanly, and manage transactions before moving on to optimization.

### Stage 1: Be Solid on Simple SQL

Aim to explain:

~~~sql
SELECT c.id, c.full_name, o.total_amount
FROM customer AS c
JOIN orders AS o ON o.customer_id = c.id
WHERE c.id = ?
ORDER BY o.id DESC
~~~

You should understand that `JOIN` combines tables, `WHERE` filters rows, `ORDER BY` sorts, and `?` will be bound with a parameter by JDBC. Without distinguishing those parts, it is easy to mistake a SQL bug for a driver error.

### Stages 2–3: Read JDBC Code in Execution Order

When reading a DB access method, ask:

1. Where does the connection come from? `DriverManager` or `DataSource`?
2. Is the SQL a fixed string or dynamically concatenated?
3. How many `?` markers does `PreparedStatement` have? Are all values bound in the right order?
4. Is `executeQuery`, `executeUpdate`, or `execute` called?
5. Is `ResultSet` traversed via `next()` and read with matching types?
6. Are all resources closed even when errors occur?

A good habit is writing methods that return `Optional<Customer>` or an equivalent type to represent missing records, instead of returning placeholder objects with dummy fields.

### Stages 4–5: Connect DB Data to Java Models

Example of a simple domain object:

~~~java
public record Customer(long id, String fullName, String email) {}
~~~

Java `record` requires Java 16 or newer. After reading a row from `ResultSet`, construct:

~~~java
Customer customer = new Customer(
        rs.getLong("id"),
        rs.getString("full_name"),
        rs.getString("email")
);
~~~

Choose meaningful business return types and clear `NULL` rules. Never let `ResultSet` escape the block where `Connection`/`Statement` were closed, because reading results after closing resources can fail.

### Stages 6–8: Raise Code to Production Quality

Once CRUD works, test a failure between two `UPDATE` statements to observe rollback. Next, test input containing a single quote like `O'Connor`, run repeated concurrent requests to detect pool exhaustion, inspect affected row counts, and identify slow SQL queries.

For larger applications, organize layers as:

~~~text
HTTP/API layer
    |
Service (business rules, transaction boundaries)
    |
Repository / DAO (SQL, parameters, result mapping)
    |
DataSource / JDBC driver
    |
DBMS
~~~

**DAO (Data Access Object)** and **Repository** are ways to organize data access code; they are not mandatory JDBC classes. Frameworks can manage connections, transactions, or mappers, yet you still need the underlying JDBC concepts to diagnose failures.

## 10. Table Distinguishing Commonly Confused Terms

| Easily Confused | Accurate Distinction |
| --- | --- |
| **JDBC API vs. JDBC driver** | The API is the Java contract; the driver is the DBMS-specific implementation library |
| **DBMS vs. database** | The DBMS is the management system; the database is the managed data and structure |
| **`Connection` vs. connection pool** | `Connection` is a session object; the pool manages and reuses multiple connections |
| **`Statement` vs. `PreparedStatement`** | `PreparedStatement` supports parameter markers and value binding; `Statement` runs raw SQL text |
| **`PreparedStatement` vs. `ResultSet`** | Statement sends commands; ResultSet reads returned rows |
| **SQL `NULL` vs. Java `null`** | SQL `NULL` uses three-valued logic; Java `null` is an absent object reference |
| **`executeQuery()` vs. `executeUpdate()`** | One returns a `ResultSet`; the other returns an update count |
| **`commit()` vs. `close()`** | Commit confirms a transaction; close releases/returns a connection and does not replace commit rules |
| **`LocalDateTime` vs. `Instant`** | One is a zone-less local date-time; the other is an absolute point on the timeline |
| **JDBC vs. ORM (e.g., JPA)** | JDBC coordinates SQL/connections directly; ORM manages object–relational mapping at a higher abstraction level |

JDBC is normally a **synchronous, thread-blocking** API during DB access. Do not equate it with non-blocking or reactive access mechanisms; those have separate APIs and execution contracts.

## 11. Beginner Mistakes and How to Find Root Causes

| Symptom | First Diagnostic Question |
| --- | --- |
| Cannot connect to DB | Are URL, host/port, DB server status, network permissions, and credentials correct? |
| "No suitable driver" | Is the right JDBC driver on the runtime/classpath? Does the JDBC URL prefix match? |
| Wrong parameter count | Are there enough `setXxx` calls starting at index 1? |
| SQL syntax error | Is the SQL syntax valid for this DBMS? Was string concatenation used? |
| Query returns 0 rows | Are the `WHERE` filter, existing data, and current transaction state right? |
| Cannot read `ResultSet` | Was `rs.next()` called before `getXxx`? Was the statement/connection closed? |
| `NULL` turns into `0` | Did you check `rs.wasNull()` or use a nullable type? |
| `UPDATE` succeeds yet data unchanged | What was the actual update count, did it commit, and are you connected to the right DB/schema? |
| Errors when sharing a connection | Is a connection improperly shared across threads/requests? Is a transaction still open? |
| Connection pool exhausted | Are connections leaking, transactions running too long, or is the pool too small for load? |

Some bugs do not lie in JDBC: wrong SQL logic, missing indexes, empty tables, or DB constraints blocking modifications. Use controlled logs, SQLState, driver/DBMS diagnostics, and small test datasets to isolate causes instead of randomly tweaking Java code.

## 12. Capstone Practice Exercise: "Customer Directory"

After reading this lesson, build a console application or DAO class for the `customer` table defined at the beginning.

**Minimum requirements:**

1. Connect to the DB using the appropriate JDBC driver; load URL/user/password from environment configuration.
2. Write a method to insert a customer with `PreparedStatement`, parameterizing `id`, `full_name`, and `email`.
3. Write a method to find a customer by `id`, returning a clear result when not found.
4. Write a method to update email by `id`; inspect the update count to detect whether the record exists.
5. Write a method to delete a customer by `id`; test a case blocked by a foreign key constraint.
6. Ensure every `Connection`, `PreparedStatement`, and `ResultSet` is closed properly.
7. Test with input name `O'Connor` and an email with special characters to verify safe binding.
8. Run two modifying statements in one transaction; intentionally trigger an error on the second statement and verify rollback.

**Self-assessment with five questions:**

1. How does the role of the JDBC API differ from that of the JDBC driver?
2. Why does `PreparedStatement` help prevent SQL injection, yet not allow `?` to replace a column name?
3. Where is `ResultSet` positioned before the first `next()` call?
4. When must you disable `autoCommit` and call `rollback()`?
5. Why must a program close `Connection` even when it came from a pool?

If you can answer these questions and run the practice exercise, you have the foundation to dive deeper into upcoming JDBC topics: **drivers and connections, CRUD and advanced querying, data type mapping, transactions/isolation, batching, error handling, performance tuning, and security**. Every advanced topic returns to the core building blocks you just learned: SQL, `Connection`, `PreparedStatement`, `ResultSet`, and transaction boundaries.
