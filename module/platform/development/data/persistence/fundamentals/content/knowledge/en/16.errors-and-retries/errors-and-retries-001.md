# Classifying Connection, Authentication, Query, and Data Errors

## 1. Where Can a Database Error Come From?

A Java application calls a database to log in, view orders, or deduct inventory. When an operation fails, a generic "Database error" message is not enough to decide how to handle it. The error may originate from the **connection path**, **identity and access permissions**, the **query**, or **data values/constraints**. Those causes lead to very different corrective actions.

For example:

- Unable to connect to the database server due to network loss: check the network, endpoint, timeouts, and service availability.
- Wrong service account password: retrying with the same password usually just generates more error traffic.
- A query references a non-existent column after a new schema deployment: fix the SQL or coordinate application versions and migrations.
- A user enters a negative quantity or two requests try to write the same order code: check input data, constraints, and concurrency handling rules.

This lesson belongs to the **Errors and Retries** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. It connects designing persistence boundaries in Java with query mechanisms, transactions, concurrency control, security, connection management, and durable storage operations.

The goal is to **diagnose the right error class, determine the transaction outcome, and only then decide whether to retry**. Some errors may resolve on retry; others will repeat infinitely unless data, configuration, or program code is changed.

## 2. Four Main Error Categories

| Category | Common Symptoms | Examples | First Handling Step |
| --- | --- | --- | --- |
| **Connection** | Cannot establish or loses a connection, connection timeout | Wrong DNS, server unavailable, TCP connection dropped, TLS failure | Determine whether the error occurred while acquiring a connection, sending SQL, or receiving results; check infrastructure and connection health |
| **Authentication and Authorization** | Cannot verify DB identity or not permitted to access an object | Wrong username/password, revoked privileges, missing `SELECT` on table | Verify secret configuration, DB roles, and least-privilege grants; do not retry blindly |
| **Query** | Invalid SQL or invalid object reference; query canceled/exceeded time limit | Syntax error, non-existent column, schema drift, query timeout | Inspect the statement, schema version, parameters, and execution plan; distinguish SQL errors from timeouts |
| **Data** | Value has wrong type/length/range or violates a constraint | String too long, numeric overflow, invalid foreign key, duplicate `UNIQUE` | Check input, business invariants, constraints, and write contention |

These are **four diagnostic categories**; it does not mean every JDBC error fits neatly into four independent boxes. For example, `serialization_failure` due to transaction contention, `deadlock`, connection pool overload, or DB resource exhaustion all require **separate handling branches**. An error can also surface at a different layer from its root cause: an unapplied migration causes a query error; a gateway timeout may mask the fact that SQL already ran and committed successfully.

### Determining How Far the Operation Got

```mermaid
flowchart TD
    A["Java sends request to persistence layer"] --> B{"Acquired Connection?"}
    B -->|No| C["Connection / pool / credentials / TLS error"]
    B -->|Yes| D{"Prepared and executed SQL?"}
    D -->|Error| E["Syntax, permissions, data, constraint, timeout"]
    D -->|Done| F{"Did COMMIT return a result?"}
    F -->|Succeeded| G["Committed outcome per DB guarantees"]
    F -->|Explicitly rejected by DB| H["Rollback / handle transaction error"]
    F -->|Lost response / lost connection| I["Commit may have occurred without client knowing"]
    I --> J["Look up by operation ID, handle idempotently"]
```

Do not treat a connection error while **opening a connection** the same as a connection error **after sending COMMIT**. The latter can leave an **unknown outcome from the application's perspective**.

## 3. Connection Errors: From the Network to the Connection Pool

A connection error can appear when the application calls `DataSource.getConnection()`, while sending a statement, while waiting for results, or during `commit()`.

### Typical Causes

1. **Endpoint and network:** wrong host/port, DNS failure, firewall block, NAT or proxy dropping connections, TCP connection reset.
2. **Database server:** DB is starting up, failing over, under maintenance, closing ports, exceeding connection limits, or rejecting new connections.
3. **TLS:** invalid/expired certificate, incompatible trust store or TLS configuration. Depending on the driver, the error may surface as a `SQLException` whose cause is an SSL error.
4. **Application-side pool:** no idle connections left, transactions holding connections too long, connection leaks, pool acquisition timeout, or a connection already closed by the server.
5. **Connection loss during execution:** the DB may have executed part or all of the operation before Java received the error. Especially dangerous when the client does not receive the commit response.

**A pool timeout does not necessarily mean the database lost network connectivity.** When a pool has a maximum of 20 connections and 20 requests are holding connections, the 21st request can time out right inside the application even though the DB is healthy. The fix is to inspect connection hold times, hung transactions, concurrency, pool limits, and DB capacity; merely increasing pool size can shift the bottleneck onto the database.

### What Should Be Checked and Logged?

| Check | Purpose |
| --- | --- |
| Did the error occur at `getConnection`, `execute`, or `commit` | Estimate which operations were already sent to the DB |
| SQLSTATE, vendor error code, exception cause | Distinguish connection loss, login rejection, overload, and timeout |
| Pool active/idle/pending, connection wait time | Detect pool exhaustion or connections held too long |
| DB status, restart/failover, and network path | Find infrastructure root causes |
| Connect timeout, socket/read timeout, statement timeout | Know which layer decided to abort waiting |
| Operation ID and durably stored outcome | Recover when a response is lost |

Set timeouts intentionally: pool acquisition timeout, handshake/connect timeout, socket read timeout, and per-statement timeout are **different mechanisms**. A timeout error does not by itself prove the DB canceled the work or rolled back. When a connection is in an unknown state, do not put it back into the flow to continue a transaction as if it were still healthy; let the driver/pool discard it or verify and recover according to contract.

## 4. Authentication and Authorization Errors Are Two Different Problems

**Authentication** verifies *who* is connecting. **Authorization** determines *what* an authenticated identity is allowed to do.

### 4.1. Authentication Failures

For example, the application account uses the wrong secret, the password was rotated without updating the application, or the server's authentication policy rejects the method the client uses.

In PostgreSQL, errors such as `28P01` (*invalid_password*) belong to SQLSTATE class `28`. Changing timeout values or retrying repeatedly with the same credentials usually does not help. You must verify the deployed secret version, principal, authentication method, and that the correct endpoint is being reached.

Do not log passwords, tokens, JDBC URLs containing credentials, or secret data. End-user messages should describe the service error at an appropriate level; DB authentication details belong in protected operational logs.

### 4.2. Authorization Denied

A connection may log in successfully, yet the query:

```sql
SELECT salary FROM employee_payroll;
```

is rejected because the application role lacks `SELECT` privilege on the corresponding table or column. In PostgreSQL, `42501` (*insufficient_privilege*) belongs to SQLSTATE class **42** (*syntax error or access rule violation*), even though the actual cause is **permissions**, not syntax.

Authorization can depend on:

- Database connect privilege, schema usage privilege, and privileges on tables, sequences, functions, or views.
- Current role, role inheritance, `SET ROLE`, and data-layer control policies.
- Row-level security (RLS) or tenant scope rules; missing rows in results are sometimes intentional authorization behavior, not necessarily a SQL error.
- Migration workflow: new objects have not yet been granted to the application account.

**Do not fix this with superuser privileges.** Identify the missing privilege and grant the exact scope required through the system's schema/role management workflow.

### 4.3. Distinguishing DB Privileges from Application User Authentication

HTTP 401/403 for an application user is **not equivalent** to SQLSTATE `28` or `42501`. Most applications use a service account to connect to the database; users are authenticated at the API layer first, and permissions to view/edit individual records are enforced via business logic, query scoping, and DB policies if applicable.

Do not pass raw DB access errors back to the customer as an explanation that "the user lacks permission" when in reality the service account or migration is misconfigured.

## 5. Query Errors: Wrong SQL, Wrong Schema, or Running Too Long?

A query can fail even when the connection is healthy and authenticated.

| PostgreSQL Example | SQLSTATE | Explanation | Typical Fix |
| --- | --- | --- | --- |
| `SELEC * FROM orders` | `42601` | SQL syntax error (*syntax_error*) | Fix the SQL statement/query generator |
| `SELECT * FROM orderz` | `42P01` | Table or relation does not exist (*undefined_table*) | Check migrations, schema, `search_path`, and object names |
| `SELECT bad_column FROM orders` | `42703` | Column does not exist (*undefined_column*) | Sync application code with schema |
| `SELECT ...` missing privilege | `42501` | Authorization; not merely a syntax error | Grant appropriate privilege, check role |
| Statement timed out/canceled | `57014` | Query canceled; may be due to timeout or cancel request | Identify the cause, inspect the plan and timeout |

### Query Structure and Schema Errors

Syntax errors, non-existent tables/columns, or mismatched SQL parameter types are usually **deterministic bugs in application code or schema**. Retrying the same SQL against the same schema will not fix them. Check migration ordering, version compatibility, default schemas, and integration tests.

When a database changes its schema across multiple application versions, evolve the schema compatibly—for example **expand–migrate–contract**: add new structures first, deploy application versions using them, backfill/migrate data, and drop old structures only after dependent versions have stopped running.

### A Query Timeout Does Not Necessarily Mean Wrong SQL

A completely valid `SELECT` can exceed `statement_timeout` due to lock waits, scanning too much data, missing indexes, or high I/O load. Before retrying, examine the execution plan, data volume, lock duration, CPU, I/O, and request budget. Continuing to hammer an overloaded DB with rapid retries can trigger a **retry storm**.

Note the differences:

- **Syntax/semantic error:** repeating the same SQL will usually fail the same way.
- **Timeout or statement cancellation:** determine whether the DB is still processing, whether the transaction has been marked aborted, and whether any effects have already committed.
- **Query returning 0 rows:** usually a valid result, not a `SQLException`. The application decides whether that means "not found", "insufficient stock", or another business state.

## 6. Data Errors: Type Conversion and Integrity Constraints

Data errors usually occur when values sent to the database **are outside the allowed domain** or **violate declared data rules**.

### 6.1. Value/Data Type Errors — SQLSTATE Class 22

Examples:

- String exceeds column size: PostgreSQL `22001` (*string_data_right_truncation*).
- Numeric value out of range for the data type: `22003` (*numeric_value_out_of_range*).
- String cannot be converted to the target type, such as an invalid UUID or number: in some conversions PostgreSQL returns `22P02` (*invalid_text_representation*).

SQL example:

```sql
CREATE TABLE demo_customers (
    customer_id BIGINT PRIMARY KEY,
    nickname VARCHAR(5) NOT NULL
);

-- May fail because nickname exceeds the 5-character limit.
INSERT INTO demo_customers(customer_id, nickname)
VALUES (1, 'longer-name');
```

The right response is to fix the input or adjust limits/schema design per business requirements. Retrying with **the same data** will not shorten the string or bring the number back within bounds.

### 6.2. Integrity Constraint Errors — SQLSTATE Class 23

```sql
CREATE TABLE demo_inventory (
    sku TEXT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE demo_orders (
    order_id UUID PRIMARY KEY,
    sku TEXT NOT NULL REFERENCES demo_inventory(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);
```

| PostgreSQL SQLSTATE | Meaning | Example |
| --- | --- | --- |
| `23505` | `unique_violation` | Two requests attempt to create the same `order_id` |
| `23503` | `foreign_key_violation` | Order references a `sku` that does not exist |
| `23502` | `not_null_violation` | Missing value for a required column |
| `23514` | `check_violation` | `quantity <= 0` or `available < 0` |

In this schema, `UNIQUE` does more than just "catch data errors." It also **coordinates concurrency**: two transactions inserting the same key concurrently may both see "does not exist yet" before writing, but the unique constraint forces the database to arbitrate and prevents both from committing with the same value.

**Do not treat every `23505` as if the request succeeded.** You must know **which constraint was violated**, which business key collided, and whether the request payload is compatible with the prior execution. If it is a retry with the same `operation_id`, the application can look up the previous result and return it; if two different requests claim the same business key, return an appropriate conflict. Never ignore a unique violation and pretend the order was created.

### 6.3. Validation in Java and Constraints in the DB Complement Each Other

Java should validate inputs to give clear feedback, yet database constraints are still required because:

- Multiple write paths, batch jobs, or different services may exist.
- Two transactions can race after the validation step.
- Application bugs or migrations may introduce invalid data into a write path.

Example of an **atomic** statement protecting inventory:

```sql
UPDATE demo_inventory
SET available = available - :quantity
WHERE sku = :sku
  AND available >= :quantity;
```

If the updated row count is 0, that is a **business outcome that needs explanation**, not necessarily an exception. Do not automatically retry forever because "stock wasn't deducted": inventory may genuinely be insufficient.

## 7. SQLSTATE: A Structured Classification Layer

JDBC `SQLException.getSQLState()` returns a SQL status code, typically a **5-character** string. The first two characters indicate the **error class**; the remaining characters classify more specifically. This is more useful than scanning natural-language message strings, but you must understand the **specific DBMS and driver**.

| PostgreSQL Class / Code | Diagnostic Category | How to Interpret During Handling |
| --- | --- | --- |
| `08***`, e.g., `08006` | Connection | Connection failure; check source, timing of failure, and possibility of unknown commit |
| `28***`, e.g., `28P01` | Authentication | Invalid login/authorization specification; fix configuration and secrets |
| `42501` | Authorization | Insufficient privilege on object; belongs to class `42` |
| `42***`, e.g., `42601`, `42P01`, `42703` | Query / schema | Syntax error, missing table/column; fix code or migration |
| `22***`, e.g., `22001`, `22P02` | Value/data type | Data out of bounds or cannot be converted |
| `23***`, e.g., `23505`, `23503` | Constraint | Data constraint violated; identify the specific constraint |
| `40001` | Transaction contention | Serialization failure; usually requires rollback and retrying the **entire transaction** |
| `40P01` | Transaction contention | Deadlock detected; DB chose a victim transaction |
| `55P03` | Lock | Could not acquire lock per policy; check lock wait and timeout |
| `53300` | Resource | Too many connections on the DB side |
| `57014` | Statement canceled | May be timeout or cancel; identify which layer initiated it |
| `25P02` | Current transaction failed | In PostgreSQL, must roll back; find the first exception that broke the transaction |

The specific example codes in this table are for **PostgreSQL**. For instance, MySQL often uses `23000` for several constraint violations and adds vendor error codes; `23505` cannot be treated as a universal duplicate-key marker across all DBMSs.

**SQLSTATE can also be null or incomplete** depending on the driver and failure path. In those cases, combine `SQLException` type, vendor code, nested causes, timing of failure, and DB logs. Do not classify by searching for words like "duplicate" or "connection" in `getMessage()`: message strings can change across drivers, versions, and locales.

## 8. JDBC: Reading the SQLException Chain Properly

`SQLException` exposes several important pieces of information:

- `getSQLState()`: the SQLSTATE code if provided by the driver.
- `getErrorCode()`: the vendor code, meaningful in the context of the DBMS.
- `getNextException()`: the chain of related SQL errors, especially when multiple statements or batch operations fail.
- `getCause()`: the underlying low-level exception, which may reveal socket, SSL, or I/O issues.
- Exception types: `SQLTransientException`, `SQLNonTransientException`, `SQLRecoverableException`, and specific subclasses.

For example, `SQLIntegrityConstraintViolationException` typically indicates a constraint violation, `SQLInvalidAuthorizationSpecException` indicates credential/authorization specification issues, `SQLSyntaxErrorException` indicates a SQL error, and `SQLTransientConnectionException` indicates a transient connection issue. However, **drivers are not guaranteed to pick the exact subtype the application expects for every error code**. Do not rely solely on `instanceof`.

### A Classifier Function to Select the Diagnostic Step

The following Java 17 snippet illustrates a classification policy based on **PostgreSQL SQLSTATE**. This is a diagnostic layer, **not an automatic retry engine**:

```java
import java.sql.SQLException;

public final class DatabaseFailureClassifier {
    public enum Kind {
        CONNECTION,
        AUTHENTICATION,
        AUTHORIZATION,
        QUERY_DEFINITION,
        INVALID_VALUE,
        INTEGRITY_CONSTRAINT,
        TRANSACTION_CONFLICT,
        LOCK_CONFLICT,
        RESOURCE_EXHAUSTED,
        QUERY_CANCELLED,
        FAILED_TRANSACTION_STATE,
        UNKNOWN
    }

    private DatabaseFailureClassifier() {}

    public static Kind classify(SQLException error) {
        // Prefer structured status codes over exception messages.
        for (SQLException current = error; current != null;
                current = current.getNextException()) {
            String state = current.getSQLState();
            if (state == null || state.length() != 5) {
                continue;
            }

            if ("40001".equals(state) || "40P01".equals(state)) {
                return Kind.TRANSACTION_CONFLICT;
            }
            if ("55P03".equals(state)) {
                return Kind.LOCK_CONFLICT;
            }
            if ("53300".equals(state)) {
                return Kind.RESOURCE_EXHAUSTED;
            }
            if ("57014".equals(state)) {
                return Kind.QUERY_CANCELLED;
            }
            if ("25P02".equals(state)) {
                return Kind.FAILED_TRANSACTION_STATE;
            }
            if ("42501".equals(state)) {
                return Kind.AUTHORIZATION;
            }
            if (state.startsWith("08")) {
                return Kind.CONNECTION;
            }
            if (state.startsWith("28")) {
                return Kind.AUTHENTICATION;
            }
            if (state.startsWith("42")) {
                return Kind.QUERY_DEFINITION;
            }
            if (state.startsWith("22")) {
                return Kind.INVALID_VALUE;
            }
            if (state.startsWith("23")) {
                return Kind.INTEGRITY_CONSTRAINT;
            }
        }
        return Kind.UNKNOWN;
    }
}
```

The example above prioritizes the first classified code in the exception chain. A production system should **capture the entire chain**, protect sensitive data, and choose policy based on context. `25P02` is usually just a **consequence** of the first error inside the transaction; logging only the last code makes it easy to lose the root cause.

In particular, the classifier **cannot conclude a retry is safe solely from `Kind.CONNECTION`**. You need to know when the failure occurred and whether the operation is idempotent.

## 9. Distinguishing Retryable Errors from Errors That Must Be Fixed

"Transient" means the cause *might* disappear after some time; "retry-safe" means **repeating the exact operation causes no unintended business side effects**. These two concepts are not synonymous.

| Error Type | Auto-Retry? | Reason |
| --- | --- | --- |
| Wrong password `28P01` | **No** | Repeating the same credentials will not fix the cause |
| Missing privilege `42501` | **No** | Must fix permissions/roles |
| Syntax error `42601` or missing table `42P01` | **No** | Must fix SQL or schema/migration |
| String too long `22001` / `CHECK` violation | **No** with same input | Data does not satisfy constraints |
| `UNIQUE` violation `23505` | **Per business contract** | Could be a retry with the same operation ID or a conflict between two different intents |
| `40001` / `40P01` | **Possibly**, retry whole transaction | Must re-read and re-evaluate decisions, limit attempts, use backoff |
| Lock timeout `55P03` or DB overload | **Conditionally** | Retries can increase load; need limits, jitter, and pressure visibility |
| Connection loss before sending SQL | **Conditionally** | If certain no effect was sent, a new connection can be acquired |
| Connection loss after sending `COMMIT` | **Do not retry blindly** | Outcome may have committed; reconcile/use idempotency |
| Statement/query timeout `57014` | **Conditionally** | Must identify the SQL, cancel/transaction state, and any committed effects |

A sound retry plan includes **attempt limits**, a **total time budget**, **backoff with jitter**, overload signals, and the ability to **stop early** when the DB is unavailable. Avoid having thousands of failing requests all retry at once the instant the server restarts.

For transactions, on a serialization failure, **start a new transaction**, re-read business conditions, and re-execute the entire mutation logic. Re-running only the final `UPDATE` based on a decision computed from an old snapshot can break invariants.

## 10. Connection Errors Around COMMIT: The Outcome May Be Unknown

This is the most dangerous case if the application reacts by "retrying with a new order creation command."

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Java API
    participant D as Database
    C->>A: Create order, operationId=K
    A->>D: BEGIN, INSERT order(K)
    A->>D: COMMIT
    D->>D: Transaction may have committed
    D--xA: Network drops before response
    A-->>C: Timeout / unknown outcome
    C->>A: Retry with same operationId=K
    A->>D: Look up or write idempotently by K
    D-->>A: Return existing order if already committed
    A-->>C: Result of the single operation
```

If JDBC throws a `SQLException` during `commit()`, the application knows **it did not receive a complete confirmation**, but it does not always know whether the database committed or not. Calling `rollback()` in `catch` is reasonable cleanup when possible; it **cannot undo a commit that already completed on the server**.

To handle unknown outcomes:

1. Client or API generates a **stable operation ID** for a business intent.
2. Database enforces `UNIQUE` on the operation ID (scoped by tenant/domain as appropriate) and records the outcome marker in the same transaction as the business effect.
3. On lost response, look up from an **authoritative data source**, or perform an idempotent retry with the **same operation ID and same payload**.
4. If the same ID arrives with a different payload, report a conflict; do not merge two independent requests.
5. For effects outside the DB (payments, emails, webhooks), use separate idempotency and reconciliation mechanisms at each system boundary.

Reading from a lagging replica and not seeing `K` **does not prove** the primary has not committed. If durability/failover policies allow losing an acknowledged commit, the ID helps identify and re-coordinate the intent, but **cannot automatically recover lost data**.

## 11. Java/JDBC Transaction Boundaries: Preserving Root Information on Failure

The example below illustrates an update operation inside a transaction. It uses `PreparedStatement` to bind parameters, rolls back on failure, and preserves rollback errors as well for diagnostics.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

public final class AccountRepository {
    private final DataSource dataSource;

    public AccountRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void updateDisplayName(UUID accountId, String displayName)
            throws SQLException {
        if (accountId == null || displayName == null
                || displayName.isBlank()) {
            throw new IllegalArgumentException("Invalid account data");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try (PreparedStatement statement = connection.prepareStatement(
                    "UPDATE accounts SET display_name = ? WHERE id = ?")) {
                statement.setString(1, displayName);
                statement.setObject(2, accountId);
                int updated = statement.executeUpdate();
                if (updated != 1) {
                    // Account not found (0) is a business outcome, not a connection error.
                    throw new IllegalArgumentException("Account not found");
                }
                connection.commit();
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
}
```

Limitations of this example that must be noted clearly:

- `setAutoCommit(false)` establishes a transaction boundary; the application manages its own connection and does not mix it with a transaction managed by another framework.
- `PreparedStatement` provides typed parameter binding and avoids concatenating user input directly into SQL strings. It **does not** automatically make all data valid: column length, `CHECK`, `UNIQUE`, and foreign keys can still reject values.
- `updated == 0` should be mapped to "not found" or a conflict per the repository contract; it does not necessarily require retry.
- `rollback()` can fail if the connection is already lost. The original exception and suppressed details must be preserved for diagnostics.
- If the error occurs at `commit()`, you still need to handle **commit outcome unknown** before retrying a mutating operation.
- If connections come from a pool, ensure the pool and transaction manager restore connection state upon return; do not assume all pool configurations behave identically.

### Spring Framework: Classifying Properly Beneath the Translated Exception Layer

Spring Data/JPA applications typically see `DataAccessException` or its subclasses rather than `SQLException` directly. For example, `DuplicateKeyException` can represent a unique key violation, while `CannotGetJdbcConnectionException` reflects failure to acquire a connection.

However, the mapping depends on the driver, provider, transaction manager, and exception translation mechanism. When deep diagnostics are needed, extract the **SQLSTATE and vendor code from the underlying SQL cause**, and observe the `@Transactional` boundary. Do not auto-retry based solely on a wrapper exception's name without determining how the transaction ended.

Some errors are thrown at **flush or commit time**, not immediately when the repository method is called. Catching errors only around `save(...)` can miss the phase where the DB actually checks constraints.

## 12. Mapping Errors to APIs and Operational Logs

Never return raw SQL errors to end users because that can leak schema details, parameters, and system information. APIs should map them to **business-meaningful error codes**, while logs retain sanitized technical diagnostics.

| DB Outcome | Appropriate API Response | Condition |
| --- | --- | --- |
| Invalid user data | HTTP 400 or 422 | Can explain which input is invalid per contract |
| Record not found | HTTP 404 | Record does not exist or must not be disclosed per API policy |
| Duplicate business key | HTTP 409 | Identified the specific constraint and confirmed it is a business conflict |
| Retry with completed idempotency key | Return previous result | Verified matching intent/payload |
| Schema error, missing service account privilege | 500 and operational alert | Server-side deployment/configuration error |
| DB temporarily unavailable | 503 or contract-appropriate code | Do not claim a write definitely failed if outcome is unknown |
| Timeout, lock, or serialization conflict | Code matching semantics and retryability | Communicate safe handling guidance, bounded retries |

These HTTP statuses are **design suggestions**, not a mechanical mapping from SQLSTATE. For example, `23505` might map to 409 or signal returning a successful idempotent result; `57014` might be an internal timeout rather than a client error.

### Log Data Worth Recording

Record structured fields: `operation_id`, correlation ID, repository operation name, phase `CONNECT/EXECUTE/COMMIT`, SQLSTATE, vendor error code, constraint name **if safe**, retry count, logical DB role/endpoint, connection wait time, statement duration, and transaction outcome. For sensitive data, log enough to diagnose but **never** log passwords, tokens, full personal payloads, or SQL containing secret values.

Tracking error rates by **cause category** and **phase** helps distinguish infrastructure incidents, deployment bugs, and bad input. A spike in `42P01` after a deploy needs a different response from a spike in `08006` during a failover.

## 13. Testing Error Categories at the Right Boundaries

A useful test suite should verify that **errors are classified accurately, transactions are cleaned up, and the API causes no duplicate side effects**.

### Testing Connection Errors

In a test environment, configure an unreachable endpoint or simulate the DB dropping connections while acquiring one. Verify timeouts and logs. For errors during commit, simulate **losing the response after the server may have committed**; verify retries use the same operation ID.

### Testing Authentication and Authorization

Use a test account with invalid credentials to observe login failures. Use a valid role lacking `SELECT` on a test table to observe authorization failures. Confirm the system does not retry continuously, does not leak secrets, and emits appropriate operational alerts.

### Testing Queries

Run a query with invalid syntax or a non-existent column against a test database. Test query timeouts and lock waits separately to distinguish bad SQL from slow execution. Verify the application reports an appropriate configuration/deployment error and does not auto-retry indefinitely.

### Testing Data and Contention

Test overly long strings, `NOT NULL`, `CHECK`, foreign keys, and `UNIQUE` collisions. For duplicate-key tests, send **two concurrent requests** from two connections to catch `SELECT`-then-`INSERT` races. Verify after commit that only one entity was created and the rejected transaction left no partial changes.

### Testing Failed Transactions

In PostgreSQL, after one statement fails inside a transaction, subsequent queries return `25P02` until rollback. Verify application code rolls back properly and does not mask the first exception. Create controlled `40001` or deadlock errors and verify the application retries the **entire transaction** within allowed limits, rather than retrying only the last statement.

## 14. Procedure for Diagnosing a Production Error

1. **Identify the operation:** which service, which operation ID, which read/write path, primary or replica DB.
2. **Identify the phase:** failed during connection acquisition, query execution, ORM flush, or commit.
3. **Gather evidence:** SQLSTATE, vendor code, exception chain, DB/pool logs, transaction state, and retry history.
4. **Classify:** connection, authentication/authorization, query, data/constraint, contention, or resource issue.
5. **Verify the business outcome:** did a record commit? Is there a risk of unknown commit outcome? Can it be looked up by operation key?
6. **Choose a remedy:** fix configuration/migration/input, or apply bounded retries with idempotency if genuinely safe.
7. **Verify after fixing:** reproduce the error in an integration test, check data invariants, and ensure categorized alerts detect recurrence.

A single failure can appear under multiple wrapper layers. For instance, `CannotGetJdbcConnectionException` could stem from pool timeout, DNS, TLS, or the DB refusing connections; do not treat them all as the same root cause just because the Spring-layer exception class is identical.

## 15. Self-Check Exercises

**Scenario 1.** A Java API receives `SQLSTATE 28P01` when opening a connection. Should it retry continuously with the same credentials, or which components should be checked?

**Scenario 2.** After a deploy, a query reports `42P01`. The DB is still up and other queries work normally. Is this a connection error or a query/schema error? What needs checking?

**Scenario 3.** Two requests concurrently create an order with the same `client_order_ref`. The database returns `23505` to one request. Should every `23505` error be turned into "order created successfully"?

**Scenario 4.** A client calls create-order, the server runs `COMMIT`, but JDBC times out before receiving the response. The client wants to generate a new operation ID and resend. What is dangerous about this?

**Scenario 5.** PostgreSQL returns `40001` when two transactions contend updating a quota. The application only retries the final `UPDATE` while keeping the quota check data from the old read. What is wrong?

**Scenario 6.** All requests are waiting for a connection from the pool and timing out, yet the DB logs no network errors. What might the problem be, and which metrics should be measured?

**Scenario 7.** An `INSERT` gets `23514`, and then all subsequent queries in the same transaction get `25P02`. Which error should be handled first and what action is needed on the transaction?

**Suggested Answers:**

1. `28P01` is an authentication error in PostgreSQL: check the principal, secret, key rotation, and authentication method. Retrying with the same credentials will not resolve it.
2. This is a query/schema error: check migrations, object/table existence, `search_path`, and code version compatibility.
3. No. Identify the constraint, business key, and whether it is a retry of the same intent or a genuine conflict.
4. The commit may have succeeded; a new key can create duplicate operations. Keep the operation ID, look up the result, or perform an idempotent retry.
5. Retrying a serialization failure must open a new transaction and re-read business conditions; using an old snapshot can violate invariants.
6. The pool may be exhausted, connections held too long, or connections leaked. Measure active/idle/pending counts, wait times, and connection hold durations.
7. `23514` is the initial cause (`CHECK` violation); `25P02` is the consequence of the transaction already being in an aborted state. Roll back first before starting a new transaction.

## Conclusion

**Connection errors** require diagnosing the network path, pool, and transaction state; **authentication/authorization errors** require fixing identity or permissions; **query errors** require checking SQL, schema, and timeouts; **data errors** require checking inputs, types, and constraints. Contention errors like serialization failures or deadlocks create an additional need for retries, but retries are only safe when business boundaries and write operations are designed properly.

In **DATA_PERSISTENCE_FUNDAMENTALS**, good error handling starts with **identifying the phase, reading SQLSTATE codes, and reconciling committed outcomes**. With Java/JDBC, preserve original exceptions, roll back when needed, separate permanent from transient errors, and never treat a lost `COMMIT` response as proof the operation did not happen. Doing so keeps the application both operable and protective of data integrity under failures and retries.
