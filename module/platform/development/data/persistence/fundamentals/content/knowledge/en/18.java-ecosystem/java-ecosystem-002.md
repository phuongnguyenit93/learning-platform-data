# The Role of JDBC in Communicating with Relational Databases

When a Java application needs to read customers, save orders, or transfer money, it must communicate with a relational database management system (RDBMS). Java does not directly modify PostgreSQL or MySQL data pages. Instead, the application uses **JDBC (Java Database Connectivity)** to **open connections, send SQL and parameters, read results, manage transactions, and receive errors**. A specific JDBC driver implements the wire communication with the server.

This lesson belongs to the **Java Ecosystem** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The goal is to understand the persistence boundary between a Java application and the DBMS, and how to handle connections, queries, transactions, resources, and errors. Illustrative examples use Java with PostgreSQL; SQL syntax and driver capabilities may differ on MySQL, SQL Server, or other DBMSs.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the roles of the JDBC API, JDBC driver, SQL, and DBMS.
2. Distinguish **DriverManager**, **DataSource**, and a connection pool.
3. Use **Connection**, **PreparedStatement**, and **ResultSet**.
4. Manage resources with **try-with-resources**.
5. Control **auto-commit**, **commit**, and **rollback** within a JDBC transaction.
6. Classify **SQLException/SQLSTATE**, and recognize connection errors and ambiguous COMMIT outcomes.
7. Understand where JDBC sits beneath **Spring JDBC**, **JPA**, and **Hibernate**.

## 2. Architecture: JDBC Is a Communication Layer, Not a DBMS

~~~text
HTTP API / Message Consumer / Batch Job
                    |
                    v
              Java Service
                    |
                    v
          Repository / Data Gateway
                    |
           +--------+---------+
           |                  |
       Direct JDBC     Spring JDBC / ORM
           |                  |
           +--------+---------+
                    |
           JDBC API (java.sql,
                    javax.sql)
                    |
               JDBC Driver
                    |
            Network + DB Protocol
                    |
                  RDBMS
              SQL/Transaction
                    |
           Tables, Indexes, WAL
~~~

The **JDBC API** consists of standard classes and interfaces such as Connection, Statement, PreparedStatement, ResultSet, and SQLException. The **JDBC driver** knows how to translate API calls into protocol messages for a specific DBMS. The **DBMS** is the component that authenticates sessions, plans and executes SQL, acquires locks, enforces concurrency control, writes WAL, and confirms commits.

When Java calls **statement.executeQuery()**, JDBC does not run the SQL inside the JVM. The driver sends the request to the DB, receives the results, and presents the data as a ResultSet.

| Component | Responsibility |
|---|---|
| **JDBC** | Standardizes the Java interface for communicating with an RDBMS |
| **JDBC driver** | Implements JDBC and the DBMS protocol |
| **SQL** | Query/manipulation language executed by the DBMS |
| **Connection pool** | Manages, reuses, and bounds the number of connections |
| **JdbcTemplate / Spring JDBC** | Reduces boilerplate when using JDBC and integrates with Spring transactions |
| **JPA** | Persistence standard based on entities and a persistence context |
| **Hibernate** | An ORM that typically uses JDBC as its underlying RDBMS communication layer |

**JDBC is not an ORM.** It does not automatically map entities and relationships like JPA/Hibernate. Nor does JDBC eliminate **SQL dialect** differences: PostgreSQL has ON CONFLICT and INSERT ... RETURNING, while other DBMSs have different upsert or generated-key syntax.

## 3. Key JDBC Components

| API | Used For | Notes |
|---|---|---|
| **DriverManager** | Locating a driver by JDBC URL and opening a Connection | Not a connection pool |
| **DataSource** | Providing Connections, usually injected into repositories | May or may not be pooled |
| **Connection** | Communication session with transaction state | Close/return to pool promptly |
| **Statement** | Sending raw SQL directly | Never concatenate user input into SQL |
| **PreparedStatement** | SQL with placeholders and bound parameters | Preferred for input data |
| **CallableStatement** | Calling stored procedures if supported by the DBMS | Behavior depends on the driver |
| **ResultSet** | Iterating result rows and columns | Lifecycle tied to Statement/Connection |
| **SQLException** | Reporting errors from driver/DB | Inspect SQLSTATE and vendor error code |
| **DatabaseMetaData** | Querying capabilities, table info, and driver details | Useful for tooling/diagnostics |

Common data type mappings:

- **BIGINT** ↔ **long / Long**.
- **VARCHAR** ↔ **String**.
- **NUMERIC/DECIMAL** ↔ **BigDecimal**, suitable for monetary data requiring exact decimal arithmetic.
- **BOOLEAN** ↔ **boolean / Boolean**.
- **DATE** ↔ **LocalDate** when the driver supports appropriate Java time mapping.
- **TIMESTAMP** ↔ appropriate Java temporal type matching DB/driver timezone conventions.

If a SQL column can be NULL, do not carelessly map it to a primitive type and treat it as zero or false. For money, avoid **double** when decimal precision is required.

## 4. Flow of a SQL Statement from Java to DB

~~~mermaid
sequenceDiagram
    participant J as Java Repository
    participant P as DataSource/Pool
    participant D as JDBC Driver
    participant S as RDBMS
    J->>P: getConnection()
    P-->>J: Connection
    J->>D: prepareStatement + bind
    J->>D: executeQuery()
    D->>S: SQL + parameters
    S-->>D: Rows or error
    D-->>J: ResultSet / SQLException
    J->>P: Connection.close()
~~~

Actual workflow:

1. The repository borrows a Connection from the DataSource.
2. Java prepares SQL with placeholders and binds parameters.
3. The driver translates the command and parameters into the DBMS protocol.
4. The DBMS executes the SQL according to schema, permissions, transaction, and indexes.
5. The driver receives result rows or an updated row count.
6. The repository maps the data into a DTO/domain object and closes resources.

**PreparedStatement** separates the command from input data. Whether the server caches/reuses the query plan depends on the DBMS and driver; do not treat this as an absolute guarantee that every PreparedStatement uses a cached plan.

## 5. Opening Connections: DriverManager and DataSource

### 5.1. DriverManager for Small Examples

~~~java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.Properties;

public class JdbcConnectDemo {
    public static void main(String[] args) throws SQLException {
        String url = "jdbc:postgresql://localhost:5432/training";
        Properties properties = new Properties();
        properties.setProperty("user", System.getenv("DB_USER"));
        properties.setProperty("password", System.getenv("DB_PASSWORD"));

        try (Connection connection =
                     DriverManager.getConnection(url, properties)) {
            System.out.println(connection.getAutoCommit());
        }
    }
}
~~~

This example assumes PostgreSQL has a **training** database, the JDBC driver is on the classpath, and both environment variables are set. Never hardcode passwords in source code or logged URLs. Modern JDBC drivers typically self-register via the Service Provider mechanism; calling Class.forName as in older examples is generally unnecessary.

**DriverManager is not a connection pool.** Each call to open a Connection via DriverManager usually creates a new session with connection, authentication, and server-side resource costs. For multi-request services, a pooled DataSource is generally more appropriate.

### 5.2. DataSource for Repositories

~~~java
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class DbHealthProbe {
    private final DataSource dataSource;

    public DbHealthProbe(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean canConnect() throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            return connection.isValid(2);
        }
    }
}
~~~

**javax.sql.DataSource** is the standard Java package name, not jakarta.sql. A DataSource may be pooled (e.g., HikariCP) or unpooled; the interface itself does not mandate pooling.

**Connection.isValid(2)** checks the connection at call time with a timeout in seconds. After the check, the network can still drop right before SQL is sent, so SQLException must still be handled on actual operations.

### 5.3. Connection Pools and try-with-resources

~~~text
Request A -> borrow Connection 1 -> query -> close -> return to pool
Request B -> borrow Connection 1 -> query -> close -> return to pool
Request C -> borrow Connection 2 -> transaction -> close -> return to pool
~~~

With a pool, calling **Connection.close()** on the wrapper typically means **returning the connection to the pool**, not necessarily closing the physical socket. Therefore, never store a Connection in a singleton field shared across threads.

Pools enforce limits like maximumPoolSize and connectionTimeout. If too many requests hold connections for too long, the pool exhausts and new requests wait. Increasing the pool size indefinitely will not speed up a SQL query missing an index; total connections across all instances can also overload the DB.

## 6. Example Table in PostgreSQL

~~~sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    owner_name VARCHAR(120) NOT NULL,
    balance NUMERIC(18, 2) NOT NULL CHECK (balance >= 0)
);

INSERT INTO accounts (id, owner_name, balance)
VALUES
    (101, 'An', 150000.00),
    (102, 'Binh', 50000.00);
~~~

**PRIMARY KEY** prevents duplicate IDs. **CHECK(balance >= 0)** enforces a rule in the DB. **NUMERIC(18,2)** is better suited for illustrating money than floating-point numbers; production systems also need currency codes, rounding rules, auditing, and duplicate-write protection.

## 7. Querying with PreparedStatement and ResultSet

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

public final class AccountRepository {
    private final DataSource dataSource;

    public AccountRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public record Account(
            long id, String ownerName, BigDecimal balance) {}

    public Optional<Account> findById(long accountId)
            throws SQLException {
        String sql = """
                SELECT id, owner_name, balance
                FROM accounts
                WHERE id = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement stmt = connection.prepareStatement(sql)) {
            stmt.setLong(1, accountId);

            try (ResultSet rows = stmt.executeQuery()) {
                if (!rows.next()) {
                    return Optional.empty();
                }

                return Optional.of(new Account(
                        rows.getLong("id"),
                        rows.getString("owner_name"),
                        rows.getBigDecimal("balance")));
            }
        }
    }
}
~~~

Explanation:

- **?** is a placeholder for a SQL value; JDBC parameter indices start at **position 1**.
- **setLong(1, accountId)** binds the value instead of concatenating strings into SQL.
- **executeQuery()** returns a ResultSet with the cursor initially positioned before the first row; **next()** advances to the next row.
- **getLong/getString/getBigDecimal** read columns and map them into a Java record.
- **Optional.empty()** indicates no matching record was found.
- **try-with-resources** closes ResultSet, PreparedStatement, and Connection even if an exception occurs.

### 7.1. executeQuery and executeUpdate

| Method | Used For | Result |
|---|---|---|
| **executeQuery()** | Row-returning statements, usually SELECT | ResultSet |
| **executeUpdate()** | INSERT, UPDATE, DELETE, or appropriate DDL | Update count / affected rows |
| **execute()** | Statements that may return multiple result forms | Boolean indicating whether the first result is a ResultSet |

Example updating a name:

~~~java
String sql = "UPDATE accounts SET owner_name = ? WHERE id = ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement stmt = connection.prepareStatement(sql)) {
    stmt.setString(1, newOwnerName);
    stmt.setLong(2, accountId);

    int affected = stmt.executeUpdate();
    if (affected != 1) {
        throw new IllegalStateException("Account not found");
    }
}
~~~

This is an illustrative snippet assuming the required variables exist. **One successful statement does not prove an entire multi-step business workflow succeeded**; a transaction is required when multiple statements must commit together.

### 7.2. Preventing SQL Injection

Unsafe:

~~~java
String sql = "SELECT id FROM accounts WHERE owner_name = '"
        + userSuppliedName + "'";
~~~

Special input can alter the SQL syntax and meaning, creating a **SQL injection** vulnerability.

Use parameter binding:

~~~java
String sql = "SELECT id FROM accounts WHERE owner_name = ?";
try (PreparedStatement stmt = connection.prepareStatement(sql)) {
    stmt.setString(1, userSuppliedName);
    try (ResultSet rows = stmt.executeQuery()) {
        while (rows.next()) {
            // Process found IDs.
        }
    }
}
~~~

The **?** placeholder is for **values**, not table/column names or ORDER BY keywords. If an API lets callers choose a sort column, validate it against an allowlist of permitted column names.

PreparedStatement does not replace least-privilege DB permissions and user authorization checks.

## 8. ResultSet, NULL, Memory, and Lifecycle

Reading multiple rows:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement stmt = connection.prepareStatement(
             "SELECT id, owner_name, balance "
             + "FROM accounts ORDER BY id");
     ResultSet rows = stmt.executeQuery()) {

    while (rows.next()) {
        long id = rows.getLong("id");
        String owner = rows.getString("owner_name");
        BigDecimal balance = rows.getBigDecimal("balance");
        // Map to DTO while ResultSet is still open.
    }
}
~~~

If a SQL column can be **NULL**, primitive getters like **getLong** may return 0 for NULL. Call **rows.wasNull()** immediately after the getter to distinguish:

~~~java
long value = rows.getLong("referrer_id");
Long referrerId = rows.wasNull() ? null : value;
~~~

Never return a ResultSet after closing the Connection:

~~~java
// Broken design: resources are already closed when caller receives ResultSet.
public ResultSet findAll() throws SQLException {
    try (Connection connection = dataSource.getConnection();
         PreparedStatement stmt = connection.prepareStatement(
                 "SELECT * FROM accounts")) {
        return stmt.executeQuery();
    }
}
~~~

**Map ResultSet to DTOs/records** inside the repository. When processing large datasets, design controlled streaming and never hold a Connection open across HTTP request waits.

**Statement.setFetchSize(n)** is a hint to the driver for how to fetch rows, **not SQL LIMIT**. With PostgreSQL JDBC, cursor-based fetching has requirements around auto-commit, ResultSet type, and driver behavior. If an API only needs 20 rows, use SQL LIMIT and a deterministic ORDER BY, or keyset pagination.

## 9. JDBC Transactions: auto-commit, commit, and rollback

A fresh JDBC Connection normally has **autoCommit = true**: each SQL statement commits on its own upon completion. This is convenient for single queries and standalone operations, but breaks business workflows containing **multiple changes that must be atomic**.

Suppose transferring 100,000 VND from account 101 to account 102. If the debit commits while the credit fails, funds disappear. Both steps must execute within the **same transaction on the same Connection**.

~~~text
connection.setAutoCommit(false)
               |
               v
     UPDATE debit account 101
               |
     UPDATE credit account 102
               |
      Check affected row counts
              / \
            OK   Error
            |     |
         COMMIT  ROLLBACK
~~~

### 9.1. Java JDBC Pattern with Transaction Boundaries

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class TransferService {
    private final DataSource dataSource;

    public TransferService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void transfer(long fromId, long toId, BigDecimal amount)
            throws SQLException {
        if (fromId == toId || amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Invalid transfer details");
        }

        try (Connection connection = dataSource.getConnection()) {
            if (!connection.getAutoCommit()) {
                throw new SQLException(
                        "Connection is already in another transaction");
            }

            connection.setAutoCommit(false);
            boolean transactionEnded = false;
            boolean commitSent = false;
            try {
                String debitSql = "UPDATE accounts "
                        + "SET balance = balance - ? "
                        + "WHERE id = ? AND balance >= ?";
                try (PreparedStatement debit =
                             connection.prepareStatement(debitSql)) {
                    debit.setBigDecimal(1, amount);
                    debit.setLong(2, fromId);
                    debit.setBigDecimal(3, amount);

                    if (debit.executeUpdate() != 1) {
                        throw new IllegalStateException(
                                "Insufficient balance in source account");
                    }
                }

                String creditSql = "UPDATE accounts "
                        + "SET balance = balance + ? WHERE id = ?";
                try (PreparedStatement credit =
                             connection.prepareStatement(creditSql)) {
                    credit.setBigDecimal(1, amount);
                    credit.setLong(2, toId);

                    if (credit.executeUpdate() != 1) {
                        throw new IllegalStateException(
                                "Target account not found");
                    }
                }

                commitSent = true;
                connection.commit();
                transactionEnded = true;
            } catch (SQLException | RuntimeException failure) {
                if (!commitSent) {
                    try {
                        connection.rollback();
                        transactionEnded = true;
                    } catch (SQLException rollbackFailure) {
                        failure.addSuppressed(rollbackFailure);
                    }
                }
                throw failure;
            } finally {
                if (transactionEnded) {
                    // Only re-enable autoCommit once the transaction has ended.
                    connection.setAutoCommit(true);
                }
            }
        }
    }
}
~~~

**Key points:**

- **setAutoCommit(false)** switches to manual transaction management.
- **UPDATE ... WHERE balance >= ?** checks and deducts the balance in a single SQL statement. It is superior to reading the balance, checking in Java, and writing a value computed from a stale snapshot without concurrency control.
- **executeUpdate()** returns the affected row count. If the debit or credit updates 0 rows, the business operation failed and must roll back even though JDBC does not necessarily throw a SQLException.
- **commit()** finalizes the transaction; **rollback()** discards uncommitted changes.
- Calling **setAutoCommit(true)** while a transaction is still open can cause an implicit commit per JDBC rules, so the example restores it only after confirming the transaction ended.

**Pattern limitations:** this code illustrates a JDBC transaction owned by the method itself. If COMMIT encounters a network error, the outcome may be **indeterminate**: the server may have committed before the response was lost. The code does not auto-retry on that branch. Production systems need **operation_id/idempotency**, reconciliation workflows, and a connection pool policy that discards or cleans untrusted Connections. The sample also omits transfer history logging; real financial systems require auditing and additional business safeguards.

### 9.2. Same Connection for One Transaction

If the debit uses Connection A and the credit uses Connection B, disabling auto-commit on both **does not create a shared transaction**. Each connection has its own commit/rollback boundary. Transactions spanning multiple DBs or external systems require other coordination mechanisms such as outbox/saga or distributed transactions where infrastructure supports them.

### 9.3. Isolation and Savepoints

JDBC lets you request an isolation level:

~~~java
connection.setTransactionIsolation(
        Connection.TRANSACTION_SERIALIZABLE);
~~~

Other constants include **TRANSACTION_READ_COMMITTED** and **TRANSACTION_REPEATABLE_READ**. DBMSs may differ in implementation details and supported levels; set isolation before starting a transaction and let the connection pool/framework restore state upon connection return.

JDBC also supports savepoints when provided by the driver/DBMS:

~~~java
Savepoint mark = connection.setSavepoint("before_optional");
try {
    writeOptionalNote(connection);
} catch (SQLException error) {
    connection.rollback(mark);
} finally {
    connection.releaseSavepoint(mark);
}
~~~

This is an illustrative snippet; **writeOptionalNote** is application-defined and the connection is under manual transaction management. Rolling back to a savepoint **does not commit the rest**; releasing or rolling back a savepoint can also fail. Use savepoints only for truly optional business steps.

## 10. SQLException and Errors to Classify

JDBC reports errors via **SQLException**. Useful fields include:

~~~java
try {
    // Execute SQL statements or transaction...
} catch (SQLException failure) {
    String sqlState = failure.getSQLState();
    int vendorCode = failure.getErrorCode();

    // Classify by DBMS and failure stage.
    // Never log passwords or sensitive data.
    throw failure;
}
~~~

**SQLSTATE** is a standardized error classification code; **getErrorCode()** holds the DBMS/driver vendor-specific code. There may also be **getNextException()** and a cause chain, especially when frameworks wrap exceptions.

Common examples with PostgreSQL:

| SQLSTATE | Meaning | Typical Handling |
|---|---|---|
| **23505** | UNIQUE violation | Check data/business logic; do not retry blindly |
| **23503** | FOREIGN KEY violation | Check referenced data |
| **40001** | Serialization failure | Roll back and retry the **entire transaction** if safe |
| **40P01** | Deadlock detected | Can retry the entire transaction; fix lock ordering |
| **08xxx** | Connection error | Discard broken Connection; identify failure stage |
| **57014** | Query canceled | Inspect timeouts/query cancellation; do not retry by default |

**Do not retry every SQLException.** UNIQUE or CHECK constraint violations are usually deterministic business errors. When the DBMS confirms a transaction was aborted due to serialization/deadlock, a new attempt must open a new transaction and **re-read data before deciding**.

### 10.1. Losing the Response on COMMIT Does Not Mean Rollback

~~~text
Java                           Database
 |--- INSERT order ------------->|
 |<-- execute succeeded ---------|
 |--- COMMIT ------------------->|
 |                        Committed
 X connection lost               |
 |<-- response never arrives ----|
~~~

If **connection.commit()** throws a SQLException due to a network issue, Java cannot be sure whether the DBMS committed. A subsequent **rollback** cannot undo a transaction that actually committed.

Designs for critical business operations should:

1. Accept a stable **operation_id/idempotency key** per request.
2. Store this key alongside business data **in the same transaction** with a UNIQUE constraint.
3. After an unknown COMMIT error, reconcile by that key against the **authoritative data source**.
4. If the record exists and payload matches, return the stored result; if payload differs, report a conflict.
5. If the data is not yet visible, account for an in-flight old transaction or asynchronous replica lag; never generate a new key to retry blindly.

**Reconnecting only creates a new connection**; it does not resurrect the lost transaction of the old connection. Side effects outside the DB such as emails or payment gateway calls do not automatically roll back with a JDBC transaction; transactional outbox and idempotent protocols may be needed.

## 11. Timeouts, Broken Connections, and Resources

A Java request has multiple wait stages:

| Stage | Limit | What to Distinguish |
|---|---|---|
| Pool acquisition | Waiting to borrow a Connection | Pool exhaustion does not prove DB failure |
| Connect/login | Opening TCP/TLS/auth session | Not SQL execution time |
| JDBC Statement | **setQueryTimeout(seconds)** | Does not replace all socket timeouts |
| DBMS statement/lock | Waiting for/executing SQL | Depending on DBMS, may cancel statement/transaction |
| Socket/network | Waiting for response | Server-side outcome may be unknown |
| HTTP/gRPC | Request deadline | Includes pool wait, query, mapping, and retries |

Example:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement stmt = connection.prepareStatement(
             "SELECT id FROM accounts WHERE id = ?")) {
    stmt.setLong(1, accountId);
    stmt.setQueryTimeout(2); // unit: seconds
    try (ResultSet rows = stmt.executeQuery()) {
        // Read ResultSet...
    }
}
~~~

There is no guarantee that **setQueryTimeout(2)** will cancel every network wait in exactly 2 seconds; drivers and DBMSs differ in behavior. Coordinate with pool timeouts, socket timeouts, and API deadlines.

### 11.1. Connection Leaks

Broken snippet:

~~~java
Connection connection = dataSource.getConnection();
PreparedStatement stmt =
        connection.prepareStatement("SELECT * FROM accounts");
ResultSet rows = stmt.executeQuery();
// If an exception occurs, resources may never return to the pool.
~~~

Use **try-with-resources** across all success and error paths. Never hold a Connection while calling slow HTTP services, processing large files, or waiting on users. When a pool runs dry, inspect **active, idle, pending**, long-running transactions, and connection hold duration before increasing pool size.

A Connection also carries transaction, isolation, and session state; never share the same Connection casually across threads in a singleton repository.

## 12. JDBC Performance: SQL, Round Trips, and Batching

JDBC passes SQL to the DBMS. Actual speed depends on query plans, indexes, round trips, locks, bandwidth, result size, and Java mapping.

### 12.1. N+1 Queries

~~~text
1 SELECT fetching 100 orders
100 SELECTs fetching each order's customer
=> 101 queries and network round trips
~~~

Consider **JOIN**, querying by a set of IDs, or batch fetching. Measure result sizes and execution plans to avoid trading N+1 for a single query returning excessive data.

### 12.2. PreparedStatement Batching

~~~java
try (PreparedStatement stmt = connection.prepareStatement(
        "INSERT INTO accounts(id, owner_name, balance) VALUES (?, ?, ?)")) {
    for (AccountRow account : accountsToInsert) {
        stmt.setLong(1, account.id());
        stmt.setString(2, account.ownerName());
        stmt.setBigDecimal(3, account.balance());
        stmt.addBatch();
    }

    int[] counts = stmt.executeBatch();
    // Analyze counts and BatchUpdateException errors as needed.
}
~~~

This example assumes the types/collection **AccountRow**, **accountsToInsert**, and a Connection in an appropriate transaction. **addBatch/executeBatch** can reduce round trips; the driver may throw **BatchUpdateException** with counts of rows processed before the error. Never consider a batch complete until verified and committed.

Overly large batches can increase lock hold times, Connection hold times, and memory usage. Choose batch sizes empirically, and never use batching as a substitute for data constraints.

### 12.3. Generated Keys and Driver Differences

JDBC supports **Statement.RETURN_GENERATED_KEYS**, though support varies by driver. PostgreSQL offers **INSERT ... RETURNING**. Never assume all DBMSs return generated keys or update counts in the same way.

### 12.4. Performance Observability

Measure separately **connection acquisition time**, **SQL execution time**, **rows returned**, **SQL statements per request**, and **transaction Connection hold time**. If a query is slow, inspect its execution plan and indexes before simply raising pool size or query timeout.

## 13. Security at the JDBC Boundary

- **PreparedStatement for user-supplied values**; allowlist table/column names and sort directions when dynamic SQL is unavoidable.
- **Least-privilege DB accounts**, avoiding superuser credentials for ordinary APIs.
- **Secret manager / appropriate environment variables** to supply credentials; never hardcode or log passwords.
- **TLS and certificate/hostname verification** per deployment infrastructure.
- **Limit row counts, query duration, and concurrency** to prevent resource abuse.
- **Business-level authorization**: a service's DB role does not replace checking which rows an HTTP user may view.
- **Responsible logging**: log correlation IDs, SQLSTATE, and operation names; avoid unnecessarily logging PII or sensitive values.

PreparedStatement mitigates SQL injection in value positions, but does not prevent data leaks if a query lacks authorization filters.

## 14. JDBC Beneath Spring JDBC, JPA, and Hibernate

### 14.1. Spring JdbcTemplate

~~~java
@Repository
public class SpringAccountRepository {
    private final JdbcTemplate jdbcTemplate;

    public SpringAccountRepository(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    public BigDecimal getBalance(long accountId) {
        return jdbcTemplate.queryForObject(
                "SELECT balance FROM accounts WHERE id = ?",
                BigDecimal.class,
                accountId);
    }
}
~~~

This is an illustrative snippet with corresponding Spring and BigDecimal imports. **JdbcTemplate** uses DataSource and JDBC underneath, reducing boilerplate for Connection, Statement, ResultSet, and SQLException translation. When no record is found, **queryForObject** throws a Spring-mapped exception; handle it according to the business contract.

### 14.2. JPA/Hibernate

JPA operates on entities and a persistence context. Hibernate is an ORM that typically generates SQL and uses a JDBC driver/Connection underneath. An ORM helps manage entity lifecycles, dirty checking, and relationships, but does not eliminate:

- **N+1 queries** from fetch strategies.
- Flushing before commits or queries.
- Locks, transaction isolation, and deadlocks.
- Pool failures and SQL dialect differences.
- The need to inspect real SQL and execution plans.

### 14.3. Spring-Managed Transactions

~~~java
@Service
public class PaymentService {
    private final PaymentRepository repository;

    public PaymentService(PaymentRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void transfer(TransferCommand command) {
        repository.debit(command);
        repository.credit(command);
        repository.recordAudit(command);
    }
}
~~~

Types **PaymentRepository** and **TransferCommand** are application-defined components. When using Spring's transaction manager, **never manually call commit/rollback or setAutoCommit** on a framework-owned Connection. Check propagation, rollback rules, and self-invocation/proxy behavior on Transactional methods.

## 15. When Should You Use Direct JDBC?

| Need | Suitable Approach to Consider |
|---|---|
| Learning SQL/transactions, writing small apps or tools | Direct JDBC |
| Service needing explicit SQL control, few complex entities | Spring JDBC/JdbcTemplate or a SQL mapper |
| Domain with many entities, relationships, and lifecycles | JPA/Hibernate when the team understands ORM |
| Advanced SQL reporting, specialized data formats | JDBC/native SQL if easier to control |
| Large-scale import/export | JDBC batching/streaming or specialized DB tools |

There is no rule that **JDBC is always faster than ORM**. Actual SQL, fetching strategy, query count, caching, batching, and transaction scope usually matter more than technology labels. Decide based on maintainability and measured performance.

## 16. Testing and Diagnosing JDBC

A persistence layer should have integration tests against a production-like DBMS covering:

1. **SELECT returning 0 or 1+ rows**, NULL and BigDecimal mapping.
2. **PreparedStatement** with inputs containing quotes/special characters.
3. **PRIMARY KEY, UNIQUE, CHECK, and FOREIGN KEY** errors.
4. **Rollback** when the second step of a multi-step operation fails.
5. Two concurrent transactions preserving invariants.
6. **40001/40P01** behavior, with bounded full-transaction retries.
7. Network errors or ambiguous COMMIT outcomes not creating duplicate business operations.
8. Connection/Statement/ResultSet closed even on errors.
9. **N+1** counts, SQL latency, and Connection hold time.

PostgreSQL supports inspecting sessions:

~~~sql
SELECT state, COUNT(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state;
~~~

Inspecting long-running transactions:

~~~sql
SELECT pid, state,
       now() - xact_start AS transaction_age,
       wait_event_type, wait_event
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start;
~~~

These queries are only point-in-time snapshots, and visibility depends on DB role permissions. Combine them with pool metrics (**active/idle/pending/acquire duration**) to distinguish connection waits from slow SQL.

## 17. Common Misconceptions and Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating JDBC as an ORM or DBMS | Wrong responsibility model | Separate API, driver, SQL, and server |
| Using DriverManager on every production request | Opens many new sessions, hard to bound | Use DataSource/pool |
| Concatenating input into SQL | SQL injection | PreparedStatement |
| Forgetting to close resources | Pool exhaustion, cursor/connection leaks | try-with-resources |
| Returning ResultSet after closing connection | Cannot read rows safely | Map to DTO before closing |
| Auto-committing each SQL in multi-step workflow | Half-written data | Single transaction |
| Two Connections for one transfer | No shared atomicity | Same Connection |
| Ignoring update count | May commit failed business logic | Verify every step |
| Re-enabling autoCommit while transaction open | Risk of implicit commit | Clean up transaction explicitly |
| Retrying every SQLException | Amplifies load, creates duplicates | Classify errors and add idempotency |
| Treating COMMIT timeout as definitely rolled back | May create duplicate records | Operation ID / reconciliation |
| Holding Connection across slow HTTP calls | Holds locks, exhausts pool | Keep transactions short |
| Using double for money | Binary rounding errors | BigDecimal and currency rules |

## 18. Self-Check Exercises

**Exercise 1 — Role of JDBC.** Which component plans and executes SQL when Java calls executeQuery?

*Hint:* The DBMS; the driver handles communication and JDBC provides the Java-side interface.

**Exercise 2 — DataSource.** Why shouldn't a web service create a Connection via DriverManager for every request?

*Hint:* Session creation overhead and lack of connection bounding/reuse; use a pooled DataSource when appropriate.

**Exercise 3 — Bind parameters.** Why is WHERE owner_name = ? with setString safer than concatenating user input?

*Hint:* Values are passed as data rather than becoming SQL syntax.

**Exercise 4 — ResultSet.** A method closes the Connection before returning a ResultSet. What is wrong with this design?

*Hint:* ResultSet requires open underlying resources; map to DTOs inside the try-with-resources scope.

**Exercise 5 — Transactions.** Debit updates 1 row, credit updates 0 rows. Should it COMMIT?

*Hint:* No. The business invariant is violated; roll back the entire transaction.

**Exercise 6 — SQLSTATE.** A transaction receives 40001 after reading and writing. Can you retry only the final UPDATE?

*Hint:* No; open a new transaction, re-read, and decide from scratch.

**Exercise 7 — COMMIT timeout.** Connection drops right after sending COMMIT to create an order. The client plans to resend with a new ID. What is the risk?

*Hint:* The first order may have committed; reconcile using the original operation ID.

**Exercise 8 — Performance.** An API needs 100 orders and 100 customers but runs 101 SELECTs. How do you optimize it?

*Hint:* Eliminate N+1 with JOIN/batch fetching, and inspect the SQL plan and data volume.

**Exercise 9 — Pool exhaustion.** The DB is healthy, yet getConnection() times out frequently. What should you check?

*Hint:* Leaks, long-held transactions, active/idle/pending counts, and cluster-wide total pool size.

## 19. Takeaways and Application

**JDBC is the standard bridge between Java and relational databases**: the application calls the JDBC API, the driver communicates with the DBMS, and the DBMS executes SQL along with transaction/storage guarantees. Core primitives are **DataSource/Connection**, **PreparedStatement**, **ResultSet**, **SQLException**, and commit/rollback APIs.

In the Java persistence layer, use parameterized SQL, map types accurately, close resources structurally, verify affected row counts, and keep transactions short. On errors, distinguish business constraint violations, retryable aborted transactions, and indeterminate COMMIT outcomes. Whether using direct JDBC, Spring JDBC, or JPA/Hibernate, understanding this boundary helps build systems that are **consistent, durable, secure, and operationally sound**.
