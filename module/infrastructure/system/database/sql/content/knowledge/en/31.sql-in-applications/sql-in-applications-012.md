# Separating Data Errors, Constraint Errors, Connection Errors, and Concurrency Errors

A Java application can issue a syntactically valid `INSERT`, `UPDATE`, or `SELECT` and still fail for very different reasons. A user may submit an amount that cannot convert to `NUMERIC`; a row may violate a foreign key; the database may drop the connection mid-commit; or two transactions may edit the same record concurrently and overwrite each other.

These failures must never be lumped into a single generic "Database error" message. Each category has a different **root cause, response strategy, retryability, and transaction recovery path**.

The lesson **"Separating Data Errors, Constraint Errors, Connection Errors, and Concurrency Errors"**, in the **SQL in Applications** chapter of the **Database SQL** module, explains how to identify and handle these four error categories at the Java/JDBC and SQL boundary:

1. **Data errors:** input values with invalid format, wrong type, or out of range.
2. **Constraint errors:** type-valid values violating integrity rules such as `NOT NULL`, `UNIQUE`, `FOREIGN KEY`, or `CHECK`.
3. **Connection errors:** failing to open a connection, dropped connections, or indeterminate commit outcomes.
4. **Concurrency errors:** competing transactions, deadlocks, serialization failures, lost updates, or conflicts when multiple requests touch one resource.

Primary examples use **Java JDBC and PostgreSQL**. JDBC provides `SQLException`, `SQLState`, and exception subclasses; PostgreSQL defines specific `SQLState` codes. Other DBMSs commonly share similar `SQLState` classes for major categories, though exact codes, transaction behaviors, and vendor metadata can vary.

> **Core principle:** Classify errors by **`SQLState` and transaction context**, never by error message text. Retry only when you know the error is recoverable, the prior transaction was resolved properly, and re-running the operation is safe.

## 1. Four Error Categories at the Application/Database Boundary

An order-write flow typically passes through these stages:

```text
HTTP/API request
      │
      ▼
Validate input data
      │
      ▼
Convert to Java types (BigDecimal, UUID, LocalDate...)
      │
      ▼
JDBC PreparedStatement
      │
      ▼
Database transaction
      │
      ├── Data error
      ├── Constraint error
      ├── Connection error
      └── Concurrency error
      │
      ▼
Commit / Rollback / Controlled retry
      │
      ▼
Domain result / API response
```

### 1.1. Data Errors

Example column:

```sql
amount NUMERIC(12,2) NOT NULL
```

The application receives `"twelve dollars"` and sends it to the numeric column. The database cannot parse the string as a number and returns a data error.

Characteristics:

- Invalid format or type.
- Value exceeds SQL type range.
- Invalid calendar date.
- String exceeds column length or mismatches encoding.
- Often catchable before SQL execution, though the database must still enforce it because the application is not the sole trust boundary.

### 1.2. Constraint Errors

The value `amount = -10.00` is a valid `NUMERIC`, yet it violates:

```sql
CHECK (amount >= 0)
```

This is a **data integrity error**, not a numeric syntax error.

Characteristics:

- Value converts to the SQL type cleanly.
- Cross-row relationships or table rules are violated.
- Examples: duplicate primary key, missing foreign key, `NULL` in required column, `CHECK` or exclusion constraint violation.
- Can arise from invalid requests or from a concurrent transaction altering state after the application checked.

### 1.3. Connection Errors

The application can lose connectivity mid-flight:

```text
INSERT → database executed
COMMIT → network drops before client receives response
```

The client does not know whether commit succeeded. This is an **indeterminate outcome** (*unknown outcome*), fundamentally different from a data error that was definitely rejected.

### 1.4. Concurrency Errors

Two requests simultaneously read stock equal to 1:

```text
Request A reads stock = 1
Request B reads stock = 1
Request A subtracts 1 → stock = 0
Request B subtracts 1 → stock = 0
```

If each writes a value computed from its stale read, both report success even though only one unit existed. That is a **lost update / race condition**.

Concurrency errors can also be surfaced explicitly by the database as deadlocks or serialization failures. Some represent business conflicts to report back to callers; others allow full-transaction retries.

## 2. SQLState: The Standard Code for Classifying JDBC Errors

`java.sql.SQLException` exposes:

```java
String state = exception.getSQLState();
int vendorCode = exception.getErrorCode();
```

**`SQLState`** is typically a five-character string. The first two characters identify the error class (*SQLState class*), and the next three identify the specific condition. With drivers supporting standard `SQLState`, the first two characters support coarse classification.

### 2.1. Key Classes Covered Here

| SQLState class | Category | Meaning |
|---|---|---|
| `22` | Data exception | Invalid data value, conversion, or range error |
| `23` | Integrity constraint violation | Integrity constraint violated |
| `08` | Connection exception | SQL connection failure |
| `40` | Transaction rollback | Transaction rolled back due to conflict or transaction failure |
| `25` | Invalid transaction state | Current transaction state disallows the operation |
| `55` | Object not in prerequisite state | Certain lock/resource errors, e.g., lock unavailable |
| `57` | Operator intervention | Query cancellations or operational intervention |

Not every SQL error falls into these four main groups. For instance, syntax errors belong to class `42`; missing tables/columns are schema/query bugs, not input data errors.

### 2.2. Common PostgreSQL SQLState Codes

| SQLState | PostgreSQL name | Interpretation |
|---|---|---|
| `22P02` | `invalid_text_representation` | String cannot convert to target type |
| `22003` | `numeric_value_out_of_range` | Numeric value out of range |
| `22001` | `string_data_right_truncation` | String exceeds target length |
| `22007` | `invalid_datetime_format` | Invalid date/time format |
| `22008` | `datetime_field_overflow` | Date/time field out of range |
| `23502` | `not_null_violation` | `NOT NULL` violated |
| `23503` | `foreign_key_violation` | Foreign key violated |
| `23505` | `unique_violation` | Unique/primary key violated |
| `23514` | `check_violation` | `CHECK` violated |
| `23P01` | `exclusion_violation` | Exclusion constraint violated |
| `08001` | `sqlclient_unable_to_establish_sqlconnection` | Unable to establish connection |
| `08003` | `connection_does_not_exist` | Connection no longer exists |
| `08006` | `connection_failure` | Connection failure |
| `40001` | `serialization_failure` | Transaction could not serialize |
| `40P01` | `deadlock_detected` | Deadlock |
| `55P03` | `lock_not_available` | Could not acquire requested lock |
| `57014` | `query_canceled` | Query canceled, e.g., statement timeout/cancel |
| `25P02` | `in_failed_sql_transaction` | Transaction is already in aborted state after failed statement |

These specific codes are PostgreSQL's. For other DBMSs, check the corresponding `SQLState` and driver exception catalog.

### 2.3. SQLState Is Not the Vendor Error Code

In JDBC:

- `getSQLState()` returns the `SQLState` status code.
- `getErrorCode()` returns the database/driver vendor-specific error code.

Never compare a PostgreSQL vendor code against SQL Server or MySQL as if they shared one numbering system. For multi-DBMS mappings, prefer `SQLState` and an application abstraction; use vendor codes only for documented engine-specific handling.

## 3. PostgreSQL Example Schema

We create a test schema so SQL statements can run standalone. Never run sample write statements against production tables.

### 3.1. Customers and Orders Tables

```sql
CREATE TABLE IF NOT EXISTS app_error_lab_customers (
    customer_id BIGINT PRIMARY KEY,
    email TEXT NOT NULL,
    CONSTRAINT uq_error_lab_customer_email UNIQUE (email)
);

CREATE TABLE IF NOT EXISTS app_error_lab_orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    amount NUMERIC(12,2) NOT NULL,
    status TEXT NOT NULL,
    version_no INTEGER NOT NULL DEFAULT 0,
    CONSTRAINT fk_error_lab_order_customer
        FOREIGN KEY (customer_id)
        REFERENCES app_error_lab_customers(customer_id),
    CONSTRAINT ck_error_lab_order_amount
        CHECK (amount >= 0),
    CONSTRAINT ck_error_lab_order_status
        CHECK (status IN ('PENDING', 'PAID', 'CANCELLED'))
);
```

### 3.2. Seed Data

```sql
INSERT INTO app_error_lab_customers (customer_id, email)
VALUES
    (1, 'an@example.test'),
    (2, 'binh@example.test')
ON CONFLICT (customer_id) DO NOTHING;

INSERT INTO app_error_lab_orders
    (order_id, customer_id, amount, status, version_no)
VALUES
    (1001, 1, 120.50, 'PENDING', 0),
    (1002, 2,  75.00, 'PENDING', 0)
ON CONFLICT (order_id) DO NOTHING;
```

`ON CONFLICT (customer_id) DO NOTHING` lets the script re-run on an existing lab table. It does not ignore other errors: for example, a duplicate email with a different `customer_id` still violates the unique constraint.

### 3.3. Inspect Initial State

```sql
SELECT * FROM app_error_lab_customers ORDER BY customer_id;
SELECT * FROM app_error_lab_orders ORDER BY order_id;
```

Subsequent sections use these rows to illustrate data, constraints, and concurrent transactions.

## 4. Category 1 — Data Errors

Data errors occur when a value cannot be represented in or converted to the required SQL type.

### 4.1. Unparseable String for a Number

```sql
INSERT INTO app_error_lab_orders
    (order_id, customer_id, amount, status)
VALUES
    (2001, 1, 'twelve dollars', 'PENDING');
```

PostgreSQL cannot parse `twelve dollars` as `NUMERIC`. A typical `SQLState` is:

```text
22P02 — invalid_text_representation
```

### 4.2. Numeric Overflow

```sql
INSERT INTO app_error_lab_orders
    (order_id, customer_id, amount, status)
VALUES
    (2002, 1, 999999999999999999999999.99, 'PENDING');
```

The value exceeds `NUMERIC(12,2)` capacity, typically raising:

```text
22003 — numeric_value_out_of_range
```

### 4.3. Invalid Calendar Date

```sql
SELECT DATE '2026-02-30';
```

February 30 does not exist. PostgreSQL reports a class `22` date/time error, such as `22008` depending on context.

### 4.4. Overly Long String

If a column is defined as:

```sql
nickname VARCHAR(10)
```

and the application writes a string exceeding 10 characters, PostgreSQL can return:

```text
22001 — string_data_right_truncation
```

Truncation vs. rejection behavior depends on type, context, and DBMS; never assume every engine silently truncates.

### 4.5. Checking in Both Application and Database

Java can pre-validate:

```java
if (amount == null) {
    throw new IllegalArgumentException("amount is required");
}

if (amount.scale() > 2) {
    throw new IllegalArgumentException(
        "amount must have at most 2 decimal places"
    );
}
```

Yet Java-side validation does not replace database constraints:

- Data may arrive from another service, batch job, or SQL client.
- Concurrent requests can alter state between check and write.
- Migrations or ops scripts can bypass application code.

**Application validation delivers early, friendly feedback; database constraints guard final integrity.**

### 4.6. Proper Java Types Catch Some Errors Before JDBC

```java
BigDecimal amount = new BigDecimal("120.50");
LocalDate dueDate = LocalDate.of(2026, 11, 14);
UUID customerId = UUID.fromString(
    "550e8400-e29b-41d4-a716-446655440000"
);
```

Parsing failures are caught before calling the database. Still, a valid `BigDecimal` can overflow `NUMERIC(12,2)` or violate `CHECK (amount >= 0)`.

## 5. Category 2 — Integrity Constraint Errors

Constraints are contracts enforced by the database across all write paths.

### 5.1. `NOT NULL`

```sql
INSERT INTO app_error_lab_orders
    (order_id, customer_id, amount, status)
VALUES
    (2101, 1, NULL, 'PENDING');
```

`amount` cannot be null, so PostgreSQL returns:

```text
23502 — not_null_violation
```

This is a constraint error, even if the `NULL` input originated from a data bug in the application.

### 5.2. `UNIQUE` or Primary Key

```sql
INSERT INTO app_error_lab_customers (customer_id, email)
VALUES (3, 'an@example.test');
```

The email already exists, violating:

```text
23505 — unique_violation
```

Causes may include:

- A user registering an already-taken email.
- A duplicate request submission.
- Two concurrent requests creating the same account.
- A race condition between a pre-check and `INSERT`.

You cannot determine the business cause from `23505` alone; you need to know **which constraint** failed and which operation ran.

### 5.3. `FOREIGN KEY`

```sql
INSERT INTO app_error_lab_orders
    (order_id, customer_id, amount, status)
VALUES
    (2102, 999999, 50, 'PENDING');
```

Customer `999999` does not exist, yielding:

```text
23503 — foreign_key_violation
```

This could mean an invalid ID, or that the customer was deleted between application validation and insert.

### 5.4. `CHECK`

```sql
INSERT INTO app_error_lab_orders
    (order_id, customer_id, amount, status)
VALUES
    (2103, 1, -10, 'PENDING');
```

`-10` converts cleanly to numeric, yet fails:

```text
23514 — check_violation
```

Distinguish clearly:

```text
"twelve dollars" → cannot convert to NUMERIC → data exception
-10              → valid NUMERIC but fails amount >= 0 → constraint violation
```

### 5.5. Exclusion Constraints

PostgreSQL also supports exclusion constraints, often used to prevent overlapping time ranges or conflicting pairs under an operator.

`SQLState`:

```text
23P01 — exclusion_violation
```

This remains a constraint violation, not a type-conversion error.

### 5.6. Constraints Are the Final Boundary Against Race Conditions

Unsafe pattern:

```text
SELECT to see if email exists
If not:
    INSERT email
```

Two transactions can both observe "does not exist" and both insert. The `UNIQUE` constraint is the ultimate safeguard.

You can use:

```sql
INSERT INTO app_error_lab_customers (customer_id, email)
VALUES (3, 'an@example.test')
ON CONFLICT (email) DO NOTHING;
```

or `ON CONFLICT ... DO UPDATE` when business semantics permit. Never use `DO NOTHING` to silently swallow a conflict that should be reported to the user.

## 6. Category 3 — Connection Errors

Connection errors do not say the data is bad. They say the application could not communicate with the database as required.

### 6.1. Stages Where Errors Can Occur

```text
1. getConnection()
      └─ Cannot reach host/port or authenticate

2. executeQuery()/executeUpdate()
      └─ Connection reset, timed out, or closed by server

3. reading ResultSet
      └─ Network drops while receiving batches

4. commit()
      └─ Server committed yet reply dropped,
         or server did not commit
         → client may not know the outcome
```

### 6.2. SQLState Class `08`

PostgreSQL codes:

- `08001`: unable to establish connection.
- `08003`: connection does not exist.
- `08006`: connection failure.

Drivers may attach nested exceptions, vendor codes, and specific causes. Network drops, server restarts, DNS failures, pool timeouts, and bad credentials manifest differently.

### 6.3. Not Every Timeout Is a Connection Failure

Examples:

- Pool acquisition timeout waiting for a free connection: pool/application-layer failure, possibly without an `SQLState`.
- `connectTimeout`: failed to open TCP connection to server.
- `socketTimeout`: network read/write timed out, potentially breaking the connection.
- PostgreSQL `statement_timeout`: query canceled, typically `SQLState` `57014`, without necessarily dropping the connection.
- `lock_timeout`: waited too long for a lock, typically `55P03`, not a network error.

Classify by **phase and actual exception** rather than labeling every timeout "database down."

### 6.4. Connection Pools

Applications normally borrow a logical connection:

```java
try (Connection connection = dataSource.getConnection()) {
    // Use connection.
}
```

If the underlying physical connection breaks, the pool/driver must flag or evict it per library mechanics. Never retain a broken connection in a singleton variable for reuse.

### 6.5. Never Retry on a Broken Connection

After a connection failure:

- Never keep issuing queries on that same connection as if nothing happened.
- Close/return the connection per pool contract.
- Borrow a fresh connection for a retry if the operation is safe to retry.
- Never assume the prior transaction retains usable state.

## 7. Category 4 — Concurrency Errors and Transaction Rollbacks

PostgreSQL uses `SQLState` class `40` for transaction rollbacks.

### 7.1. Serialization Failure — `40001`

At `SERIALIZABLE` isolation, the database guarantees results equivalent to a serial schedule. When competing transactions cannot be serialized safely, PostgreSQL aborts one transaction:

```text
40001 — serialization_failure
```

This is **retryable** in many cases, provided you retry the **entire transaction** from the beginning, not just the last statement.

### 7.2. Deadlock — `40P01`

Example:

```text
Transaction A locks row 1
Transaction B locks row 2

A wants row 2 → waits for B
B wants row 1 → waits for A

Database detects wait cycle
→ aborts one transaction
→ 40P01 deadlock_detected
```

The victim transaction rolls back. The application can retry the full transaction under a bounded policy.

### 7.3. Lock Unavailable — `55P03`

If a statement uses `NOWAIT` or lock waiting times out, PostgreSQL can return:

```text
55P03 — lock_not_available
```

This is not a deadlock. The application must decide whether to wait/retry, return a conflict, or skip the record per business rules.

### 7.4. Query Canceled — `57014`

For example, query aborted by `statement_timeout` or cancel request:

```text
57014 — query_canceled
```

Never retry blindly forever. Identify whether cancellation came from timeout, user cancel, ops shutdown, or resource limits.

### 7.5. Aborted Transaction — `25P02`

In PostgreSQL, after a statement fails inside an explicit transaction, subsequent statements are rejected:

```text
25P02 — in_failed_sql_transaction
```

You must `ROLLBACK` the transaction or roll back to a pre-error savepoint. Never treat `25P02` as the root cause; find the **first exception** that triggered the failure.

## 8. SQLState and JDBC Exception Subclasses

JDBC defines helpful subclasses:

| Java class | General meaning |
|---|---|
| `SQLDataException` | Data problem |
| `SQLIntegrityConstraintViolationException` | Integrity constraint violated |
| `SQLTransientConnectionException` | Potentially transient connection failure |
| `SQLNonTransientConnectionException` | Connection failure unusable as-is |
| `SQLRecoverableException` | Recoverable via actions like obtaining a fresh connection |
| `SQLTransactionRollbackException` | Transaction rolled back |
| `SQLTimeoutException` | Timeout during JDBC operation |
| `BatchUpdateException` | Batch update failed, includes update counts |

Drivers do not always instantiate the exact expected subclass for every error. Therefore, inspect **`SQLState`**, check exception subclasses, and preserve vendor info.

### 8.1. Checking SQLState Class Example

```java
import java.sql.SQLException;

static String sqlStateClass(SQLException exception) {
    String state = exception.getSQLState();
    if (state == null || state.length() < 2) {
        return "UNKNOWN";
    }
    return state.substring(0, 2);
}
```

### 8.2. Never Classify by Message Text

Avoid:

```java
if (exception.getMessage().contains("duplicate")) {
    // Duplicate key?
}
```

Messages change across:

- DBMSs and versions.
- Server locale/language settings.
- Drivers.
- Table, column, and constraint names.
- User-supplied input values.

`SQLState` is far more stable for general classification. In PostgreSQL, if you need the exact constraint name, driver extensions (e.g., `PSQLException`/server error detail) can supply it, isolated behind a repository adapter.

## 9. Reading the Full Exception Chain

An `SQLException` exposes:

- `getNextException()` — chained SQL exceptions.
- `getCause()` — underlying Java cause.
- `getSQLState()` — `SQLState`.
- `getErrorCode()` — vendor error code.

Example logging helper:

```java
static void logSqlException(SQLException exception) {
    for (SQLException current = exception;
         current != null;
         current = current.getNextException()) {

        System.err.printf(
            "SQLState=%s, vendorCode=%d, type=%s%n",
            current.getSQLState(),
            current.getErrorCode(),
            current.getClass().getSimpleName()
        );
    }

    Throwable cause = exception.getCause();
    if (cause != null) {
        System.err.println(
            "Cause type=" + cause.getClass().getName()
        );
    }
}
```

Never log SQL parameters containing passwords, tokens, PII, or sensitive payloads. Log error codes, operation names, correlation IDs, and masked details.

### 9.1. `BatchUpdateException`

When a batch fails:

```java
catch (BatchUpdateException exception) {
    int[] counts = exception.getUpdateCounts();
    // Inspect SQLState, counts, and transaction state.
}
```

Update count entries may be affected row counts, `Statement.SUCCESS_NO_INFO`, or `Statement.EXECUTE_FAILED`. Stopping vs. continuing depends on the driver.

**Never infer** that part of a batch committed merely because `getUpdateCounts()` has positive numbers. Inside a transaction, a full rollback can undo everything. Inspect autocommit, driver behavior, and actual transaction state.

## 10. Error Classification Model in Java

The application should centralize classification rather than scattering raw `SQLState` string checks across all layers.

Example:

```java
enum DatabaseFailureKind {
    DATA,
    CONSTRAINT,
    CONNECTION,
    CONCURRENCY,
    TIMEOUT_OR_CANCELED,
    TRANSACTION_STATE,
    OTHER
}
```

### 10.1. Coarse Classification by SQLState

```java
import java.sql.SQLException;

static DatabaseFailureKind classify(SQLException exception) {
    String state = exception.getSQLState();

    if (state == null || state.length() < 2) {
        return DatabaseFailureKind.OTHER;
    }

    String stateClass = state.substring(0, 2);

    return switch (stateClass) {
        case "22" -> DatabaseFailureKind.DATA;
        case "23" -> DatabaseFailureKind.CONSTRAINT;
        case "08" -> DatabaseFailureKind.CONNECTION;
        case "40" -> DatabaseFailureKind.CONCURRENCY;
        case "55", "57" ->
            DatabaseFailureKind.TIMEOUT_OR_CANCELED;
        case "25" -> DatabaseFailureKind.TRANSACTION_STATE;
        default -> DatabaseFailureKind.OTHER;
    };
}
```

This is a **coarse classification**. In production, never lump all `55` or `57` codes under one policy. Inspect specific `SQLState` codes, operation type, and transaction state.

### 10.2. Identifying Deadlocks and Serialization Failures

```java
static boolean isRetryableTransactionConflict(SQLException exception) {
    String state = exception.getSQLState();
    return "40001".equals(state) || "40P01".equals(state);
}
```

In PostgreSQL, these two are the primary candidates for full-transaction retries.

### 10.3. Specific Constraints

```java
static boolean isUniqueViolation(SQLException exception) {
    return "23505".equals(exception.getSQLState());
}

static boolean isForeignKeyViolation(SQLException exception) {
    return "23503".equals(exception.getSQLState());
}

static boolean isCheckViolation(SQLException exception) {
    return "23514".equals(exception.getSQLState());
}
```

These codes are PostgreSQL-specific. For other DBMSs, build matching adapters rather than treating these constants as universally portable.

## 11. Pre-SQL Validation vs. Database Constraints

Both layers serve distinct purposes.

### 11.1. Validation at API/Domain Layer

Example:

```java
if (request.amount() == null) {
    throw new ValidationException("amount is required");
}

if (request.amount().signum() < 0) {
    throw new ValidationException("amount must not be negative");
}
```

Advantages:

- Early feedback with clear user messages.
- Avoids unnecessary database round trips.
- Can evaluate rules tied to request context.

### 11.2. Database Constraints

```sql
amount NUMERIC(12,2) NOT NULL
    CHECK (amount >= 0)
```

Advantages:

- Protects all write paths, including batch jobs and other services.
- Prevents race conditions on rules like unique/FK.
- Keeps data valid even when the application has a bug.

### 11.3. Never Rely on a Pre-Insert SELECT Check

Unsafe:

```sql
SELECT 1
FROM app_error_lab_customers
WHERE email = 'new@example.test';

-- If not found, INSERT.
```

Two transactions can both see nothing. The `UNIQUE` constraint arbitrates the race.

When creating or fetching by a unique key, consider:

```sql
INSERT INTO app_error_lab_customers (customer_id, email)
VALUES (10, 'new@example.test')
ON CONFLICT (email) DO NOTHING
RETURNING customer_id;
```

If no row returns, the application can query the existing record or return a conflict per business logic.

### 11.4. Never Swallow Constraint Violations

Bad pattern:

```java
try {
    repository.insert(order);
} catch (SQLException ignored) {
    // Continue as if insert succeeded.
}
```

This causes application and database state to diverge. Handle only errors with explicit semantics (e.g., an idempotency-key duplicate); propagate or map all others properly.

## 12. Failed Transactions: Why Must You Roll Back?

In PostgreSQL, a failed statement inside a transaction block puts the transaction into an aborted state.

Example:

```sql
BEGIN;

INSERT INTO app_error_lab_orders
    (order_id, customer_id, amount, status)
VALUES
    (3001, 1, -5, 'PENDING');
-- CHECK violation.

SELECT * FROM app_error_lab_orders;
-- 25P02: transaction is in aborted state.

ROLLBACK;
```

### 12.1. Roll Back the Whole Transaction

When an error prevents an all-or-nothing unit from proceeding:

```java
try {
    connection.setAutoCommit(false);

    // Multiple SQL statements.

    connection.commit();
} catch (SQLException exception) {
    try {
        connection.rollback();
    } catch (SQLException rollbackException) {
        exception.addSuppressed(rollbackException);
    }
    throw exception;
}
```

Never call `commit()` inside a `catch` block merely to "clean up the connection."

### 12.2. Rollback Does Not Undo External Side Effects

If the application also performed actions outside the DB during the transaction:

- Sending emails.
- Calling payment APIs.
- Uploading files to object storage.
- Publishing messages directly.

an SQL rollback does not recall external actions. Use outboxes, sagas, or compensating actions.

## 13. Savepoints: Handling Row Errors Without Losing the Transaction

Sometimes you import 1,000 rows and want to reject a few invalid rows while keeping the rest. In PostgreSQL, after a statement error, rolling back to a savepoint clears the aborted state for subsequent steps.

### 13.1. Illustrative SQL

```sql
BEGIN;

SAVEPOINT before_order;

INSERT INTO app_error_lab_orders
    (order_id, customer_id, amount, status)
VALUES
    (4001, 1, -10, 'PENDING');
-- CHECK violation.

ROLLBACK TO SAVEPOINT before_order;

INSERT INTO app_error_lab_orders
    (order_id, customer_id, amount, status)
VALUES
    (4002, 1, 50, 'PENDING');

COMMIT;
```

### 13.2. Savepoints in JDBC

```java
connection.setAutoCommit(false);

try {
    Savepoint savepoint = connection.setSavepoint("before_row");

    try {
        insertOneRow(connection, row);
    } catch (SQLException exception) {
        connection.rollback(savepoint);

        if (isExpectedRowLevelError(exception)) {
            recordRejectedRow(row, exception.getSQLState());
        } else {
            throw exception;
        }
    }

    connection.commit();
} catch (SQLException exception) {
    connection.rollback();
    throw exception;
}
```

This is a skeleton; ensure the savepoint is created before the fallible operation and handle savepoint rollback/release failures appropriately.

### 13.3. Not All Errors Should Continue

Savepoints fit **per-row** data/constraint errors in imports. Never continue normally when:

- The connection dropped.
- The transaction hit a deadlock/serialization failure.
- Schema/query bugs fail every row.
- System or permission errors occur.

On connection failures, you cannot rely on savepoints working over a broken connection.

### 13.4. Savepoints Have Overhead

Creating a savepoint per row across millions of rows adds overhead. Batch into chunks, isolate failing chunks, or load into a staging table and validate set-based.

## 14. Concurrency Errors: Lost Updates

A classic mistake is updating inventory by reading then writing:

```java
int stock = readStock(productId);
if (stock > 0) {
    writeStock(productId, stock - 1);
}
```

Under concurrent requests, both can read the same stale value.

### 14.1. Race Condition Diagram

```text
Time       Transaction A         Transaction B
----       --------------         --------------
t1         SELECT stock = 1
t2                                SELECT stock = 1
t3         UPDATE stock = 0
t4                                UPDATE stock = 0
t5         COMMIT
t6                                COMMIT
```

Both transactions believe they deducted one unit, while final stock dropped only once.

### 14.2. Atomic Update

When the rule is simply "decrement by one if in stock," write one statement:

```sql
UPDATE inventory
SET stock = stock - 1
WHERE product_id = ?
  AND stock > 0
RETURNING stock;
```

The application inspects the returned row count:

- 1 row: deduction succeeded.
- 0 rows: product missing or out of stock (may query/check to distinguish if needed).

This is far safer than two unlocked read-then-write statements.

### 14.3. Constraint Protecting the Invariant

```sql
ALTER TABLE inventory
ADD CONSTRAINT ck_inventory_stock_nonnegative
CHECK (stock >= 0);
```

The constraint serves as the final safety net, while `UPDATE ... WHERE stock > 0` expresses safe concurrent logic.

## 15. Optimistic Locking with a Version Column

When multiple users can edit the same record, use **optimistic concurrency control**: read the current version and update only if the version still matches.

### 15.1. Versioned Table

```sql
CREATE TABLE app_error_lab_profile (
    profile_id BIGINT PRIMARY KEY,
    display_name TEXT NOT NULL,
    version_no INTEGER NOT NULL DEFAULT 0
);

INSERT INTO app_error_lab_profile
    (profile_id, display_name, version_no)
VALUES (1, 'An', 0)
ON CONFLICT (profile_id) DO NOTHING;
```

### 15.2. Version-Guarded Update

```sql
UPDATE app_error_lab_profile
SET display_name = 'An Nguyen',
    version_no = version_no + 1
WHERE profile_id = 1
  AND version_no = 0;
```

If 1 row updates, the write succeeded. If `row count = 0`:

- Either the record does not exist, or
- Another writer already bumped the version.

The application can query to distinguish the two cases or return a conflict per API contract.

### 15.3. JDBC

```java
String sql = """
    UPDATE app_error_lab_profile
    SET display_name = ?, version_no = version_no + 1
    WHERE profile_id = ? AND version_no = ?
    """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, newName);
    statement.setLong(2, profileId);
    statement.setInt(3, expectedVersion);

    int updated = statement.executeUpdate();
    if (updated == 0) {
        throw new OptimisticLockException(
            "Profile was changed or no longer exists"
        );
    }
}
```

### 15.4. Why Not Auto-Retry Optimistic Conflicts?

If the version changed, the request's input was based on stale state. Automatically re-running the `UPDATE` with the newer version would silently overwrite someone else's edit. Normally return a conflict so the client reloads data or applies domain-level merging.

Optimistic locking shines when conflicts are rare and holding DB locks during user edits is undesirable.

## 16. Pessimistic Locking: `SELECT ... FOR UPDATE`

When a record must be locked before reading and updating inside one transaction, PostgreSQL supports:

```sql
BEGIN;

SELECT stock
FROM inventory
WHERE product_id = 10
FOR UPDATE;

-- Validate and update in the same transaction.

UPDATE inventory
SET stock = stock - 1
WHERE product_id = 10;

COMMIT;
```

### 16.1. How Long Are Locks Held?

Standard row locks remain held until the transaction ends (`COMMIT`/`ROLLBACK`). Therefore avoid:

```text
BEGIN
SELECT ... FOR UPDATE
wait 30 seconds for user confirmation
UPDATE
COMMIT
```

Long-held transactions block competing requests, cause deadlocks, and degrade throughput.

### 16.2. `NOWAIT`

```sql
SELECT *
FROM inventory
WHERE product_id = 10
FOR UPDATE NOWAIT;
```

If the lock is not immediately available, PostgreSQL returns `55P03`. The application can return "currently being processed, try again later" or an appropriate conflict.

### 16.3. `SKIP LOCKED`

```sql
SELECT job_id
FROM job_queue
WHERE status = 'READY'
ORDER BY job_id
FOR UPDATE SKIP LOCKED
LIMIT 10;
```

Workers skip rows currently locked by other workers. This pattern suits multi-worker job queues, provided status updates and commits happen quickly.

`SKIP LOCKED` **does not guarantee strict completion order** and is unsuitable for every business query because it skips locked items and picks later ones.

## 17. Deadlocks and Reducing Deadlock Risk

Deadlocks occur when transactions hold resources needed by each other in a cycle.

### 17.1. Two-Row Example

```text
A: locks row 1
B: locks row 2
A: waits for row 2
B: waits for row 1
```

The database detects the wait cycle and aborts one transaction rather than waiting forever.

### 17.2. Lock in a Consistent Order

When multiple transactions must lock two accounts, always lock in ascending `account_id` order:

```sql
SELECT *
FROM accounts
WHERE account_id IN (10, 20)
ORDER BY account_id
FOR UPDATE;
```

All other operations must obey the same lock ordering. This reduces opposite-order locking races.

### 17.3. Keep Transactions Short

- Never call HTTP/email while holding row locks.
- Never wait for user input.
- Lock only required rows.
- Index locking predicates properly to avoid excessive scans/locks.
- Choose isolation levels matching actual needs.

### 17.4. Retrying Deadlocks

`40P01` generally allows retrying the **entire transaction** with bounded attempts and backoff. Never retry just the final statement because earlier decisions may have relied on changed state.

## 18. Isolation Levels and Serialization Failures

JDBC defines standard isolation levels:

| JDBC | Meaning |
|---|---|
| `TRANSACTION_READ_UNCOMMITTED` | Reads uncommitted data per SQL standard; PostgreSQL maps this to `READ COMMITTED` |
| `TRANSACTION_READ_COMMITTED` | Each statement reads a fresh snapshot at statement start in PostgreSQL |
| `TRANSACTION_REPEATABLE_READ` | Consistent transaction snapshot; PostgreSQL prevents several anomalies though write skew can still occur |
| `TRANSACTION_SERIALIZABLE` | Guarantees results equivalent to serial execution; may abort transactions with `40001` |

### 18.1. Higher Isolation Is Not Always Better

Higher isolation catches more anomalies at the cost of more aborted transactions and retries. Choose based on business invariants:

- Is reading fresh committed state per statement acceptable?
- Must reads share a consistent snapshot?
- Can two transactions write disjoint rows while violating a cross-row rule?
- Must an invariant hold across the entire dataset?

### 18.2. Setting Isolation in JDBC

```java
connection.setTransactionIsolation(
    Connection.TRANSACTION_SERIALIZABLE
);
connection.setAutoCommit(false);

try {
    performBusinessTransaction(connection);
    connection.commit();
} catch (SQLException exception) {
    connection.rollback();
    throw exception;
}
```

Changing isolation on a pooled connection mutates connection state; ensure the pool/framework resets it. In PostgreSQL, you can also run `SET TRANSACTION ISOLATION LEVEL ...` before the first query in a transaction.

### 18.3. Serialization Failures Must Retry from the Beginning

A serializable transaction:

```text
BEGIN
READ A
READ B
UPDATE A
COMMIT → 40001
```

must restart the entire workflow on a fresh snapshot, never simply call `commit()` again.

## 19. Retry Rules: Which Errors Are Retryable?

Retrying is a **business semantics decision**, not merely checking if an exception looks transient.

### 19.1. General Reference Matrix

| Category/Code | Usually auto-retry? | Handling |
|---|---|---|
| `22` — data exception | No | Return validation error; fix data |
| `23` — constraint violation | Usually no | Distinguish duplicate/FK/check; handle in business logic |
| `08` — connection exception before sending command | Possibly | Borrow fresh connection, retry idempotent op |
| `08` — connection lost during execute/commit | Not blindly | Reconcile outcome; use idempotency/reconciliation |
| `40001` | Usually yes, bounded | Roll back and retry entire transaction |
| `40P01` | Usually yes, bounded | Roll back and retry entire transaction |
| `55P03` | Policy-dependent | Return conflict or brief wait/retry |
| `57014` | Usually no by default | Identify timeout/cancel; fix query or respond |
| `25P02` | No | Roll back transaction or to savepoint |
| Syntax/schema error `42` | No | Fix SQL/deployment/schema |

This reference matrix targets PostgreSQL/JDBC; other DBMSs and drivers may differ.

### 19.2. Backoff and Jitter

When retrying deadlocks or serialization failures, avoid hundreds of requests retrying at the exact same instant:

```text
Attempt 1: wait ~50 ms + jitter
Attempt 2: wait ~100 ms + jitter
Attempt 3: wait ~200 ms + jitter
Then stop and return error
```

Numbers are illustrative only. Tune for your latency/SLAs and load limits. Jitter desynchronizes concurrent retries.

### 19.3. Enforce Retry Limits

Never retry indefinitely. Enforce:

- Maximum attempt count.
- Total deadline.
- Backoff with jitter.
- Retry count metrics.
- `SQLState` root-cause logging.
- Circuit breakers if the database is overloaded.

Retries add database load; an outage worsens if every request retries relentlessly.

## 20. Connection Loss During Commit: Indeterminate Outcome

This is the trickiest scenario:

```text
Application             Database
-----------             --------
INSERT order
                        INSERT succeeded
COMMIT ---------------->
                        COMMIT succeeded
<----- response dropped
Socket timeout
```

The application gets an exception and does not know whether commit succeeded. Retrying a non-idempotent `INSERT` can create two orders.

### 20.1. Never Infer Rollback from Connection Exceptions

A dropped connection does not prove the transaction rolled back. The server may have committed right before the reply dropped.

### 20.2. Idempotency Keys

An order-creation request carries a unique `request_id`:

```sql
CREATE TABLE app_error_lab_requests (
    request_id UUID PRIMARY KEY,
    order_id BIGINT NOT NULL UNIQUE,
    result_status TEXT NOT NULL
);
```

Inside the same transaction, write both the idempotency key and the business record:

```sql
BEGIN;

INSERT INTO app_error_lab_requests
    (request_id, order_id, result_status)
VALUES
    ('550e8400-e29b-41d4-a716-446655440001',
     5001, 'CREATED');

INSERT INTO app_error_lab_orders
    (order_id, customer_id, amount, status)
VALUES
    (5001, 1, 100, 'PENDING');

COMMIT;
```

If the client receives no reply, it resends **the exact same `request_id`**. The application queries the request table to check whether the outcome already committed.

### 20.3. Never Enforce Idempotency Only in Java

For concurrency safety, the key must be backed by a database `PRIMARY KEY`/`UNIQUE` constraint. Checking "have I seen this request ID?" in a `SELECT` before `INSERT` without a unique constraint still allows concurrent duplicates.

### 20.4. Idempotency Does Not Automatically Cover All Side Effects

If the transaction wrote the order and outbox while email was sent outside the transaction, retries must ensure email is not sent twice. Typically use outbox + idempotent consumers or per-side-effect deduplication keys.

## 21. Full-Transaction Retry in Java

A PostgreSQL skeleton:

```java
import java.sql.Connection;
import java.sql.SQLException;
import java.util.concurrent.ThreadLocalRandom;

public final class TransactionRunner {
    private final javax.sql.DataSource dataSource;

    public TransactionRunner(javax.sql.DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public <T> T runWithRetry(SqlWork<T> work) throws SQLException {
        int maxAttempts = 3;

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try (Connection connection = dataSource.getConnection()) {
                connection.setAutoCommit(false);
                connection.setTransactionIsolation(
                    Connection.TRANSACTION_READ_COMMITTED
                );

                try {
                    T result = work.execute(connection);
                    connection.commit();
                    return result;
                } catch (SQLException failure) {
                    try {
                        connection.rollback();
                    } catch (SQLException rollbackFailure) {
                        failure.addSuppressed(rollbackFailure);
                    }

                    if (!isRetryableTransactionConflict(failure)
                            || attempt == maxAttempts) {
                        throw failure;
                    }
                }
            }

            sleepWithBackoff(attempt);
        }

        throw new SQLException("Transaction retry exhausted");
    }

    private static boolean isRetryableTransactionConflict(
            SQLException exception) {
        String state = exception.getSQLState();
        return "40001".equals(state) || "40P01".equals(state);
    }

    private static void sleepWithBackoff(int attempt) throws SQLException {
        long baseMillis = 50L * (1L << (attempt - 1));
        long jitter = ThreadLocalRandom.current()
            .nextLong(0, Math.max(1, baseMillis / 2));

        try {
            Thread.sleep(baseMillis + jitter);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new SQLException("Retry interrupted", interrupted);
        }
    }

    @FunctionalInterface
    public interface SqlWork<T> {
        T execute(Connection connection) throws SQLException;
    }
}
```

This skeleton demonstrates **retrying transaction conflicts**:

- Each attempt borrows a fresh connection.
- Each attempt re-runs the entire `work`.
- Retries only `40001`/`40P01`.
- Rolls back before retrying.
- Enforces attempt caps and backoff.

### 21.1. Important Limitations of the Skeleton

Do not use this to retry arbitrary connection errors. If `commit()` throws a connection exception, transaction status is unknown and needs idempotency/reconciliation. Also:

- `work` must not send emails or call payments as non-idempotent side effects.
- Never swallow internal exceptions and return fake success.
- Enforce total deadlines and pool/statement timeouts.
- When rollback fails, let the pool/driver evict the untrusted connection.

## 22. Statement Retry vs. Transaction Retry

Suppose:

```sql
BEGIN;
SELECT balance FROM accounts WHERE id = 1;
UPDATE accounts SET balance = balance - 10 WHERE id = 1;
INSERT INTO audit_log (...);
COMMIT;
```

If commit returns `40001`, do not re-run only `COMMIT` or `UPDATE`. Prior decisions depending on `balance` must be recomputed on a fresh snapshot.

```text
Wrong:
  retry last statement

Right:
  roll back old transaction
  open new transaction
  re-read data
  recompute decisions
  run all writes
  commit
```

## 23. Distinguishing Concurrency Errors from Constraint Errors

A request inserting an existing email receives `23505`. Causes could be:

- The email already existed prior to the request.
- Two requests tried to register simultaneously.

In both cases the database raises a **constraint violation**, not `40001`.

Likewise, an `UPDATE` can return `23514` for a negative value; not every concurrency-affected transaction produces a class `40` `SQLState`.

### 23.1. What Does Each Code Reflect?

| Scenario | Common SQLState | Primary classification |
|---|---|---|
| Two requests insert the same unique key | `23505` | Constraint conflict |
| Two transactions deadlock | `40P01` | Transaction rollback |
| Serializable transaction cannot commit | `40001` | Transaction rollback |
| `SELECT ... FOR UPDATE NOWAIT` fails to lock | `55P03` | Lock/resource conflict |
| `UPDATE ... WHERE version_no=?` updates 0 rows | No SQL exception | Application-level optimistic conflict |

You cannot pick an error code simply from "contention happened"; inspect how the database actually reports the event.

## 24. Batch Imports and Isolating Failing Rows

Suppose an import of 1,000 orders has:

- 970 valid rows.
- 20 rows with malformed amounts.
- 5 rows with missing customers.
- 5 rows with duplicate order IDs.

A solid design reports outcomes **per row**, not merely "batch failed."

### 24.1. Staging Table

```sql
CREATE TABLE app_order_import_stage (
    batch_id UUID NOT NULL,
    row_no INTEGER NOT NULL,
    raw_order_id TEXT,
    raw_customer_id TEXT,
    raw_amount TEXT,
    raw_status TEXT,
    PRIMARY KEY (batch_id, row_no)
);
```

Load raw text first, then validate and cast in a traceable pipeline. You can record:

```text
row_no | status       | reason
-------+--------------+------------------------
12     | INVALID      | AMOUNT_NOT_NUMERIC
18     | INVALID      | CUSTOMER_NOT_FOUND
27     | INVALID      | DUPLICATE_ORDER_ID
```

### 24.2. Why Is Staging Helpful?

- Preserves raw inputs for investigation.
- Prevents one bad row from aborting parsing before identifying all bad rows.
- Allows set-based SQL duplicate detection inside the batch.
- Separates data-validation errors from target-table constraint errors.
- Enables deterministic batch reruns per policy.

### 24.3. Never Turn Infrastructure Failures Into Row Errors

If the database disconnects mid-import, that is an infrastructure failure—not 1,000 bad data rows. Never mark every row `INVALID` simply because the batch could not proceed.

## 25. JDBC Batches and Transactions

Example:

```java
String sql = """
    INSERT INTO app_error_lab_orders
        (order_id, customer_id, amount, status)
    VALUES (?, ?, ?, ?)
    """;

connection.setAutoCommit(false);

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    for (OrderRow row : rows) {
        statement.setLong(1, row.orderId());
        statement.setLong(2, row.customerId());
        statement.setBigDecimal(3, row.amount());
        statement.setString(4, row.status());
        statement.addBatch();
    }

    int[] counts = statement.executeBatch();
    connection.commit();
} catch (BatchUpdateException exception) {
    connection.rollback();
    throw exception;
} catch (SQLException exception) {
    connection.rollback();
    throw exception;
}
```

### 25.1. BatchUpdateException Does Not Mean Prior Rows Committed

Inside an explicit transaction, an error can abort the transaction. Even if the driver reports update counts for earlier items, rolling back the whole transaction undoes them.

### 25.2. When You Want Valid Rows to Proceed

You can:

- Pre-validate and batch only valid rows.
- Split into smaller chunks.
- Use savepoints per group.
- Use a staging table and `INSERT ... SELECT` after validation.

Never assume a driver always stops at the first failing row or always continues the entire batch; exact behavior depends on the driver.

## 26. Mapping Database Errors to Domain/API Errors

Controllers should never catch raw `SQLException` and parse message text. The repository/service layer should translate to meaningful domain errors.

Example:

```java
sealed class AppDatabaseException extends RuntimeException
    permits InvalidDataException,
            ConstraintConflictException,
            DatabaseUnavailableException,
            ConcurrentUpdateException {

    AppDatabaseException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class InvalidDataException extends AppDatabaseException {
    InvalidDataException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class ConstraintConflictException extends AppDatabaseException {
    ConstraintConflictException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class DatabaseUnavailableException extends AppDatabaseException {
    DatabaseUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class ConcurrentUpdateException extends AppDatabaseException {
    ConcurrentUpdateException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

This is an illustrative hierarchy; checked exceptions, result records, or existing framework hierarchies work just as well.

### 26.1. SQLState Mapper

```java
static RuntimeException toDomainException(SQLException exception) {
    String state = exception.getSQLState();

    if (state == null) {
        return new DatabaseUnavailableException(
            "Database operation failed",
            exception
        );
    }

    if (state.startsWith("22")) {
        return new InvalidDataException(
            "A value could not be stored",
            exception
        );
    }

    if (state.startsWith("23")) {
        return new ConstraintConflictException(
            "The operation conflicts with a data constraint",
            exception
        );
    }

    if ("40001".equals(state) || "40P01".equals(state)) {
        return new ConcurrentUpdateException(
            "The transaction conflicted with another transaction",
            exception
        );
    }

    if (state.startsWith("08")) {
        return new DatabaseUnavailableException(
            "Database connection failed",
            exception
        );
    }

    return new RuntimeException("Database operation failed", exception);
}
```

Do not lump every class `40` code into one domain error if specific codes carry different semantics. Similarly, a null `SQLState` does not prove the database is down; the driver may simply omit `SQLState` or the error occurred elsewhere.

### 26.2. HTTP Mapping Is an API Decision

A REST API might consider:

| Domain error | Common HTTP status | Notes |
|---|---|---|
| Invalid input | `400` or `422` | Per API contract |
| Unique/business conflict | `409` | May include specific error code |
| Optimistic version conflict | `409` | Client reloads/merges |
| Database temporarily unavailable | `503` | Optionally include `Retry-After` |
| Timeout | `504` or internal error per architecture | Depends on gateway topology |
| Unclassified system error | `500` | Never expose internal SQL |

Never return raw PostgreSQL messages, SQL statements, schema names, or stack traces to clients. Log details internally under access control; send clients stable error codes and safe messages.

## 27. Distinguishing Data Errors from Business Errors

Not every unwanted value is an SQL exception.

Example:

```text
amount = -10.00
```

may be:

- Invalid input per contract → validation error.
- Valid negative amount for a refund → a different domain operation.
- Rejected by `CHECK` in DB → constraint violation.

Similarly:

```text
customer_id = 999
```

could mean a malformed ID, non-existent customer, deleted customer, or a customer the user lacks permission to view.

### 27.1. Business Errors Should Not Be Inferred Solely from SQLState

`23503` indicates an FK failure, not whether to tell the caller "customer not found," "entity deleted," or "unauthorized." Services need business context while avoiding sensitive leaks.

### 27.2. Prevent Unauthorized Existence Probing

If an API returns overly detailed FK/unique messages, attackers can enumerate emails, accounts, or IDs. Many systems intentionally return generic client messages while logging specifics internally.

## 28. Observability: Logs, Metrics, and Correlation

When classifying errors, the goal is not only catching exceptions, but answering:

- What failed?
- In which operation?
- For which request/batch?
- Is the rate rising or falling?
- Is it isolated to one DB instance or constraint?
- Did retries succeed?

### 28.1. Suggested Log Fields

```text
timestamp
service
operation
request_id / correlation_id
transaction_attempt
sql_state
vendor_code
exception_class
constraint_name (if present and safe)
database_name/instance alias (no credentials)
duration_ms
retry_count
```

Never log raw passwords, access tokens, full payment payloads, unnecessary PII, or sensitive SQL parameters.

### 28.2. Metrics

Track counts by class/code:

```text
db_errors_total{class="22"}
db_errors_total{class="23"}
db_errors_total{class="08"}
db_errors_total{class="40"}
db_transaction_retries_total{reason="40001"}
db_transaction_retries_total{reason="40P01"}
db_connection_acquire_timeout_total
db_statement_timeout_total
```

Never place unbounded values such as emails, SQL text, or customer IDs into metric labels—that causes label cardinality explosion and leaks data.

### 28.3. Distinguish Root Errors from Rollback Errors

If the initial query raised `23505` and the subsequent `rollback()` also failed because the connection dropped, preserve both:

- Root exception: why the transaction failed.
- Suppressed/rollback exception: cleanup also failed.

Never overwrite the root cause with a cleanup failure.

## 29. Layered Timeouts

Different timeouts protect different resources.

| Timeout | Location | Meaning |
|---|---|---|
| Pool acquire timeout | Connection pool | Waited too long for an available connection |
| Connect timeout | JDBC driver/network | Failed to establish connection in time |
| Socket/read timeout | Driver/network | Network data failed to arrive in time |
| JDBC query timeout | `Statement.setQueryTimeout` | Driver requests query cancel after limit |
| PostgreSQL `statement_timeout` | Server | Cancels statement exceeding limit |
| PostgreSQL `lock_timeout` | Server | Cancels statement waiting too long for lock |
| Transaction timeout (if supported) | Transaction manager/DB | Caps long-running transactions |

### 29.1. `setQueryTimeout`

```java
try (PreparedStatement statement =
        connection.prepareStatement("SELECT ...")) {
    statement.setQueryTimeout(5); // seconds per JDBC API
    try (ResultSet result = statement.executeQuery()) {
        // Read results.
    }
}
```

Drivers implement timeouts in engine-specific ways. Never conflate query timeout with connection timeout.

### 29.2. PostgreSQL `statement_timeout` and `lock_timeout`

```sql
SET LOCAL statement_timeout = '5s';
SET LOCAL lock_timeout = '500ms';
```

`SET LOCAL` applies to the current transaction only. `statement_timeout` caps statement runtime; `lock_timeout` caps lock waiting. Keeping `lock_timeout` smaller than `statement_timeout` surfaces lock contention before the overall statement times out.

Never set timeouts so low that legitimate queries constantly abort, nor leave them infinite without operational justification.

## 30. Error-Handling Flow Inside a Repository

A clean JDBC flow follows:

```text
1. Receive validated data
2. Acquire connection
3. Open transaction
4. Execute SQL
5. On success: commit
6. On failure:
     ├─ read SQLState/exception chain
     ├─ roll back if transaction can still roll back
     ├─ close resources
     ├─ classify domain error
     └─ retry only when policy permits
7. Emit masked logs/metrics
8. Return stable response
```

### 30.1. Helper That Preserves the Root Exception

```java
static void rollbackQuietly(
        Connection connection,
        SQLException original) {
    try {
        connection.rollback();
    } catch (SQLException rollbackFailure) {
        original.addSuppressed(rollbackFailure);
    }
}
```

`rollbackQuietly` here does not mean ignoring cleanup errors; it preserves rollback errors inside `getSuppressed()`.

### 30.2. Never Catch `Exception` and Continue

Dangerous pattern:

```java
try {
    repository.save(order);
} catch (Exception ignored) {
}

return "success";
```

This turns data, constraint, connection, and concurrency errors into fake successes. Catch exceptions only when performing explicit recovery; otherwise propagate to the responsible layer.

## 31. Integrated Scenarios

### 31.1. Request with Malformed Amount

```text
Input amount = "abc"
       ↓
BigDecimal parse fails
       ↓
Validation error
       ↓
No transaction opened / no SQL sent
```

If malformed input still reaches the DB via another path, PostgreSQL returns `22P02`.

### 31.2. Two Requests Registering the Same Email

```text
Request A ─┐
           ├── UNIQUE(email) in DB
Request B ─┘

One request succeeds
One request gets 23505
```

The service maps `23505` to duplicate/conflict per API contract. Never blindly retry the same email.

### 31.3. Workers Claiming Jobs

```sql
BEGIN;

SELECT job_id
FROM job_queue
WHERE status = 'READY'
ORDER BY job_id
FOR UPDATE SKIP LOCKED
LIMIT 1;

UPDATE job_queue
SET status = 'PROCESSING'
WHERE job_id = ?;

COMMIT;
```

Other workers skip locked rows and claim different jobs. After commit, the worker processes non-DB work and records results via idempotency or explicit state transitions.

### 31.4. Connection Drop While Committing an Order

```text
Client sends request_id
       ↓
DB transaction writes request_id + order
       ↓
COMMIT response lost
       ↓
Client resends same request_id
       ↓
Service looks up outcome or hits duplicate key
       ↓
No second order is created
```

This is why idempotency keys and unique constraints exist—not retrying every `SQLException`.

## 32. Common Mistakes

| Mistake | Consequence | Right approach |
|---|---|---|
| Catching all `SQLException`s as "bad input" | Masks connection and concurrency failures | Classify by `SQLState` |
| Classifying by message string | Fragile across languages/drivers/versions | `SQLState` + exception chain |
| Confusing `22` with `23` | Unclear whether cast or constraint failed | Inspect specific class/code |
| Treating `23505` as a format error | Mishandles duplicates/races | Check unique constraints |
| Retrying `23505` infinitely | Same data keeps failing | Return conflict or idempotency lookup |
| Retrying `40001` on last statement only | Decisions used stale snapshot | Retry entire transaction |
| Blindly retrying commit connection errors | Can duplicate records | Reconcile outcome + idempotency |
| Treating rollback error as root cause | Loses original error | Keep as suppressed exception |
| Continuing PostgreSQL transaction after SQL error | `25P02` | Roll back or roll back to savepoint |
| Catching constraint error and assuming success | App and DB diverge | Handle duplicates only with explicit semantics |
| `SELECT` uniqueness check before `INSERT` | Race condition | `UNIQUE` constraint / `ON CONFLICT` |
| Unlocked read-then-write inventory update | Lost update | Atomic `UPDATE`/locking/versioning |
| Auto-retrying optimistic conflicts with new version | Overwrites other user's edits | Return conflict / merge |
| Holding row locks during HTTP calls | Deadlocks / long waits | Short transactions |
| Inconsistent lock ordering | Increases deadlocks | Lock in deterministic order |
| Using `SKIP LOCKED` without job state management | Jobs dropped or re-queued | State machine, leases, retries |
| Using savepoints on connection errors | Connection is already dead | Reconnect and reconcile outcome |
| Assuming batch partial counts committed | Inconsistent data | Check transactions and rollbacks |
| Infinite retries | Database overload storm | Bounded retries + backoff + jitter |
| Logging raw SQL and all parameters | Leaks PII/secrets | Masking, `SQLState`, correlation ID |
| Returning raw DB messages to API callers | Leaks schema/internals | Safe domain errors |

## 33. Self-Practice Exercises

Exercises use PostgreSQL, JDBC, and the `app_error_lab_*` tables from Section 3. For operations that mutate data, use a test database and proper transaction rollbacks.

### Exercise 1 — Classify SQLState

Identify the category for each code:

```text
22P02
23505
08006
40001
40P01
25P02
55P03
57014
```

### Exercise 2 — Data or Constraint?

Classify:

1. `'twelve'` written to `NUMERIC`.
2. `-10` written to a column with `CHECK (amount >= 0)`.
3. `NULL` written to `NOT NULL`.
4. An oversized number written to `NUMERIC(12,2)`.

### Exercise 3 — Unique Race

Two requests simultaneously register `email='a@example.test'`. Why is a prior `SELECT` check before `INSERT` insufficient? Which database mechanism provides the final guard?

### Exercise 4 — Foreign Key

Writing `customer_id=999999` when no such customer exists. What is the typical PostgreSQL `SQLState`? Is this a data syntax error?

### Exercise 5 — Check Constraint

Write an `INSERT` producing `23514` on the lab table. Explain why the value is still a valid numeric.

### Exercise 6 — SQLState in JDBC

Write Java code to extract `getSQLState()`, its first two characters, and `getErrorCode()` from an `SQLException`.

### Exercise 7 — Never Classify by Message

List at least three reasons why `getMessage().contains("duplicate")` is unreliable for detecting unique violations.

### Exercise 8 — Exception Chain

Write a loop walking `SQLException.getNextException()` and list what fields should be logged.

### Exercise 9 — Connection Exceptions

Distinguish:

1. Failing to borrow a connection from the pool.
2. Failing to connect to the database.
3. Losing the socket while reading a `ResultSet`.
4. Losing the reply right after `COMMIT`.

Which scenario has an indeterminate outcome?

### Exercise 10 — Aborted Transaction

In PostgreSQL, a statement inside `BEGIN` fails a `CHECK` constraint. Why does the next `SELECT` report `25P02`? How do you recover?

### Exercise 11 — Savepoints

Write SQL creating a savepoint, attempting a negative amount insert, rolling back to the savepoint, then inserting a valid row and committing.

### Exercise 12 — Retries

Which of these are usually considered for full-transaction retries: `22P02`, `23505`, `40001`, `40P01`, `08006`?

### Exercise 13 — Lost Update

Two transactions both read `stock = 1` and both write `stock = 0`. Explain the bug and write an atomic `UPDATE` that deducts only when `stock > 0`.

### Exercise 14 — Optimistic Locking

Write `UPDATE ... WHERE version_no=?` and show how conflicts are detected via update count.

### Exercise 15 — Pessimistic Locking

Write `SELECT ... FOR UPDATE` and explain why transactions must not be held open during HTTP calls.

### Exercise 16 — Deadlocks

Describe a deadlock where two transactions lock two rows in opposite order. State how to reduce risk and the PostgreSQL `SQLState`.

### Exercise 17 — Serialization

What does `SQLState` `40001` mean? Why is retrying only the last statement insufficient?

### Exercise 18 — NOWAIT and SKIP LOCKED

Distinguish `FOR UPDATE NOWAIT` from `FOR UPDATE SKIP LOCKED`. When does each fit?

### Exercise 19 — Uncertain Commit Outcome

The application sends `COMMIT` and the network drops before receiving the reply. Why can you not assume the transaction rolled back? Propose an idempotency mechanism.

### Exercise 20 — JDBC Batch

`BatchUpdateException.getUpdateCounts()` has several successful entries. Can you conclude they committed? Why or why not?

### Exercise 21 — Savepoints and Connection Loss

Why can you not run `ROLLBACK TO SAVEPOINT` after the physical connection drops?

### Exercise 22 — Domain Mapping

Propose mappings from `SQLState` classes `22`, `23`, `08`, and `40` to domain/API errors. Why never return raw database messages to clients?

### Exercise 23 — Retry Backoff

Design a max-3-attempt retry for `40001`/`40P01` with backoff and jitter. Explain why infinite retries are dangerous.

### Exercise 24 — Idempotency Key

Design a table holding `request_id UUID PRIMARY KEY` and describe how it handles cases where the client does not know if the prior request committed.

### Exercise 25 — Timeouts

Distinguish pool acquire timeout, connect timeout, statement timeout, and lock timeout. Does `57014` always mean the database lost its connection?

### Exercise 26 — Constraint Errors vs. Optimistic Conflicts

How do `23505` and an update count of `0` in optimistic locking differ? Which case produces no `SQLException`?

### Exercise 27 — Data Imports

A batch has 1,000 rows, including 20 malformed amounts, 5 missing customers, and 5 duplicate IDs. Propose a staging/validation/insert design to report per-row failures.

### Exercise 28 — Safe Logging

Propose log fields and metrics for DB errors. List data that must never appear in logs or metric labels.

<details>
<summary>Answer Key and Solutions</summary>

**Exercise 1:**

| Code | Category |
|---|---|
| `22P02` | Data error |
| `23505` | Unique constraint violation |
| `08006` | Connection failure |
| `40001` | Serialization failure |
| `40P01` | Deadlock |
| `25P02` | Aborted transaction state |
| `55P03` | Lock unavailable |
| `57014` | Query canceled |

**Exercise 2:**

1. `'twelve'` → data exception `22P02`.
2. `-10` → CHECK violation `23514`.
3. `NULL` → NOT NULL violation `23502`.
4. Oversized number → numeric out of range `22003`.

**Exercise 3:** Two requests can simultaneously see that the email does not exist. `UNIQUE(email)` in the database is the final guard. Catch `23505` or use `ON CONFLICT` per semantics.

**Exercise 4:** `23503`, foreign key violation. This is a referential/integrity error, not an SQL syntax error; business cause depends on context.

**Exercise 5:**

```sql
INSERT INTO app_error_lab_orders
    (order_id, customer_id, amount, status)
VALUES (9001, 1, -1, 'PENDING');
```

`-1` is a valid numeric; the `amount >= 0` constraint is violated.

**Exercise 6:**

```java
String state = exception.getSQLState();
String stateClass =
    state != null && state.length() >= 2
        ? state.substring(0, 2)
        : "UNKNOWN";
int vendorCode = exception.getErrorCode();
```

**Exercise 7:** Messages depend on DBMS/driver/version, server locale, and table/constraint names; they are not stable codes. `SQLState` `23505` is much more reliable in PostgreSQL.

**Exercise 8:**

```java
for (SQLException e = exception; e != null; e = e.getNextException()) {
    log(e.getSQLState(), e.getErrorCode(),
        e.getClass().getName());
}
```

Also log operation, correlation ID, duration, and retry count; mask sensitive data.

**Exercise 9:** Pool timeout means failing to borrow a logical connection; connect timeout means failing to open a DB connection; socket loss is losing communication mid-operation; dropped reply after `COMMIT` leaves commit status unknown. The final case clearly has an indeterminate outcome; socket loss during execution may also need reconciliation depending on timing.

**Exercise 10:** The failed statement aborted the PostgreSQL transaction. Subsequent statements receive `25P02`; run `ROLLBACK` on the full transaction or `ROLLBACK TO SAVEPOINT` created prior to the error.

**Exercise 11:**

```sql
BEGIN;
SAVEPOINT s1;
INSERT INTO app_error_lab_orders
    (order_id, customer_id, amount, status)
VALUES (9002, 1, -5, 'PENDING');
ROLLBACK TO SAVEPOINT s1;
INSERT INTO app_error_lab_orders
    (order_id, customer_id, amount, status)
VALUES (9003, 1, 5, 'PENDING');
COMMIT;
```

**Exercise 12:** `40001` and `40P01` are commonly retried at full-transaction scope. `22P02`/`23505` are not; `08006` must not be retried blindly because outcome may be ambiguous, especially around commit.

**Exercise 13:** Both read stale stock 1 and overwrite each other. Atomic statement:

```sql
UPDATE inventory
SET stock = stock - 1
WHERE product_id = ?
  AND stock > 0
RETURNING stock;
```

Verify a row was returned.

**Exercise 14:**

```sql
UPDATE profile
SET display_name = ?, version_no = version_no + 1
WHERE profile_id = ? AND version_no = ?;
```

`executeUpdate()` returning `0` indicates no row matched—either version changed or ID does not exist.

**Exercise 15:**

```sql
BEGIN;
SELECT stock FROM inventory WHERE product_id = 10 FOR UPDATE;
-- Validate and update in the same transaction.
COMMIT;
```

Holding locks during HTTP calls keeps transactions and row locks open too long, blocking other requests and raising deadlock risk.

**Exercise 16:** A locks row 1 then wants row 2; B locks row 2 then wants row 1. Lock in consistent ID order and keep transactions short. PostgreSQL reports `40P01`.

**Exercise 17:** `40001` is a serialization failure; the entire transaction aborts because snapshot-based decisions cannot serialize. You must re-read data and re-run the entire workflow.

**Exercise 18:** `NOWAIT` fails immediately if the lock is held; `SKIP LOCKED` skips locked rows and grabs available ones, suited for worker queues.

**Exercise 19:** The server may have committed before the reply dropped. Use a request UUID with a unique constraint, writing both the request record and business data in one transaction; on retries with the same key, query the stored outcome instead of creating a second record.

**Exercise 20:** No. Update counts reflect driver-reported execution per batch item, not commit confirmation. The enclosing transaction may roll back completely.

**Exercise 21:** Savepoints live inside the transaction on that connection; once the physical connection drops, the session and transaction are gone, so there is no savepoint left to roll back to.

**Exercise 22:** `22` → validation/data error; `23` → constraint/business conflict; `08` → service unavailable or reconciliation; `40` → transaction retry or concurrency conflict. Never return raw SQL messages because they expose internal schemas and details.

**Exercise 23:** Max 3 attempts, short exponential backoff + jitter; retry the whole transaction. Infinite retries create load storms, spike latency, and prolong outages.

**Exercise 24:**

```sql
CREATE TABLE request_dedup (
    request_id UUID PRIMARY KEY,
    result_payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Write the request ID and business outcome in the same transaction; duplicate retries with the same ID look up or handle the duplicate per contract.

**Exercise 25:** Pool timeout waits for a connection; connect timeout establishes TCP/DB connection; statement timeout caps query runtime; lock timeout caps lock waiting. `57014` is query canceled, which does not prove the connection dropped.

**Exercise 26:** `23505` is a database-thrown constraint exception. An optimistic update count of `0` is a valid SQL execution that matched no row with the expected version; it normally raises no `SQLException`.

**Exercise 27:** Load raw rows into staging with `batch_id`/`row_no`; validate numeric parsing, customer existence, and in-batch duplicates; record per-row reasons; insert only valid rows while keeping `UNIQUE`/`FK`/`CHECK` constraints on the target table to guard against races.

**Exercise 28:** Log `SQLState`, vendor code, operation, correlation ID, duration, attempt, and safe constraint names; track metrics by class/state. Never log passwords, tokens, raw PII, full payloads, or use unbounded emails/IDs as metric labels.

</details>

## 34. Checklist for Handling an SQLException

When catching an `SQLException`, walk through these steps:

1. **Identify phase:** connection borrow, execute, result read, commit, or rollback?
2. **Read `SQLState` and exception chain:** do not read only the first message.
3. **Classify:** data (`22`), constraint (`23`), connection (`08`), transaction rollback (`40`), or another group?
4. **Check transaction state:** PostgreSQL may be aborted (`25P02`); roll back completely or to a savepoint?
5. **Determine retryability:** is the error transient? Retry statement or whole transaction? Is commit outcome certain?
6. **Protect correctness:** are unique keys, idempotency, versions, locks, and transactions sufficient?
7. **Map to domain:** return a clear response without leaking DB internals.
8. **Emit logs/metrics:** include correlation ID, `SQLState`, and masked details.
9. **Close resources:** `ResultSet`, `Statement`, `Connection`; never return broken connections to the pool as healthy.
10. **Test concurrency and network faults:** do not test only the happy path.

## 35. Conclusion

Separating data errors, constraint errors, connection errors, and concurrency errors lets applications know **what failed, what state the transaction is in, and whether the next action is safe**.

```text
SQLState 22 → data / type / range
SQLState 23 → integrity / constraint
SQLState 08 → connection
SQLState 40 → transaction conflict / rollback

                    │
                    ▼
          Classify + Context
                    │
         ┌──────────┼───────────┐
         ▼          ▼           ▼
      Reject    Roll back   Reconcile /
      input    / Savepoint  Conditional retry
         │          │           │
         └──────────┼───────────┘
                    ▼
             Domain response
```

Remember four principles:

1. **Data errors differ from constraint errors:** an unparseable string is a data exception; a negative numeric rejected by `CHECK` is an integrity violation.
2. **Connection errors can leave indeterminate outcomes:** losing a reply after commit does not prove rollback; use idempotency keys and reconciliation.
3. **Concurrency errors require explicit strategies:** atomic updates, optimistic versions, row locks, consistent lock ordering, isolation levels, and full-transaction retries where suitable.
4. **Never retry every `SQLException`:** inspect `SQLState`, transaction state, exception chains, and business semantics before acting.

When an application can distinguish **which input needs fixing, which constraint was violated, which connection must be replaced, which transaction must re-run, and which conflict must be returned to the caller**, database error handling becomes predictable, observable, and far safer in production.
