# JDBC Exceptions: SQLIntegrityConstraintViolationException and Data Errors

## Lesson Objectives

When a Java application writes data via JDBC, **a syntactically valid SQL statement** can still be rejected by the database because its contents violate table constraints: duplicate unique key, referencing a nonexistent parent record, leaving a required field empty, or violating a `CHECK`. JDBC expresses several of these errors via `java.sql.SQLIntegrityConstraintViolationException`, belonging to the `SQLException` group that is **not a temporary error that clears by retrying the exact same operation**.

However, an **integrity constraint violation** does not equal every **data error**. Cases such as numeric out-of-range, invalid type conversion, division by zero, or invalid dates may belong to `SQLDataException`. Distinguishing them helps the application choose the right response: fix the input/check for conflict, roll back the transaction, or handle a different operational error.

After this lesson, you will be able to:

1. Understand `SQLIntegrityConstraintViolationException`, its inheritance from `SQLNonTransientException`, and the meaning of **SQLState class `23`** per Java SE 26 Javadoc.
2. Distinguish `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `NOT NULL`, and `CHECK` constraints; understand why the same input can be rejected by the database even after passing API validation.
3. Compare `SQLIntegrityConstraintViolationException` (**class `23`**) with `SQLDataException` (**class `22`**), `SQLTransactionRollbackException` (**class `40`**), and `SQLSyntaxErrorException` (**class `42`**).
4. Use `SQLException.getSQLState()`, `getErrorCode()`, `getNextException()`, and `getCause()` to classify errors safely, including when SQLState is `null` and when a driver does not return the expected subclass.
5. Understand **vendor-specific SQLState/error codes**: codes like `23505`, `23503`, `23502`, and `23514` are PostgreSQL-specific examples, **not** universal codes for every JDBC driver.
6. Design rollback/commit handling, avoiding retrying the exact same statement after a constraint violation; distinguish errors where the **entire transaction** can be retried under defined conditions.
7. Protect personal data when logging SQLExceptions and returning business messages to users; do not parse DB error message strings by keywords.
8. Properly handle `BatchUpdateException`, `getLargeUpdateCounts()`, `Statement.EXECUTE_FAILED` elements, and the `getNextException()` chain.
9. Run a standalone **Java 17+** example testing 29 conditions with a JDBC test double featuring `Connection`, `PreparedStatement`, a transaction mock, constraints, and SQLExceptions with SQLStates.
10. Propose an integration test matrix to run against a **real driver and database**, without confusing what a test double proves with real DBMS behavior.

**Special Note:** This lesson uses only knowledge still valid in current Java SE/JDBC (referencing Java SE 26), without relying on deprecated APIs or historical-only error-handling patterns. Any code snippet that is not standalone or does not use a real database is clearly noted.

## 1. What Happens When the Database Rejects a Data Operation?

Suppose an application saves orders into tables:

```sql
-- Illustrative DDL, adjust for your DBMS.
CREATE TABLE customers (
    id BIGINT PRIMARY KEY
);

CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL,
    units INTEGER NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id),
    CONSTRAINT chk_orders_units CHECK (units > 0)
);
```

The DDL above illustrates common constraints. Constraint/identity/data type syntax or how the DB detects errors can vary across DBMSs.

When running:

```java
try (PreparedStatement ps = connection.prepareStatement(
        "INSERT INTO orders(id, email, customer_id, units) VALUES (?, ?, ?, ?)")) {
    ps.setLong(1, orderId);
    ps.setString(2, email);
    ps.setLong(3, customerId);
    ps.setInt(4, units);
    ps.executeUpdate();
}
```

this is an **integration snippet** requiring a real `connection`, valid data variables, a JDBC driver, and a database. If the email already exists, the customer does not exist, or units fails `CHECK`, the DB can reject the command and the JDBC driver throws an `SQLException`. A driver following JDBC mapping may use `SQLIntegrityConstraintViolationException`.

**Core point:** the SQL syntax can be completely valid; the problem lies in **data integrity in the database**, not the SQL parser.

### 1.1. Constraints Checked by the Database

- **`PRIMARY KEY`:** uniquely identifies a record without duplicates (and cannot be NULL per primary key rules).
- **`UNIQUE`:** declared set of columns must be unique; `NULL` and uniqueness semantics depend on the DBMS/schema.
- **`FOREIGN KEY`:** the referencing key must satisfy relational integrity.
- **`NOT NULL`:** a column must have a non-NULL value.
- **`CHECK`:** the value/row must satisfy a check expression; rules when the expression evaluates to UNKNOWN/NULL depend on SQL semantics.
- **DBMS-specific constraints:** such as exclusion constraints or other database-supported constraints.

Do not assume that checking `email != null` in Java is enough: the database is the **final** point of enforcement for declared constraints. Concurrent requests can pass an application-tier pre-check, yet one of the transactions will still be rejected by a unique constraint.

### 1.2. Do Not Treat Every INSERT Failure as a Constraint Violation

An INSERT statement can fail because of:

- Invalid SQL syntax or nonexistent column name (`SQLSyntaxErrorException` or corresponding vendor code).
- Broken connection (`SQLTransientConnectionException`, `SQLNonTransientConnectionException`, or other errors).
- Data cannot be converted to the SQL type (`SQLDataException`).
- Deadlock/serialization failure (`SQLTransactionRollbackException` or corresponding code).
- Timeout, insufficient privileges, or resource exhaustion.
- Batch failure on an element (`BatchUpdateException`).

You cannot catch every `SQLException` and return “email already exists”. Doing so loses the real error information, hides database incidents, and easily sends users down the wrong handling path.

## 2. Modern JDBC Exception Hierarchy

Java SE 26 Javadoc declares:

```text
java.lang.Exception
└── java.sql.SQLException
    ├── java.sql.SQLNonTransientException
    │   ├── SQLIntegrityConstraintViolationException  <-- constraint error
    │   ├── SQLDataException                          <-- data/conversion error
    │   ├── SQLSyntaxErrorException                   <-- syntax/access rule
    │   └── ... other non-transient subclasses
    ├── java.sql.SQLTransientException
    │   ├── SQLTransactionRollbackException          <-- transaction rollback
    │   └── ... other transient subclasses
    ├── java.sql.BatchUpdateException                 <-- batch error
    ├── java.sql.SQLRecoverableException
    └── java.sql.SQLWarning (warning)
```

The diagram keeps only relevant branches; `...` does not represent code to import or actual class names.

### 2.1. `SQLIntegrityConstraintViolationException`

`SQLIntegrityConstraintViolationException extends SQLNonTransientException`. Javadoc states this subclass is thrown when the SQLState class is `23` **or under vendor-defined conditions**, indicating that an integrity constraint such as foreign key, primary key, or unique key was violated.

Meaning of “non-transient”: **retrying the same operation under the same conditions, without fixing the cause, is expected to fail again**. This is a classification guideline, not a claim that the business situation is unresolvable: a user may change the email, pick a valid customer, or another transaction may change data, but the corrective action must be intentional.

### 2.2. `SQLDataException`

`SQLDataException extends SQLNonTransientException`, associated with SQLState class `22` or vendor conditions. Examples: numeric value out of range, invalid date format, bad type conversion, division by zero, and certain XML/JSON processing errors depending on the DB.

A data error is not necessarily a constraint violation. Some constraints use `CHECK`, whereas numeric overflow can happen **before** the system evaluates constraints, so it typically falls into class `22`.

### 2.3. `SQLTransactionRollbackException`

`SQLTransactionRollbackException extends SQLTransientException`. Javadoc associates it with SQLState class `40` or vendor conditions, such as deadlock/serialization failure. **This is not a reason to automatically retry individual statements**, especially if the entire transaction was rolled back. When policy permits, consider **retrying the entire transaction**, bounded attempts, backoff, and idempotency.

### 2.4. `SQLSyntaxErrorException`

`SQLSyntaxErrorException extends SQLNonTransientException`; SQLState class `42` or vendor conditions. Used when SQL syntax is invalid or access rules are violated. Fix the SQL/schema/permissions; **do not** ask the user to edit a data field as with a unique violation.

### 2.5. Generic `SQLException` Still Matters Greatly

A driver may throw `SQLException` directly or a vendor-specific subclass instead of a specialized JDBC subclass in all cases. Therefore, robust handling needs to inspect all of:

```java
ex.getSQLState();
ex.getErrorCode();
ex.getNextException();
ex.getCause();
```

Do not assume `instanceof SQLIntegrityConstraintViolationException` covers **100%** of constraints across every driver. Also do not assume SQLState is always 5 characters; `getSQLState()` can return `null`.

## 3. SQLState: Classifying by the First Two Characters

`SQLException.getSQLState()` provides a driver-reported code based on SQL standard or X/Open conventions. When a 5-character SQL standard code is present, the **first two characters** denote the error class.

| SQLState Class | Error Group | Commonly Related JDBC Class | General Policy |
| --- | --- | --- | --- |
| **`23`** | Integrity constraint violation | `SQLIntegrityConstraintViolationException` | Identify constraint, fix input/domain state; rollback |
| **`22`** | Data exception | `SQLDataException` | Fix type/value/format or processing rules |
| **`40`** | Transaction rollback | `SQLTransactionRollbackException` | Consider retrying the **entire transaction** when appropriate |
| **`42`** | Syntax error/access rule violation | `SQLSyntaxErrorException` | Fix SQL/schema/permissions |
| **`08`** | Connection exception | Connection exception subclasses depending on case | Diagnose connection, timeout, and transaction state |
| **`0A`** | Feature not supported | `SQLFeatureNotSupportedException` | Driver/DB does not support feature |

This table is for **classification guidance**, not a substitute for vendor contracts. Do not rely solely on the first two characters to guess constraint details. For example, `23` only says “integrity”; distinguishing “duplicate email” from “nonexistent FK” requires a reliable condition code/constraint identifier from the vendor.

### 3.1. SQLState Can Be Null

`getSQLState()` can return `null`; for instance, the constructor `new SQLException("unknown")` initializes SQLState to null. Therefore, the following code is unsafe:

```java
// Wrong if ex.getSQLState() returns null:
if (ex.getSQLState().startsWith("23")) {
    // ...
}
```

Use:

```java
String sqlState = ex.getSQLState();
if (sqlState != null && sqlState.startsWith("23")) {
    // Integrity group; must inspect driver/schema for detailed handling.
}
```

This is an integration snippet. If the driver does not provide an SQLState, still log and handle according to exception type/vendor contract rather than turning it into “validation succeeded”.

### 3.2. SQLState Is Not the Vendor Error Code

`getSQLState()` returns a String code like `23505`. `getErrorCode()` returns a **vendor-specific int**; by default it can be 0 if not supplied. A DB may use a specific errorCode number for duplicate key; **do not** use database A's number to interpret driver B.

The standalone demo later uses a synthetic vendor code `1005` for duplicate key: **1005 is strictly a mock-invented code**, definitely not a PostgreSQL/Oracle/Microsoft SQL Server code.

### 3.3. Do Not Parse `getMessage()` to Identify Error Types

The contents of `getMessage()` may include constraint names, table names, key values, localized text, or formatting changed by the driver. Do not use:

```java
// Anti-pattern: depends on human-readable message, easily changes.
if (ex.getMessage().contains("duplicate key")) { /* ... */ }
```

Instead, use **exception class, SQLState, vendor error code, or structured DB metadata** per driver documentation. If information is insufficient, treat it as a general DB error with tracing and safe logging.

## 4. Common Integrity Violations

### 4.1. Duplicate Unique or Primary Key

Example:

```sql
-- A column may store only one occurrence of each email value in the table.
ALTER TABLE accounts ADD CONSTRAINT uq_accounts_email UNIQUE (email);
```

The DDL is an example and may need adjustment for your schema/DBMS. If two requests save the same email, one operation may be rejected by the database.

**Recommended behavior:**

- If email must genuinely be unique, treat the DB unique constraint as the **final source of guarantee**.
- The application layer can pre-check to help UX, but do not treat it as an atomic uniqueness guarantee.
- When the DB rejects it, return a clear domain error if you are **certain** the violated constraint is the unique email constraint.
- If the same request was resent due to network issues, apply idempotency/business upsert by design rather than assuming a duplicate is a server error.
- On retry, do not blindly repeat the exact same INSERT: if the email still exists, it will fail again.

### 4.2. Invalid Foreign Key

```sql
INSERT INTO orders(id, customer_id) VALUES (10, 999999);
```

If customer 999999 does not exist and the schema has an FK, the database may reject it. The error here can come from a wrong ID sent by the client, concurrently deleted data, or a workflow that did not create the parent before the child.

**Do not:** disable FK constraints in the DB so the INSERT “works”. That destroys data integrity.

**Do:** check authorization and parent existence where appropriate, ensure transaction ordering, and still handle DB races. Do not leak the existence of sensitive IDs to clients when the domain requires access control.

### 4.3. NOT NULL

If a column is required and a request omits the value, the database may reject `NULL`. Distinguish:

- **Java `null`** bound via `setNull` or `setObject`.
- **Empty string `""`**, which may still be a non-NULL value in some DBs.
- **Omitting the column** in INSERT, which may trigger DEFAULT or fail if there is no DEFAULT, depending on schema.
- Application validation must stay consistent with real migrations/schema.

Do not lump every missing/blank case into the same guessed SQL error.

### 4.4. CHECK Constraint

```sql
CONSTRAINT chk_units_positive CHECK (units > 0)
```

A row with `units <= 0` can be rejected. CHECK is a constraint enforced by the DB. In SQL three-valued logic, a CHECK expression evaluating to `UNKNOWN` has specific semantics; if the column must also disallow NULL, add `NOT NULL`.

**Do not use CHECK as a substitute for all UI validation**: the DB protects integrity, while the application should provide understandable messages, context, and domain error codes.

### 4.5. Deferred Constraints and When Errors Occur

In some databases (e.g., PostgreSQL), certain constraints can be declared **DEFERRABLE**, deferring checks until `COMMIT`. Consequently:

- An `executeUpdate()` can succeed while `connection.commit()` still throws an integrity-related `SQLException`.
- Do not say “no SQLException on execute means the data is completely valid”.
- Code must include the `commit` step inside the same error-handling boundary.
- Do not assume every constraint is deferrable: support and constraint types depend on the DBMS.

If `commit` fails due to **connection loss or uncertain state**, the outcome may be unknown; the application should not unconditionally retry an INSERT. Distinguish a commit rejected by the DB for a deferred constraint from a commit with an unknown outcome due to a network failure.

## 5. How Integrity Constraint Violations Differ from Data Exceptions

These two groups are often confused because both stem from an “unsuitable input value”.

| Scenario | Common SQLState Class | Meaning |
| --- | --- | --- |
| Duplicate email violates UNIQUE | `23` | Integrity of the row set is violated |
| Foreign key points to nonexistent parent | `23` | Relational constraint is violated |
| NOT NULL is violated | `23` | Required field constraint is violated |
| CHECK units > 0 is violated | `23` | Boolean constraint not satisfied |
| Integer exceeds SQL data range | `22` | Numeric value out of range |
| String cannot convert to numeric SQL type | `22` | Invalid character value for cast |
| Date/time invalid format or out of range | `22` | Data conversion/date-time error |
| String truncated because it exceeds column length | `22` or warning/exception depending on API/driver | May involve `DataTruncation`, `SQLDataException`, or other mapping |
| Deadlock/serialization failure | `40` | Transaction rollback, not simply data correction |
| Invalid SQL syntax | `42` | SQL syntax/access rule, not a data constraint |

**Important:** `SQLIntegrityConstraintViolationException` and `SQLDataException` both inherit from `SQLNonTransientException`; they are not two levels of “minor/major error”. They simply describe **two different groups of causes**.

### 5.1. Length Errors May Have Their Own Type: DataTruncation

`java.sql.DataTruncation extends SQLWarning` — this API still exists in Java SE 26. Javadoc distinguishes:

- On **read**, `DataTruncation` may be reported as a warning, SQLState `01004`.
- On **write**, `DataTruncation` may be thrown as an exception, SQLState `22001`.
- `getDataSize()` and `getTransferSize()` report original/transferred sizes if available.
- `DataTruncation` **does not inherit from `SQLDataException`** even though its write SQLState belongs to family `22`.

Therefore, do not write “every truncation error is guaranteed to be `SQLDataException`”. Check the JDBC API/driver, SQLState, and where it occurs to classify properly. Similarly, `SQLWarning` may need to be read via `Statement.getWarnings()` or corresponding APIs, not only through a `catch SQLException`.

### 5.2. Business Validation and Database Integrity Complement Each Other

**Application validation** gives users early feedback:

- Email is structurally valid and within length.
- Numeric parameters are within business bounds.
- Permission exists to select the referenced customer.
- Text data uses the proper charset/encoding.
- Required fields are provided.

**Database constraints** block invalid state when multiple clients/processes write concurrently, even if an application check has a race.

Do not use database SQLExceptions as your sole API validation, because messages can expose internal system details. Likewise, do not validate only on the client and drop constraints, because any write outside the app would bypass that check.

## 6. Classifying SQLException by Type and SQLState

A **helper** classification function, not a replacement for the driver's contract:

```java
enum Category { INTEGRITY, DATA, TRANSACTION_ROLLBACK, OTHER }

static Category classify(SQLException e) {
    String state = e.getSQLState();
    String family = state != null && state.length() >= 2
            ? state.substring(0, 2) : "";

    if (e instanceof SQLIntegrityConstraintViolationException
            || family.equals("23")) return Category.INTEGRITY;
    if (e instanceof SQLDataException
            || family.equals("22")) return Category.DATA;
    if (e instanceof SQLTransactionRollbackException
            || family.equals("40")) return Category.TRANSACTION_ROLLBACK;
    return Category.OTHER;
}
```

This is the **code implemented in the full runnable program in section 10**; it requires importing the relevant `java.sql` exceptions.

### 6.1. Why Check Both instanceof and SQLState?

- A driver might throw the specialized subclass while `getSQLState()` is null.
- A driver might throw a generic `SQLException` while `getSQLState()` starts with `23`.
- Other family cases such as `22` and `40` are handled similarly.
- Missing/null SQLState is assigned to OTHER rather than throwing a `NullPointerException`.

### 6.2. This Is Not an All-Powerful Classifier

Some drivers use vendor-specific behavior, exception wrapping, nested exception chains, or different SQLState conventions. If an exception subclass and SQLState **conflict**, the helper above prioritizes the first matching branch; this is just a demo choice. In a real system, specify precedence explicitly per driver and map to domain errors only with sufficient evidence.

A `BatchUpdateException` may be the **top-level error** while the constraint cause resides in `getNextException()`, not necessarily in the top-level `getSQLState()`. The helper above does not recurse automatically; see section 11.

### 6.3. Do Not Use SQLState to Identify a Field Without Knowing the Schema

Even if `getSQLState()` is `23505` in PostgreSQL, there may be multiple UNIQUE constraints. To know which field was violated, use the **constraint name or structured detail** provided by the driver and an application **allowlisted mapping**. Do not guess that every `23505` is a duplicate email.

## 7. Transactions After an Integrity Violation

### 7.1. Do Not Continue the Transaction as If Nothing Happened

After an SQL statement is rejected by the DB, the transaction may be in a state requiring rollback. For example, PostgreSQL puts a transaction into a failed state after an error inside an explicit transaction, unless an appropriate savepoint is used. Other DBMSs may have different semantics; portable JDBC design should:

1. Catch errors at the transaction boundary.
2. **Roll back**, or delegate rollback to the transaction manager/framework.
3. Release statements/result sets.
4. Perform subsequent operations only in a valid transaction/connection.
5. Do not retry the same command in a failed transaction without handling its state.

### 7.2. Using try-with-resources

```java
try (Connection c = dataSource.getConnection()) {
    c.setAutoCommit(false);
    try {
        try (PreparedStatement ps = c.prepareStatement(
                "INSERT INTO orders(email, customer_id, units) VALUES (?, ?, ?)")) {
            ps.setString(1, email);
            ps.setLong(2, customerId);
            ps.setInt(3, units);
            ps.executeUpdate();
        }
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

This is an **integration snippet**, requiring a real `dataSource`, data, and matching SQL schema. It uses modern Java/JDBC, but does not run standalone without a configured database.

**Caveat:** If the transaction is borrowed from Spring/Jakarta EE/an application server, the repository layer **must not call commit/rollback itself** when the transaction manager owns it. In that case, let the exception propagate or mark rollback-only per framework contract.

### 7.3. Rollback Failures Must Be Preserved

If `ps.executeUpdate()` throws `SQLIntegrityConstraintViolationException` and `rollback()` also throws an SQLException, do not lose the original error. `failure.addSuppressed(rollbackFailure)` preserves the secondary information. Try-with-resources also preserves suppressed exceptions from `close` when the body already threw a primary exception.

### 7.4. Commit Failures May Need Investigation

If `commit()` throws an SQLException, **do not assume rollback will always restore the previous state**; some commit/network errors leave the outcome unclear. Log a correlation ID, check transaction manager/driver semantics, and use idempotency keys/unique constraints when designing retries.

### 7.5. Why Not Automatically Retry a Unique Violation?

Because the data condition does not satisfy UNIQUE. Repeating the exact same INSERT will keep failing unless data or logic changes. `SQLIntegrityConstraintViolationException` is non-transient per contract, so prioritize a **business response**, not infinite retries.

Conversely, serialization failure `40001` or deadlock `40P01` in PostgreSQL may permit retrying the **entire transaction** if idempotency and attempt limits are ensured. Those belong to a different retry policy, not a “constraint error retry”.

## 8. Concurrency Conflicts and Idempotency Design

### 8.1. Why SELECT Before INSERT Is Not Enough

```text
Request A                         Request B
   |                                 |
   | SELECT email: does not exist    |
   |                                 | SELECT email: does not exist
   | INSERT email=x                  |
   |                                 | INSERT email=x
   | COMMIT -> succeeds              | COMMIT/INSERT -> UNIQUE violation
```

This is a natural race condition if you only check via `SELECT` and trust the result. The database UNIQUE constraint is the final arbiter.

Depending on the business case:

- If duplicate email means the record already exists, return the appropriate domain error.
- If the request is a retry to create the same resource by idempotency key, verify **same request / same business intent** and return the prior result per contract.
- If the app needs update-or-insert, use upsert/merge per DBMS capabilities and ensure transaction semantics; **do not assume one UPSERT SQL statement works identically on every database**.
- If the same email across multiple tenants is valid, design the unique constraint **on tenant + email** with matching mapping, rather than blocking with an incorrect global validation.

### 8.2. Do Not Use Errors to “Hide” Conflicts

Integrity errors from the DB are system information that may contain table/constraint/value names. The app does not need to return raw `getMessage()` to clients. Use stable business error codes such as `EMAIL_ALREADY_USED` if the violated constraint is clearly identified; these codes are **application-defined**, not SQLStates.

### 8.3. Keep Database Constraints in Migrations

If the application requires uniqueness, the schema must have the corresponding constraint. A migration that drops UNIQUE while keeping Java validation leaves a gap whenever background jobs or multiple instances write concurrently.

## 9. Selected PostgreSQL SQLState Codes (Vendor Example)

The following table was checked against **PostgreSQL 18 Appendix A: Error Codes**. It helps teach how to read **five-character codes**, **not a table applicable to every JDBC driver**.

| SQLState | PostgreSQL Condition | Class | Scenario |
| --- | --- | --- | --- |
| `23505` | `unique_violation` | `23` | Duplicate unique/primary key |
| `23503` | `foreign_key_violation` | `23` | Invalid FK |
| `23502` | `not_null_violation` | `23` | NOT NULL column |
| `23514` | `check_violation` | `23` | CHECK constraint |
| `23000` | `integrity_constraint_violation` | `23` | General integrity violation |
| `22003` | `numeric_value_out_of_range` | `22` | Numeric value out of range |
| `22018` | `invalid_character_value_for_cast` | `22` | Text/cast conversion error |
| `22007` | `invalid_datetime_format` | `22` | Invalid date/time format |
| `22001` | `string_data_right_truncation` | `22` | Text exceeds size |
| `40001` | `serialization_failure` | `40` | Transaction serialization failure |
| `40P01` | `deadlock_detected` | `40` | Deadlock, PostgreSQL-specific code |
| `42601` | `syntax_error` | `42` | Invalid SQL syntax |

**Note:** PostgreSQL/JDBC drivers may provide more specific metadata such as **constraint name** via vendor APIs. If exact field mapping is required, prefer structured metadata over parsing localized `getMessage()`. For DBs other than PostgreSQL, consult **that vendor's** SQLState and error code tables rather than copying these numbers verbatim.

## 10. Standalone Java 17+ Program: Simulating Constraint and Data Errors

To test *JDBC exception handling syntax* without installing a DB/driver, the following example uses `java.lang.reflect.Proxy` to create a **fake** `Connection` and `PreparedStatement`. The mock stores emails in a `Set` and uses `pending` to simulate transactions; when invalid data is detected, the mock **throws** JDK-provided JDBC exceptions itself.

It illustrates:

- A valid INSERT and `commit`.
- `UNIQUE`, `FOREIGN KEY`, `NOT NULL`, `CHECK` violations -> `SQLIntegrityConstraintViolationException` with class `23` codes.
- An out-of-range quantity -> `SQLDataException` with class `22`.
- Rollback on statement failure and continuing in a new transaction.
- Classification by subclass or SQLState class; no NPE when SQLState is null.
- `SQLNonTransientException` vs `SQLTransientException`.
- `SQLException.getNextException` and `BatchUpdateException.getLargeUpdateCounts()`.
- Connection/PreparedStatement closed in proper scope.

**This is a test double and does not execute real SQL.** Condition codes like `23505` simulate common PostgreSQL values; `getErrorCode()==1005` is a **mock-invented vendor code**. Do not infer that a real driver returns the exact same subclass, error code, or rollback timing as the mock.

### 10.1. File `JdbcIntegrityDemo.java`

```java
import java.lang.reflect.Proxy;
import java.sql.BatchUpdateException;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.SQLDataException;
import java.sql.SQLIntegrityConstraintViolationException;
import java.sql.SQLNonTransientException;
import java.sql.SQLTransactionRollbackException;
import java.sql.SQLTransientException;
import java.sql.SQLSyntaxErrorException;
import java.sql.Statement;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;

public final class JdbcIntegrityDemo {
    record Input(String email, long customerId, int units) {}

    enum Category { INTEGRITY, DATA, TRANSACTION_ROLLBACK, OTHER }

    static Category classify(SQLException e) {
        String state = e.getSQLState();
        String family = state != null && state.length() >= 2
                ? state.substring(0, 2) : "";
        if (e instanceof SQLIntegrityConstraintViolationException
                || family.equals("23")) return Category.INTEGRITY;
        if (e instanceof SQLDataException
                || family.equals("22")) return Category.DATA;
        if (e instanceof SQLTransactionRollbackException
                || family.equals("40")) return Category.TRANSACTION_ROLLBACK;
        return Category.OTHER;
    }

    static final class FakeSession {
        final Set<String> committedEmails = new HashSet<>();
        final Map<String, Input> pending = new LinkedHashMap<>();
        boolean autoCommit = true;
        boolean closed;
        int rollbackCalls;
        int commitCalls;
        int statementsClosed;

        Connection openConnection() {
            return (Connection) Proxy.newProxyInstance(
                JdbcIntegrityDemo.class.getClassLoader(),
                new Class<?>[] {Connection.class},
                (proxy, method, args) -> {
                    String n = method.getName();
                    if (n.equals("close")) { closed = true; return null; }
                    if (n.equals("isClosed")) return closed;
                    if (closed) throw new SQLException("Mock connection closed", "08003");
                    return switch (n) {
                        case "setAutoCommit" -> {
                            boolean requested = (Boolean) args[0];
                            if (requested) throw new SQLException(
                                    "Mock only enables manual transactions", "HY000");
                            autoCommit = false;
                            yield null;
                        }
                        case "getAutoCommit" -> autoCommit;
                        case "prepareStatement" -> newStatement();
                        case "commit" -> {
                            if (autoCommit) throw new SQLException("No manual transaction");
                            committedEmails.addAll(pending.keySet());
                            pending.clear();
                            commitCalls++;
                            yield null;
                        }
                        case "rollback" -> {
                            if (autoCommit) throw new SQLException("No manual transaction");
                            pending.clear();
                            rollbackCalls++;
                            yield null;
                        }
                        default -> throw new java.sql.SQLFeatureNotSupportedException(
                                "Test double: " + n);
                    };
                });
        }

        PreparedStatement newStatement() {
            final Object[] params = new Object[3];
            final boolean[] statementClosed = {false};
            return (PreparedStatement) Proxy.newProxyInstance(
                JdbcIntegrityDemo.class.getClassLoader(),
                new Class<?>[] {PreparedStatement.class},
                (proxy, method, args) -> {
                    String n = method.getName();
                    if (n.equals("close")) {
                        if (!statementClosed[0]) statementsClosed++;
                        statementClosed[0] = true;
                        return null;
                    }
                    if (n.equals("isClosed")) return statementClosed[0];
                    if (closed || statementClosed[0])
                        throw new SQLException("Mock statement closed");
                    return switch (n) {
                        case "setString", "setLong", "setInt" -> {
                            int index = (Integer) args[0];
                            if (index < 1 || index > 3)
                                throw new SQLException("Bad parameter index");
                            params[index - 1] = args[1];
                            yield null;
                        }
                        case "executeUpdate" -> {
                            if (!(params[1] instanceof Long)
                                    || !(params[2] instanceof Integer))
                                throw new SQLException("Missing numeric arguments");
                            Input input = new Input((String) params[0],
                                    (Long) params[1], (Integer) params[2]);
                            validate(input);
                            if (autoCommit) committedEmails.add(input.email());
                            else pending.put(input.email(), input);
                            yield 1;
                        }
                        default -> throw new java.sql.SQLFeatureNotSupportedException(
                                "Test double statement: " + n);
                    };
                });
        }

        void validate(Input input) throws SQLException {
            if (input.email() == null || input.email().isBlank()) {
                throw new SQLIntegrityConstraintViolationException(
                        "email is required", "23502", 1002);
            }
            if (committedEmails.contains(input.email())
                    || pending.containsKey(input.email())) {
                throw new SQLIntegrityConstraintViolationException(
                        "duplicate email", "23505", 1005);
            }
            if (input.customerId() != 10L) {
                throw new SQLIntegrityConstraintViolationException(
                        "parent row does not exist", "23503", 1003);
            }
            if (input.units() <= 0) {
                throw new SQLIntegrityConstraintViolationException(
                        "units must be positive", "23514", 1014);
            }
            if (input.units() > 999) {
                throw new SQLDataException(
                        "numeric value outside mock range", "22003", 2003);
            }
        }
    }

    static void insertAndCommit(Connection c, Input input) throws SQLException {
        try (PreparedStatement ps = c.prepareStatement(
                "INSERT INTO orders(email, customer_id, units) VALUES(?, ?, ?)")) {
            ps.setString(1, input.email());
            ps.setLong(2, input.customerId());
            ps.setInt(3, input.units());
            ps.executeUpdate();
            c.commit();
        } catch (SQLException | RuntimeException failed) {
            try { c.rollback(); }
            catch (SQLException rollbackFailure) {
                failed.addSuppressed(rollbackFailure);
            }
            throw failed;
        }
    }

    @FunctionalInterface
    interface SqlAction { void execute() throws SQLException; }

    static SQLException expectFailure(SqlAction action) {
        try { action.execute(); }
        catch (SQLException expected) { return expected; }
        throw new AssertionError("Expected SQLException");
    }

    static void check(String name, boolean ok) {
        if (!ok) throw new AssertionError(name);
        System.out.println(name + "=true");
    }

    public static void main(String[] args) throws SQLException {
        FakeSession fake = new FakeSession();
        Connection connection = fake.openConnection();
        try (connection) {
            connection.setAutoCommit(false);
            check("manualTransaction", !connection.getAutoCommit());

            insertAndCommit(connection, new Input("a@example.test", 10, 3));
            check("initialInsertCommitted",
                    fake.committedEmails.contains("a@example.test"));

            SQLException duplicate = expectFailure(() ->
                    insertAndCommit(connection,
                            new Input("a@example.test", 10, 3)));
            check("uniqueSubclass",
                    duplicate instanceof SQLIntegrityConstraintViolationException);
            check("uniqueSQLState", "23505".equals(duplicate.getSQLState()));
            check("uniqueCategory", classify(duplicate) == Category.INTEGRITY);
            check("uniqueIsNonTransient", duplicate instanceof SQLNonTransientException);
            check("syntheticVendorCode", duplicate.getErrorCode() == 1005);

            SQLException foreign = expectFailure(() ->
                    insertAndCommit(connection, new Input("b@example.test", 999, 3)));
            check("foreignKeyViolation", "23503".equals(foreign.getSQLState()));
            SQLException missing = expectFailure(() ->
                    insertAndCommit(connection, new Input(null, 10, 3)));
            check("notNullViolation", "23502".equals(missing.getSQLState()));
            SQLException checkFail = expectFailure(() ->
                    insertAndCommit(connection, new Input("b@example.test", 10, 0)));
            check("checkConstraintViolation", "23514".equals(checkFail.getSQLState()));

            SQLException invalidNumber = expectFailure(() ->
                    insertAndCommit(connection, new Input("b@example.test", 10, 1000)));
            check("dataExceptionSubclass", invalidNumber instanceof SQLDataException);
            check("dataExceptionState", "22003".equals(invalidNumber.getSQLState()));
            check("dataVsIntegrity", classify(invalidNumber) == Category.DATA);
            check("rollbackCalledOnFailures", fake.rollbackCalls == 5);
            check("committedDataPreservedAfterRollback",
                    fake.committedEmails.size() == 1
                            && fake.committedEmails.contains("a@example.test"));

            insertAndCommit(connection, new Input("b@example.test", 10, 5));
            check("successAfterRollback", fake.committedEmails.size() == 2);
            check("preparedStatementsClosed", fake.statementsClosed == 7);
            check("twoCommits", fake.commitCalls == 2);

            check("genericState23Classifies",
                    classify(new SQLException("driver generic", "23000"))
                            == Category.INTEGRITY);
            check("genericState22Classifies",
                    classify(new SQLException("driver generic", "22018"))
                            == Category.DATA);
            check("nullSQLStateSafe",
                    classify(new SQLException("unknown", (String) null))
                            == Category.OTHER);
            check("syntaxNotIntegrity",
                    classify(new SQLSyntaxErrorException("bad SQL", "42000"))
                            == Category.OTHER);

            SQLException rolledBack = new SQLTransactionRollbackException(
                    "simulated serialization failure", "40001");
            check("transactionRollbackCategory",
                    classify(rolledBack) == Category.TRANSACTION_ROLLBACK);
            check("transactionRollbackIsTransient",
                    rolledBack instanceof SQLTransientException);

            SQLException root = new SQLException("outer", "HY000");
            root.setNextException(new SQLIntegrityConstraintViolationException(
                    "inner unique violation", "23505", 17));
            check("nextExceptionContainsIntegrity",
                    root.getNextException() instanceof SQLIntegrityConstraintViolationException);

            BatchUpdateException batch = new BatchUpdateException(
                    "simulated batch failure", "23000", 7,
                    new long[] {1L, Statement.EXECUTE_FAILED}, null);
            batch.setNextException(new SQLIntegrityConstraintViolationException(
                    "batch duplicate", "23505", 17));
            check("batchLargeCountsAvailable",
                    batch.getLargeUpdateCounts().length == 2);
            check("batchExecuteFailedMarker",
                    batch.getLargeUpdateCounts()[1] == Statement.EXECUTE_FAILED);
            check("batchChainedException",
                    batch.getNextException() instanceof SQLIntegrityConstraintViolationException);
        }
        check("connectionClosed", connection.isClosed());
    }
}
```

### 10.2. Compile and Run

Create a folder containing `JdbcIntegrityDemo.java`, open a terminal in that folder, and run:

```bash
javac --release 17 JdbcIntegrityDemo.java
java JdbcIntegrityDemo
```

Only JDK 17+ is needed (examples were tested on OpenJDK 24). The code uses Java SE `java.sql` and `java.base`, requiring no Maven, JDBC driver, DB server, or network. `record`, switch expressions, and patterns are compatible with `--release 17`.

### 10.3. Verified Stdout on OpenJDK 24

```text
manualTransaction=true
initialInsertCommitted=true
uniqueSubclass=true
uniqueSQLState=true
uniqueCategory=true
uniqueIsNonTransient=true
syntheticVendorCode=true
foreignKeyViolation=true
notNullViolation=true
checkConstraintViolation=true
dataExceptionSubclass=true
dataExceptionState=true
dataVsIntegrity=true
rollbackCalledOnFailures=true
committedDataPreservedAfterRollback=true
successAfterRollback=true
preparedStatementsClosed=true
twoCommits=true
genericState23Classifies=true
genericState22Classifies=true
nullSQLStateSafe=true
syntaxNotIntegrity=true
transactionRollbackCategory=true
transactionRollbackIsTransient=true
nextExceptionContainsIntegrity=true
batchLargeCountsAvailable=true
batchExecuteFailedMarker=true
batchChainedException=true
connectionClosed=true
```

**29/29 assertions PASS**. Each line is printed via `check` only when the condition is actually true; if false, `AssertionError` halts the program. The code was compiled with `javac --release 17` and run on OpenJDK 24; temporary fixtures leave no files in the project.

### 10.4. Reading the Result Groups

| Group | Assertions | Meaning |
| --- | --- | --- |
| Success | `initialInsertCommitted`, `twoCommits` | Data is written into the simulated Set upon commit |
| UNIQUE | `uniqueSubclass`, `uniqueSQLState`, `uniqueCategory`, `uniqueIsNonTransient`, `syntheticVendorCode` | Exception is proper class `23` subclass, synthetic code, non-transient |
| FOREIGN KEY | `foreignKeyViolation` | Mock uses `23503` for missing parent |
| NOT NULL | `notNullViolation` | Mock uses `23502` for null email |
| CHECK | `checkConstraintViolation` | Mock uses `23514` for non-positive units |
| Data error | `dataExceptionSubclass`, `dataExceptionState`, `dataVsIntegrity` | `SQLDataException` and `22003` separated from integrity |
| Transaction | `rollbackCalledOnFailures`, `committedDataPreservedAfterRollback`, `successAfterRollback` | Mock rolls back after failure; prior success remains |
| Cleanup | `preparedStatementsClosed`, `connectionClosed` | Proxies close per scope |
| Classification | `genericState23Classifies`, `genericState22Classifies`, `nullSQLStateSafe`, `syntaxNotIntegrity` | Safe SQLState/unknown fallback |
| Transaction retry class | `transactionRollbackCategory`, `transactionRollbackIsTransient` | Class `40` has a different policy |
| Exception chains | `nextExceptionContainsIntegrity`, `batchChainedException` | Reading chained SQLException |
| Batch counts | `batchLargeCountsAvailable`, `batchExecuteFailedMarker` | `EXECUTE_FAILED` and long counts |

**Important limitation:** the mock does not simulate isolation, lock waits, deadlocks, deferrable constraints, trigger behavior, DB storage, or an SQL parser. It throws chosen subclasses itself — a real DB may use different subclasses/SQLStates/errorCodes. Therefore, do not use the results above as proof that a specific PostgreSQL/MySQL/SQL Server/Oracle JDBC driver was tested. The integration exercises in section 16 address that part.

## 11. `BatchUpdateException` and Integrity Errors in Batches

When calling `Statement.executeBatch()` or `PreparedStatement.executeBatch()`, a single-element error often surfaces as a `BatchUpdateException`. The top level is not necessarily `SQLIntegrityConstraintViolationException`; the cause may lie in `getNextException()`/`getCause()`.

```java
try {
    int[] counts = ps.executeBatch();
} catch (BatchUpdateException batch) {
    int[] counts = batch.getUpdateCounts();
    for (SQLException detail = batch.getNextException();
         detail != null;
         detail = detail.getNextException()) {
        // Analyze detail.getSQLState(), getErrorCode(),
        // and detail's type; do not log personal data.
    }
    throw batch;
}
```

This is an integration snippet requiring a `PreparedStatement ps` with batch entries. It is **not** a standalone program. In real policy, you must also inspect the top-level `batch` (not only next exceptions) and classify the entire chain per the driver's contract.

### 11.1. Update Counts May Not Be “All or Nothing”

According to Java SE 26 Javadoc, when a batch command fails, a driver may:

- Stop immediately: update counts describe the commands completed before the failure.
- Continue processing remaining commands: update counts may contain entries for all commands, with `Statement.EXECUTE_FAILED` for failed items and `SUCCESS_NO_INFO` for successes with unknown row counts.

**Do not infer** from the array length alone that the entire transaction committed or rolled back. That is the responsibility of transaction policy.

### 11.2. `executeLargeBatch` and `getLargeUpdateCounts`

When the number of updated rows may exceed `Integer.MAX_VALUE`, use `executeLargeBatch` and `BatchUpdateException.getLargeUpdateCounts()` (returning `long[]`) instead of int counts. The demo created a batch exception with a simulated `long[]`.

**Numbers in the demo are synthetic:** `new long[]{1L, Statement.EXECUTE_FAILED}` and vendor code 7 do not reflect a real driver.

### 11.3. Do Not Retry Failed Rows Without Considering Transactions

For a batch with a UNIQUE/FK violation, you need to know:

- Where the driver stopped or whether it continued after the error.
- Whether the database transaction was marked failed.
- Which rows already persisted under auto-commit and which are only pending.
- Whether retrying is idempotent or will create duplicate data.
- Business rollback/compensation rules.

When batch atomicity is needed, open an explicit transaction and roll back on failure, or use a framework transaction manager mechanism.

## 12. SQLException Chains and Error Metadata

`SQLException` supports:

```java
String message = ex.getMessage();
String sqlState = ex.getSQLState();
int vendorCode = ex.getErrorCode();
SQLException next = ex.getNextException();
Throwable cause = ex.getCause();
Throwable[] suppressed = ex.getSuppressed();
```

These are variables/accessors inside a method; `ex` must be an actual SQLException.

### 12.1. `getNextException` Is Not `getCause`

- `getNextException()` is the **JDBC SQLException chain**, often holding additional SQL exceptions from the driver/batch.
- `getCause()` is the **Java exception cause** per the Throwable chain.
- `getSuppressed()` holds errors raised during cleanup/rollback that should not mask the root cause.
- `SQLException implements Iterable<Throwable>`, allowing traversal of chained SQLExceptions and causes per contract.

If you log only `ex.getMessage()`, you may miss essential information in `getNextException()`. Conversely, **do not expose the raw chain to clients** if it might contain SQL text or sensitive data.

### 12.2. Traversing the Chain with Control

```java
static boolean containsConstraint(SQLException ex) {
    for (SQLException current = ex; current != null;
         current = current.getNextException()) {
        String state = current.getSQLState();
        if (current instanceof SQLIntegrityConstraintViolationException
                || (state != null && state.startsWith("23"))) {
            return true;
        }
    }
    return false;
}
```

This is a **Java 17+ helper that compiles inside a class importing `java.sql.*`**, not a full program. It traverses the JDBC nextException chain and does not automatically descend into `cause` or `suppressed`. In a real system, add a depth limit/cycle guard for abnormal exception data, and choose which information is a reliable domain signal. Do not map an entire batch to a single field error if multiple rows/constraints are involved.

### 12.3. Safe Logging

Information typically useful for internal logs:

- Error category: integrity/data/transaction/other.
- SQLState and vendor error code, if present.
- Constraint name **if accessed via a reliable API and permitted to log**.
- Service name, operation name, correlation/request ID.
- Driver version/database product version (in an appropriate diagnostic context).
- Transaction outcome (rollback confirmed, unknown commit status).

Avoid:

- Full email addresses, card numbers, tokens, passwords, sensitive SQL parameter contents.
- Raw `SQLException.getMessage()` in client responses.
- Logging the same error across multiple consecutive layers, creating noise.
- Returning internal table/constraint names to end users unnecessarily.

## 13. Designing Business Responses for Constraint Violations

A technical SQL error should be translated into a **controlled domain message**.

| Verified Cause | Suggested Business Response | Notes |
| --- | --- | --- |
| Unique email already used | “Email address is already in use” | Only state if the domain permits revealing existence |
| Invalid foreign key | “Related object not found or cannot be referenced” | Consider authorization checks |
| Missing NOT NULL field | “Required information is missing” | Name the field only if mapping is certain |
| CHECK units > 0 | “Quantity must be greater than 0” | Combine with API validation |
| Numeric out of range | “Value is outside the allowed range” | Usually SQLDataException, not unique |
| Deadlock/serialization | Retry/temporary error status per policy | Do not tell user “duplicate key” |
| Unrecognized SQLException | General system error with correlation ID | Do not expose stack trace/SQL |

In a REST API, **HTTP 409 Conflict** may fit some unique conflicts; **400/422** may fit some invalid-input semantics. This is an **API/domain decision**, not a JDBC rule that automatically turns `SQLState=23` into HTTP 409. Do not apply a mechanical one-size-fits-all mapping for every integrity violation.

### 13.1. Do Not Reveal User Existence in Sensitive Systems

In registration/login, reporting “this email is already registered” can enable user enumeration. Some systems require a generic response or sending notifications through an appropriate channel. DB exceptions contain full details for internal use, but **public responses** must obey security/privacy policy.

### 13.2. Constraint Names Should Be Clear and Stable

Instead of letting the database generate random names, schema migrations can declare meaningful names such as `uq_accounts_tenant_email`. When the driver provides a **structured constraint name**, the app can use an allowlist:

```text
uq_accounts_tenant_email -> EMAIL_ALREADY_USED
fk_orders_customer       -> INVALID_CUSTOMER
chk_orders_units         -> INVALID_UNITS
```

This is an **application-defined mapping**, not an SQLState. Other drivers may not expose constraint names via standard JDBC APIs; do not rely on regex parsing of localized exception messages as your primary path.

## 14. Distinguishing Retry Policy from Transaction Outcomes

### 14.1. Non-Transient Does Not Mean “Never Fixable”

`SQLNonTransientException` means retrying the operation **without changing conditions** is not expected to succeed. If the user corrects the input or an admin fixes data/schema, the operation can succeed. Do not turn the exception into a permanent ban on retrying.

### 14.2. Transient Does Not Mean Infinite Auto-Retry

`SQLTransactionRollbackException` belongs to `SQLTransientException`, yet retrying must evaluate:

- Is it safe to **repeat the entire transaction**?
- Will external side effects (email, payment, API call) be duplicated?
- Are retry count/backoff/timeouts bounded?
- Is there an idempotency key or outbox pattern in place?
- Was the previous transaction confirmed rolled back or is it unknown?

If commit status is unclear, do not automatically re-run a high-impact transaction.

### 14.3. Savepoints Do Not Replace General Rollback Policy

JDBC provides `Connection.setSavepoint`/`rollback(Savepoint)` when supported by the driver. Some workflows can recover from a statement error using a savepoint, but support for transactions/DDL/savepoints and deferred constraints varies by DBMS. Do not give a blanket rule “after an integrity error just continue the transaction” without clear savepoints and vendor rules.

## 15. Common Conceptual Mistakes

1. **Catching `SQLException` and always returning duplicate email.** Wrong: SQLException has many causes. Use subclass, SQLState, vendor contract, and constraint mapping.
2. **Assuming catching `SQLIntegrityConstraintViolationException` is enough for all drivers.** Wrong: a driver may return generic SQLException or a vendor subclass. Have a tested fallback strategy.
3. **Retrying three times whenever catching a class 23 error.** Wrong: non-transient means it will keep failing until the cause is fixed.
4. **Treating `23505` as a universal JDBC code.** Wrong: the detailed code is illustrated for PostgreSQL; check other drivers/DBMSs.
5. **Parsing the word “duplicate” from getMessage.** Wrong: localized messages/constraint names can change or leak data.
6. **Doing SELECT before INSERT and dropping UNIQUE.** Wrong: concurrent requests race; the database constraint is required.
7. **Skipping rollback after an error.** Some DBs keep the transaction in a failed state, causing subsequent statements to keep failing.
8. **Not catching SQLException from commit.** Deferred constraints may be checked at commit, and network errors can leave outcomes unknown.
9. **Lumping SQLDataException and integrity violation together.** Wrong: numeric overflow/conversion errors are not the same as FK/UNIQUE violations.
10. **Thinking DataTruncation is an SQLDataException subclass.** Wrong: `DataTruncation extends SQLWarning`; read/write have distinct SQLStates.
11. **Looking at getErrorCode as an int and inferring the whole cause.** Wrong: this int is vendor-specific and may be 0.
12. **Looking only at BatchUpdateException message.** This can miss update counts and next exceptions.
13. **Assuming a failed batch means no rows executed.** The driver may continue or stop; the transaction determines persistence.
14. **Calling every integrity error strictly a “client fault”.** It can come from concurrency, migration/schema mismatch, or workflow ordering.
15. **Mapping all class 23 errors to HTTP 409.** The domain decides which errors are conflict, validation, disallowed disclosure, or system errors.
16. **Logging full SQL parameters and PII.** Violates privacy; log errors with controls.
17. **Forgetting to close statements/connections on exception.** Use try-with-resources for proper cleanup.
18. **Relying on driver-generated messages in tests.** Test by type/state/result/transaction and DB integration.

## 16. Integration Testing with a Real Database

The mock in section 10 proves only **the Java exception path and fake transaction**. When deploying, test with the real driver/DBMS/version. Minimum test cases:

| Test | What to Confirm |
| --- | --- |
| Valid insert | Data persisted after commit |
| Duplicate primary key | Exception class, SQLState, vendor code, and rollback |
| Duplicate UNIQUE on single column | Mapped to that exact constraint |
| Duplicate composite UNIQUE | Not mistakenly mapped to a single column |
| Nonexistent FK | Right integrity group, no info leak |
| NOT NULL | Schema and API validation match |
| Violated CHECK | What driver returns; proper domain handling |
| Numeric out of range | Not misclassified as class 23 |
| Conversion/date error | SQLDataException or corresponding vendor mapping |
| Deferred constraint | Can fail at commit, not only execute |
| Two concurrent INSERTs with same key | DB enforces uniqueness; app handles transaction race |
| Rollback after integrity error | Connection is not returned to pool in failed transaction state |
| Batch of 3 items, 2nd fails | Update counts, nextException chain, and atomicity |
| Auto-commit true/false | Understand what persisted after failure |
| JDBC driver version upgrade | SQLState/subclass/error code still map properly |
| Null SQLState | No crash; reports unknown error with correlation ID |
| Privacy/logging | No raw SQL/PII leaked to client |
| Retry policy | Do not retry class 23 as-is; class 40 has safe policy |

### 16.1. Two Concurrent Threads on the Same Unique Key

Create two separate connections and INSERT the same unique value in two transactions. Observe DB outcome with commit/rollback. **Do not assume** which side wins or which statement/commit throws; the goal is that final data obeys the constraint and errors are handled safely by the application.

### 16.2. Schema Migration

Test after migrations that add/drop constraints, rename constraints, or change column types. An SQLState/domain mapping may need updating alongside the schema; manage migrations and error mappings as part of the operational contract.

### 16.3. Things You Should Not Hard-Assert

- Exact byte-for-byte `SQLException.getMessage()`.
- JDBC driver implementation class name.
- Vendor code of another DBMS sharing the same SQLState.
- Which of two concurrent requests wins or loses.
- Timing of a deferred constraint error if the DBMS supports different defer configurations.

Instead, assert domain behavior, SQLState/subclass for **the driver under test**, transaction rollback, and final data state.

## 17. Practice Exercises

### Exercise 1 — Change Input to Fix Unique Violation

In `JdbcIntegrityDemo`, after the duplicate `a@example.test`, try adding `c@example.test` with customerId=10, units=1. Predict the number of elements in `FakeSession.committedEmails` after `commit` and why this is **fixing data**, not retrying the exact failed command.

### Exercise 2 — Swap Check Order

In `FakeSession.validate`, swap the positions of the units check and duplicate check. If an input has both a duplicate email and units=0, the mock detects the first condition in code order. With a real DB, **do not rely** on a fixed constraint evaluation order like the mock. A request may violate multiple constraints, while the driver may report only one error at a time.

### Exercise 3 — Null SQLState

Create `new SQLIntegrityConstraintViolationException("vendor integrity")` without passing an SQLState. `classify` still returns INTEGRITY thanks to the type. Change it to `new SQLException("unknown")` and observe OTHER. Explain why a fallback must include both type and SQLState.

### Exercise 4 — Batching

Replace the synthetic batch `new long[]{1L, EXECUTE_FAILED}` with a three-element array; distinguish `SUCCESS_NO_INFO` and `EXECUTE_FAILED`. Read Java SE 26 `BatchUpdateException` to explain why drivers may stop or continue after an error, and why a transaction is needed for atomic writes.

### Exercise 5 — Non-Transient vs Transient

Create `SQLTransactionRollbackException("serialization", "40001")` and `SQLIntegrityConstraintViolationException("duplicate", "23505")`. Compare class hierarchy, when you can retry the **entire transaction**, and when you should return a domain error or change data.

### Exercise 6 — PostgreSQL Integration

If you have a PostgreSQL test DB, create UNIQUE/NOT NULL/FK/CHECK constraints and intentionally violate them via the corresponding JDBC driver; record `getSQLState`, `getErrorCode`, class name, next exceptions, and transaction status after failure. Do not print real emails/PII; use synthetic data.

### Exercise 7 — Exception Chain

Create an `SQLException outer` with `setNextException` containing a `23505` SQLException. Write a helper that traverses the chain and returns the matching category without mixing unrelated errors. Handle null SQLState and avoid calling substring on null.

## 18. Self-Check Questions

**1. Which class does `SQLIntegrityConstraintViolationException` inherit from?**

`SQLNonTransientException`, indirectly from `SQLException`. It is associated with SQLState class `23` or vendor conditions.

**2. How does a UNIQUE constraint violation differ from invalid SQL syntax?**

UNIQUE violates data integrity (class `23`), whereas an SQL syntax error belongs to group `42`/`SQLSyntaxErrorException` or vendor equivalent.

**3. Why shouldn't you retry the same INSERT after SQLIntegrityConstraintViolationException?**

Because the data/constraint has not changed. This is a non-transient error; retrying under the same conditions usually keeps failing and can spam the DB.

**4. Is SQLState `23505` used by every JDBC driver?**

No. It is an example PostgreSQL condition code. Other DBs/drivers may use `23000`, different vendor codes, and different mappings.

**5. Which SQLState class is associated with `SQLDataException`?**

`22`, including conversion errors, numeric out of range, division by zero, and certain invalid data cases.

**6. If SQLState is null, what must code do?**

Do not call `startsWith` directly. Use the type if reliable, treat as OTHER when information is insufficient, log safe metadata, and investigate the driver.

**7. How does `getErrorCode()` differ from `getSQLState()`?**

`getSQLState` is a convention-based String; `getErrorCode` is a vendor-specific int (which may be 0). Do not substitute one for the other.

**8. Can duplicate errors be caught at `commit`?**

Yes, if the constraint is deferrable by the DBMS or the database detects the error at commit. Code must wrap both `execute` and `commit` within the transaction-handling boundary.

**9. Does “already ran SELECT to confirm email does not exist” guarantee INSERT will not duplicate?**

No. Two concurrent requests can both see an empty result. The database UNIQUE constraint is the final safeguard.

**10. Is `SQLTransactionRollbackException` the same as `SQLIntegrityConstraintViolationException`?**

No. SQLTransactionRollbackException is transient, class `40`; integrity violation is non-transient, class `23`. Their retry policies differ.

**11. Is DataTruncation an SQLDataException?**

No. `DataTruncation extends SQLWarning`; for reads/writes it has warning/exception states and SQLState `01004`/`22001` per Javadoc.

**12. After an SQLException inside a transaction, can you continue running statements normally?**

Do not assume so; many DBs (especially PostgreSQL explicit transactions) require rollback. The JDBC/transaction manager layer must restore valid state.

**13. In a 5-command batch where the 3rd command fails, are commands 4–5 always skipped?**

Not guaranteed. The driver may stop or continue. Read update counts/next exceptions and handle the transaction.

**14. When JDBC returns SQLIntegrityConstraintViolationException, can you always return HTTP 409?**

No. API/domain/security policy determines the appropriate response. Only map to a specific domain error once the constraint is verified.

**15. Why shouldn't ex.getMessage() be sent directly to users?**

It can expose DB structure, column/constraint names, SQL text, and sensitive data, and messages vary by driver/language.

**16. If a driver only throws a generic SQLException with SQLState starting with 23, can it be treated as integrity?**

It can be classified into group class 23 by convention, but you still need vendor/schema details to know **which constraint** and which business mapping is right.

**17. When rollback also fails, how do you preserve the primary SQLException?**

Use `failure.addSuppressed(rollbackFailure)` and rethrow the primary failure. Do not replace the primary with the rollback error without a clear reason.

**18. Does the Java mock in this lesson prove the PostgreSQL driver throws the exact same subclass?**

No. The mock emits exceptions by design. To know real driver behavior, run integration tests against the target DBMS and driver version.

## Current Official Sources

- [Oracle Java SE 26 — `SQLIntegrityConstraintViolationException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLIntegrityConstraintViolationException.html): subclass of SQLNonTransientException, class `23` or vendor conditions, constructors/error code.
- [Oracle Java SE 26 — `SQLDataException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLDataException.html): class `22` and invalid data conversion.
- [Oracle Java SE 26 — `SQLNonTransientException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLNonTransientException.html): retry not expected to succeed until cause is fixed.
- [Oracle Java SE 26 — `SQLTransactionRollbackException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLTransactionRollbackException.html): class `40`, rollback due to deadlock/serialization.
- [Oracle Java SE 26 — `SQLException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLException.html): `getSQLState`, `getErrorCode`, `getNextException`, Iterable, and cause.
- [Oracle Java SE 26 — `BatchUpdateException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/BatchUpdateException.html): update counts, `getLargeUpdateCounts`, driver continue/stop behavior.
- [Oracle Java SE 26 — `DataTruncation`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/DataTruncation.html): read warning/write exception, SQLState 01004/22001.
- [Oracle Java SE 26 — `Connection`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Connection.html): auto-commit, commit, rollback, scope.
- [Oracle Java SE 26 — `PreparedStatement`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/PreparedStatement.html): parameterized statements and `executeUpdate`.
- [PostgreSQL 18 — Appendix A: Error Codes](https://www.postgresql.org/docs/current/errcodes-appendix.html): SQLState classes 22/23/40, specific `23505`/`23503`/`23502`/`23514`/`22003`, meaning of first two characters.
- [PostgreSQL 18 — Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html): transaction principles and rollback.

**Remember:** `SQLIntegrityConstraintViolationException` relates to **integrity** (SQLState family `23`), whereas `SQLDataException` relates to **data/conversion errors** (family `22`); both are non-transient. Do not infer from “bad data” that every error is UNIQUE, nor infer from `23505` that every JDBC driver uses the same code. Inspect **exception class + SQLState + vendor contract + schema**, preserve error information safely, **roll back the transaction properly**, do not retry constraint violations as-is, and do not treat a mock program as proof of real driver behavior.
