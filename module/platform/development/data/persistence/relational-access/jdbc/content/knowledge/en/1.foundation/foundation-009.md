# Responsibility Boundaries Among the Application, Driver, and Database in JDBC

## 1. Big Picture: Who Does What?

**JDBC (Java Database Connectivity)** is Java's standard API for applications to work with relational databases. JDBC defines interfaces such as `Connection`, `Statement`, `PreparedStatement`, `ResultSet`, and `SQLException`; meanwhile, the **JDBC driver** is the concrete component enabling the application to talk to a database management system (**DBMS**, such as PostgreSQL, MySQL, Oracle Database, or SQL Server).

When implementing features like "place an order", "transfer money", or "view transaction history", there are three primary actors:

- **The Java application** decides *what the business logic requires*: receiving requests, validating input data, enforcing application-level authorization policies, choosing SQL and parameters, deciding when to start/end transactions, and handling results and errors.
- **The JDBC driver** decides *how JDBC calls are translated into DBMS communication*: managing the connection protocol, sending statements and parameters, converting data types, turning results into JDBC objects, reporting capabilities, and surfacing errors via Java types.
- **The database/DBMS** decides *how data is actually stored, read, and protected*: parsing and executing SQL, optimizing query plans, enforcing keys/constraints/permissions, coordinating transactions and locks, and persisting data durably per system guarantees.

```mermaid
flowchart LR
    U[User / API client] --> A[Java Application<br/>business logic, SQL, parameters, transactions]
    A --> J[JDBC API<br/>Connection, PreparedStatement, ResultSet]
    J --> D[JDBC Driver<br/>protocol, type conversion, error mapping]
    D <--> DB[(DBMS<br/>SQL, permissions, constraints, transactions, data)]
    DB --> D
    D --> J
    J --> A
    A --> U
```

This diagram is a **responsibility model**—it does not mean the JDBC API is always a separate process or server. The API is a Java contract; the driver is typically a library running inside the application process. The DBMS usually runs on a separate server or service, though embedded database systems also exist.

Crucially: **the JDBC standard does not make all databases behave identically**. JDBC standardizes *how calls are made*, while SQL syntax, feature support, transaction details, and performance still depend on the DBMS, driver, and configuration.

## 2. Responsibility Matrix by Task

| Task | Java Application | JDBC Driver | DBMS |
| --- | --- | --- | --- |
| Decide what data to read/write | Forms business intent, chooses SQL and values | Receives SQL statement and parameters from JDBC | Executes valid SQL statements |
| Open connection | Supplies address, credentials, config; calls API | Establishes protocol and session | Authenticates, creates session, checks connection privileges |
| Bind `?` parameters | Chooses position, type, and value via `setXxx` | Encodes/transmits values per protocol, optionally prepares statement | Interprets and executes query with bound values |
| Data types | Selects `BigDecimal`, `LocalDate`, `String`, etc. | Maps between Java/JDBC types and DBMS data types | Stores, validates, and computes using DBMS types |
| Data constraints | Validates business rules and returns friendly errors | Relays requests, maps errors | Enforces `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `CHECK` when defined |
| Authorization | Determines which end user can perform which action | Connects using provided identity, supports security options | Enforces privileges of the database account/role |
| Transactions | Chooses scope, `commit`/`rollback`, error handling | Forwards transaction control calls | Guarantees transaction properties per isolation level and system capability |
| Query optimization | Picks appropriate queries and schema/indexes with DBAs; measures timing | Optimizes wire exchange, buffering, and driver features | Plans and executes queries against live data and indexes |
| Result processing | Reads `ResultSet`, maps into business objects | Provides cursor, converts data, reports errors | Produces result rows and columns |
| Error recovery | Decides retries, idempotency, business error responses | Supplies `SQLException`, SQLState, and driver details | Detects constraint violations, deadlocks, storage errors, etc. |

A single task often involves multiple layers working together. For instance, **security** does not belong to just one side: the application enforces business authorization, the driver transmits data securely when properly configured, and the DBMS enforces account permissions.

## 3. JDBC API vs. JDBC Driver: Separating Contract from Implementation

JDBC provides a fairly uniform programming interface:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public class ProductRepository {
    private final DataSource dataSource;

    public ProductRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public String findName(long productId) throws SQLException {
        String sql = "SELECT product_name FROM products WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, productId);

            try (ResultSet results = statement.executeQuery()) {
                return results.next() ? results.getString("product_name") : null;
            }
        }
    }
}
```

In this example, the application:

1. Receives the `productId` to look up and selects the appropriate SQL.
2. Acquires a `Connection` from a preconfigured `DataSource`.
3. Creates a `PreparedStatement` and binds the parameter via `setLong(1, productId)`.
4. Reads `ResultSet` and converts the result into a return value.
5. Closes resources using `try-with-resources`.

The driver implements the communication steps needed for those calls to work; the application does not assemble DBMS protocol packets manually. The DBMS receives the request and executes the SQL based on existing data and session permissions.

**Note on `PreparedStatement`:** the parameter-binding API is part of the JDBC contract, but whether the driver prepares statements server-side, emulates part of it client-side, caches statements, or chooses a particular parameter-passing mode is driver-dependent. Never assume every driver executes with the exact same strategy just because the code uses the same API.

### 3.1. Which Layer Owns `DataSource` and the Connection Pool?

`javax.sql.DataSource` is an interface for **providing `Connection` objects**. A `DataSource` may open a fresh connection directly or be backed by a **connection pool** that manages and reuses physical connections. A connection pool is an infrastructure component of the application, framework, or library—not a DBMS query optimizer feature and not necessarily part of the driver itself.

With a pool, `connection.close()` typically **returns the connection to the pool** rather than immediately closing the physical socket. Exact behavior depends on the pool implementation; the application must still call `close()` promptly and avoid holding a `Connection` across requests unnecessarily.

## 4. SQL Boundary: Application States Intent, DBMS Executes

SQL is the language for requesting data and operations on data. The application decides **filter conditions, selected columns, ordering, row limits, and parameters**; the DBMS decides how to execute the query using an execution plan based on statistics, indexes, memory, and system state.

Example:

```sql
SELECT id, total_amount
FROM orders
WHERE customer_id = ?
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

- **The application** verifies a user may view only their own orders, passes the authenticated ID as the `customer_id` parameter, and requests at most 20 recent rows.
- **The driver** transmits the query and parameter over the JDBC connection mechanism.
- **The DBMS** validates the connection account's permissions, parses SQL, chooses whether to use an index or sort, and returns the results.

The SQL example uses `LIMIT`, which is common in some DBMSs; other DBMSs may use `FETCH FIRST` or `OFFSET ... FETCH`. **The JDBC driver is not obligated to translate all SQL dialects automatically.** The application layer or data access library must supply SQL compatible with the target DBMS.

For **SQL injection**, the application is responsible for separating input values from SQL syntax using `?` parameters:

```java
// Correct: externally supplied value is bound as a parameter.
String sql = "SELECT id FROM accounts WHERE username = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, username);
    try (ResultSet results = statement.executeQuery()) {
        // Process results.
    }
}
```

Never construct SQL by concatenating `username` or arbitrary user strings directly. The `?` placeholder is for **values**, not table names, column names, or SQL keywords; when structure must vary, the application must select from a predefined list of valid options.

## 5. Data Validation Boundary: Business Rules vs. Constraints

Suppose an order has a total amount, a customer ID, and a unique order request key.

**The application is responsible for** verifying business eligibility: the customer is active, item quantities are within limits, the caller is authorized to place the order, and error messages are user-friendly. These checks depend on user context and business workflows that the DBMS cannot infer on its own.

**The DBMS is responsible for** protecting final data integrity through the schema and explicitly defined constraints, for example:

```sql
-- Illustrative DDL; exact data types and syntax depend on DBMS.
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    total_amount DECIMAL(18, 2) NOT NULL,
    request_key VARCHAR(100) UNIQUE,
    CONSTRAINT positive_total CHECK (total_amount >= 0),
    CONSTRAINT customer_reference
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);
```

Application-level checks improve UX, yet cannot replace DBMS constraints when multiple processes, services, or concurrent users operate simultaneously. For instance, two nearly simultaneous requests checking "does this order key already exist" can both pass the Java check; a `UNIQUE` constraint is what prevents duplicates in persisted data.

Likewise, the DBMS enforces only the constraints **actually declared in the schema**. If `UNIQUE` is not defined, the DBMS will not guess that a business code must be unique. Constraint support and behavior can differ across DBMSs and should be verified on the target environment.

**The driver in the middle** does not decide "valid order" policies for the application. When the DBMS rejects invalid data, the driver surfaces `SQLException` or an appropriate subclass so the application can classify and respond.

## 6. Transaction Boundary: Application Defines Scope, DBMS Provides Guarantees

A business request may need to update **multiple rows or tables together**. The application decides which operations belong in the same transaction; the driver forwards transaction control calls; the DBMS executes commit/rollback and isolation levels according to its capabilities.

By JDBC default, a new `Connection` starts in **auto-commit** mode: each individual SQL statement commits upon completion per the JDBC contract. When a multi-step operation must succeed atomically, the application must explicitly manage transaction scope or delegate it to a framework.

Example of transferring money between two accounts, assuming `accounts(id, balance)` with `DECIMAL` balance, validated request, and appropriate business-layer idempotency policies:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public class MoneyTransfer {
    private final DataSource dataSource;

    public MoneyTransfer(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void transfer(long fromId, long toId, BigDecimal amount)
            throws SQLException {
        if (fromId == toId || amount == null
                || amount.signum() <= 0) {
            throw new IllegalArgumentException("Invalid transaction");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                String debitSql = """
                    UPDATE accounts
                    SET balance = balance - ?
                    WHERE id = ? AND balance >= ?
                    """;
                try (PreparedStatement debit =
                        connection.prepareStatement(debitSql)) {
                    debit.setBigDecimal(1, amount);
                    debit.setLong(2, fromId);
                    debit.setBigDecimal(3, amount);
                    if (debit.executeUpdate() != 1) {
                        throw new SQLException(
                            "Source account not found or insufficient balance");
                    }
                }

                String creditSql = """
                    UPDATE accounts SET balance = balance + ?
                    WHERE id = ?
                    """;
                try (PreparedStatement credit =
                        connection.prepareStatement(creditSql)) {
                    credit.setBigDecimal(1, amount);
                    credit.setLong(2, toId);
                    if (credit.executeUpdate() != 1) {
                        throw new SQLException("Destination account not found");
                    }
                }

                connection.commit();
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
```

**Responsibility breakdown in this example:**

1. **The application** defines transfer conditions, amount, statement ordering, and commit timing; if a step fails, it requests a rollback.
2. **The driver** sends both update statements and commit/rollback commands via the appropriate protocol, returning `executeUpdate()` counts to Java.
3. **The DBMS** evaluates `WHERE` conditions, locks rows per transaction plan, ensures committed updates persist durably per system guarantees, and rolls back uncommitted changes upon valid request.

This is a **responsibility-boundary teaching example**, not a complete payment system: real implementations require unique transaction IDs/idempotency, ledger entries, timeouts, handling uncertain commit states, exact amount controls, concurrency/deadlocks, authorization, auditing, and domain-specific rules. The code above owns the connection acquired from `DataSource` within the method; when using a framework transaction manager, never call `setAutoCommit`/`commit` directly on a framework-managed connection.

### 6.1. Who Owns Isolation and Locking?

The application can **request** an isolation level such as `Connection.TRANSACTION_READ_COMMITTED` via `setTransactionIsolation(...)` if supported, or choose DBMS-specific locking clauses. However, **the DBMS decides and executes** locking, MVCC, which concurrency anomalies are prevented, and deadlock detection. The driver can expose capability queries via `DatabaseMetaData`; it cannot make an unsupported DBMS support an isolation level.

Never assume "using a transaction" means the application no longer needs to think about concurrent contention. Cross-request consistency still requires proper constraints, isolation, and retry handling.

## 7. Data Type Boundary: Java, JDBC, and Storage Types

Java and SQL do not share the same type system. The application chooses business-appropriate types; the driver maps values via JDBC; the DBMS stores data using declared SQL types.

| Need | Common Java Type | JDBC API | Common SQL Type |
| --- | --- | --- | --- |
| Large integer identifier | `long` / `Long` | `setLong`, `getLong` | `BIGINT` |
| Exact monetary amount | `BigDecimal` | `setBigDecimal`, `getBigDecimal` | `DECIMAL` / `NUMERIC` |
| Short text | `String` | `setString`, `getString` | `VARCHAR` |
| Calendar date | `LocalDate` | `setObject`, `getObject(..., LocalDate.class)` when supported | `DATE` |
| Timestamp | `LocalDateTime`, `OffsetDateTime`, or business-appropriate type | `setObject`, `getObject` when driver supports | `TIMESTAMP` and variants |
| Nullable value | Reference type or `Optional` at business layer | `setNull`, `getObject`, `wasNull` | Nullable column |

When calling `getInt()` or `getLong()`, SQL `NULL` can convert to `0`; call `ResultSet.wasNull()` immediately after the read if you need to distinguish `NULL` from 0. Alternatively, use `getObject` to obtain an appropriate reference type.

For **temporal data**, the application must decide whether a value represents a local date, local time, or an absolute instant; the driver performs mapping per its capabilities and configuration, while the DBMS applies the semantics of its `TIMESTAMP` type and time zone. You cannot assume every `TIMESTAMP` type across all DBMSs is identical. For currency, `BigDecimal` and `DECIMAL` are usually more suitable than binary floating-point types when exact arithmetic is required.

## 8. Security Boundary: Multiple Defense Layers Coexist

An application can connect to a database successfully and still leak data if authorization is wrong. Three distinct protection layers apply:

**Application layer** authenticates end users and checks business permissions. For instance, when querying a customer's orders, the application must determine which `customer_id` is authorized rather than trusting an ID sent blindly in a request. Data passed into SQL must be parameterized.

**Connection/driver layer** applies connection credentials and security options such as TLS when supported and properly configured by both the DBMS and driver. The driver does not know end-user authorization policies; each connection is normally recognized by the DBMS as the account/role used to open the session.

**DBMS layer** authenticates the connection account and enforces `SELECT`, `INSERT`, `UPDATE`, `DELETE`, schema privileges, or other DBMS-supported security mechanisms. Use **least-privilege** accounts per service and never grant full DBMS admin rights to a read-only API.

Examples of authorization issues that all three layers help prevent:

| Situation | Primary Responsibility |
| --- | --- |
| User A tries to view User B's orders by changing a URL | Application authenticates and authorizes per resource; can combine with DBMS policies |
| Request contains characters capable of altering SQL syntax | Application uses parameters; driver performs value binding |
| Application account has unnecessary `DROP TABLE` privileges | Configure DBMS account privileges using least privilege |
| DB credentials written directly to logs | Application, operations, and secret management practices |
| Network traffic transmitted unprotected | Configure driver, endpoint, and DBMS with appropriate transport security |

## 9. Performance Boundary: The Driver Does Not Fix Slow Queries Alone

When a screen loads slowly, pinpoint **which layer consumes the time**:

- **Application:** issuing too many queries, N+1 loops, selecting excessive columns, heavy object conversion, or holding connections during non-database work.
- **Driver/connection:** poorly tuned fetch size, buffering, network latency, cursors, statement caching, or connection pool sizing; excessive network round-trips.
- **DBMS:** missing suitable indexes, poor query plans, large tables, stale statistics, lock contention, slow I/O, or resource exhaustion.

Example with a 1-million-order list:

```java
// Hint to the driver for how many rows to fetch per batch.
statement.setFetchSize(200);
```

`setFetchSize(200)` **is not equivalent** to SQL `LIMIT 200`: fetch size only hints the driver's fetching behavior and can be applied differently across drivers. If the application needs **page 2 of 20 orders**, the SQL statement itself must limit and offset the page; if it needs to **process the entire dataset**, choose streaming/cursors or checkpointed chunk queries.

When diagnosing slowness, measure connection wait time, SQL execution time, `ResultSet` reading time, row/byte counts returned, and DBMS execution plans/metrics if available. Increasing fetch size will not fix an unfiltered query; adding an index will not fix a connection leak in application code.

## 10. Error Boundary: Detecting, Reporting, and Deciding Recovery

Errors can originate from many places, yet usually reach Java as a `SQLException`. The driver translates DBMS errors or connection failures into exceptions; the application decides what to report and whether a retry is allowed.

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
         "SELECT id FROM products WHERE id = ?")) {
    statement.setLong(1, productId);
    try (ResultSet rows = statement.executeQuery()) {
        while (rows.next()) {
            System.out.println(rows.getLong("id"));
        }
    }
} catch (SQLException error) {
    System.err.println("SQLState: " + error.getSQLState());
    System.err.println("Vendor code: " + error.getErrorCode());
    // Caller decides whether to log, map to business error, or safely retry.
    throw error;
}
```

This example assumes `dataSource` is configured, `productId` is available, and the enclosing method allows throwing `SQLException`.

| Error | Common Origin | How the Application Should View It |
| --- | --- | --- |
| SQL syntax error | DBMS parses SQL; driver reports | Fix SQL/dialect; do not blindly retry |
| `UNIQUE` or `FOREIGN KEY` violation | DBMS checks constraint | Return appropriate business error or adjust workflow |
| Timeout or lost connection | Network/driver/DBMS | Classify error, evaluate retry and transaction state |
| Deadlock or serialization conflict | DBMS coordinates transactions | May retry **the entire transaction** when safely designed |
| `ResultSet` closed while still in use | JDBC lifecycle in application/driver | Fix resource management logic |

**Do not retry every `SQLException`.** Safe retries depend on whether the statement has side effects, whether the transaction is still valid, and whether the operation is **idempotent**. In particular, if a connection drops during `commit()`, the application may **not know for sure** whether the DBMS committed the transaction. Re-running an order creation or money transfer without a unique business/request key can cause duplicate execution. That requires status reconciliation and idempotency in business design.

## 11. Common Misconceptions About JDBC

| Misconception | Reality |
| --- | --- |
| "JDBC makes every database behave identically." | JDBC standardizes the Java API; SQL syntax, data types, and features still differ |
| "The driver decides whether an order is valid." | The application defines business rules; the DBMS enforces declared constraints |
| "Using `PreparedStatement` automatically handles authorization." | Parameter binding mitigates SQL injection; application and DBMS authorization are still required |
| "Calling `commit()` means Java writes data to disk itself." | Java sends the command; the DBMS implements commit and durability mechanics |
| "Checking duplicates in Java is enough." | Concurrent contention requires `UNIQUE` constraints or appropriate DBMS consistency checks |
| "`DataSource` always has a connection pool." | It is an interface; concrete implementations may pool or open fresh connections |
| "`setFetchSize(100)` limits total returned rows." | It is a driver fetching hint; row limits must use SQL or result-limiting APIs |
| "The driver safely retries all network errors automatically." | The application must decide retries based on transactions, idempotency, and outcome state |
| "Since the app validates input, constraints aren't needed." | The DBMS must protect data against multiple writers and access paths |

## 12. How to Pinpoint the Responsible Layer When Designing or Debugging

When facing a requirement or incident, ask in order:

1. **Is this a business decision?** For example, "who can view which orders", "which orders qualify for a refund", "which steps form a transaction". If so, start with the application and business contract.
2. **Is this translation between Java and the SQL protocol?** For example, how `LocalDate` is bound, TLS or fetch-size configuration, or whether the driver supports cursors. If so, check driver documentation and verify configuration.
3. **Is this data integrity or how SQL executes on real data?** For example, `UNIQUE` violations, locks, isolation, query plans, or indexes. If so, inspect schema, transaction state, and DBMS execution plans.
4. **Are multiple layers involved?** For example, a connection drop mid-transaction: the DBMS may have committed, the driver throws a connection error, and the application must recover via idempotency. Do not force every issue into a single layer.

### Synthesis Example: Place Order API

A `POST /orders` API receives a shopping cart from a user:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Java Application
    participant J as JDBC Driver
    participant D as DBMS
    C->>A: POST /orders
    Note over A: Authenticate, validate cart,<br/>permissions, and request key
    A->>J: prepareStatement + bind values
    J->>D: Query/write data in transaction
    Note over D: Check privileges, locks,<br/>PK/FK/UNIQUE/CHECK
    D-->>J: Row count, result, or error
    J-->>A: ResultSet / update count / SQLException
    Note over A: Commit or rollback;<br/>map to business response
    A-->>C: Order placement result
```

This example also shows that when one layer does its job properly, the other layers must still do theirs. The driver cannot know end-user permissions unless the application checks context; the DBMS cannot know what a shopping cart means if the schema and constraints do not capture it; the application cannot guarantee atomicity using plain Java assignments alone.

## 13. Self-Check Questions

**Question 1.** Two requests simultaneously create an order with the same `request_key`. Both Java checks see it does not exist yet. Which component can guarantee no two records share that key after writing?

**Answer:** A `UNIQUE` constraint enforced by the DBMS, provided `request_key` actually has that constraint. The application must handle the rejection of one request and define idempotent behavior.

**Question 2.** You used `PreparedStatement`, yet User A can still view User B's orders. Is the driver buggy?

**Answer:** You cannot conclude that. `PreparedStatement` handles SQL parameter binding; the application must still verify whether the user is authorized to access the data. The DBMS also needs proper permissions.

**Question 3.** Why can the exact same JDBC call succeed on one DBMS and fail on another?

**Answer:** JDBC standardizes the API; SQL dialects, data, type/cursor/isolation support, and driver configuration can differ. Check the capabilities of both the DBMS and the driver.

**Question 4.** When a query is slow, will increasing `setFetchSize` definitely fix it?

**Answer:** No. If the bottleneck is a full table scan, locking, or a large sort inside the DBMS, changing fetch size may not help. Measure query execution, data transfer, and Java processing separately.

**Question 5.** If the connection drops right when `commit()` is called, can you immediately re-run the entire business operation?

**Answer:** Not necessarily. The transaction may already have committed while Java never received the acknowledgment; check state and use idempotency or reconciliation before retrying.

## 14. Key Principle to Remember

**The Java application owns business decisions and how JDBC is used; the driver owns implementing JDBC communication with the database system; the DBMS owns SQL execution and the data guarantees configured on the system.** In a sound design, each layer fulfills its role and the application verifies behaviors that depend on the driver or DBMS. Mastering these boundaries helps you write maintainable relational access code, debug in the right place, and protect data consistency under concurrent users.
