# Reading SQLSTATE, Error Codes, and Messages by DBMS

When an SQL statement fails, the database typically returns multiple pieces of information: an SQL status code, a DBMS-specific error code, a message, a severity level, a constraint name, affected table/column names, and sometimes the exact position where the error occurred. Reading these fields properly helps pinpoint root causes faster, separate data errors from syntax or connection failures, and decide whether to retry a transaction or fix the statement.

A message such as `duplicate key value violates unique constraint` describes what just happened, yet **structured error codes are the proper signal for programmatic error classification**. Messages can change across versions, drivers, locales, or configurations. Never build business logic by substring-matching error messages.

This lesson belongs to the **Testing and Debugging** chapter of **Database SQL**. It explains `SQLSTATE`, vendor error codes, and diagnostic messages; how to read errors in PostgreSQL, SQL Server, MySQL, SQLite, and Oracle; how to extract diagnostics in JDBC, Python, and PL/SQL; how to distinguish retryable errors from errors requiring fixes; and how to test, log, and handle errors without leaking sensitive data.

> **Principle:** use structured error codes for classification; use message, detail, hint, and context for investigation; always consult documentation for your exact DBMS, version, and driver. Never assume a vendor code or message wording carries the exact same meaning across every DBMS.

## 1. An SQL Error Can Have Multiple Layers of Information

When a statement fails, an application may catch an exception carrying several fields:

| Field | Meaning |
|---|---|
| `SQLSTATE` | Structured SQL status code, typically 5 characters |
| Vendor error code / native error number | DBMS- or driver-specific error code |
| Message | Short human-readable error description |
| Detail | Extra context, such as values or involved constraints |
| Hint | Suggested remediation, if provided by the DBMS |
| Severity / class | Severity level or error category per DBMS |
| Schema / table / column | Involved database objects, when supplied |
| Constraint | Violated constraint name |
| Position / line / procedure | Location or routine where the error occurred |
| Cause / next exception | Underlying cause or next exception in an exception chain |

Not every DBMS or driver populates every field. Some provide `SQLSTATE` without separate detail fields; others provide native error numbers and severity; some drivers bundle multiple errors into one exception or exception chain.

### 1.1. SQLSTATE Is Not the Message

PostgreSQL example:

~~~text
SQLSTATE: 23505
Message: duplicate key value violates unique constraint "customers_email_key"
Detail: Key (email)=(an@example.test) already exists.
~~~

`SQLSTATE` `23505` is `unique_violation` in PostgreSQL. The message describes the error; the detail pinpoints the exact duplicate key.

Programs should detect unique errors via `SQLSTATE` where supplied by the driver, while reserving message/detail for logs or controlled responses.

### 1.2. Vendor Code Is Not SQLSTATE

An error can carry:

~~~text
SQLSTATE: 23000
Native error code: 1062
Message: Duplicate entry ...
~~~

This is common in MySQL: `SQLSTATE` indicates the integrity constraint violation class; native code `1062` specifically identifies a duplicate entry.

Never compare `1062` against `SQLSTATE` `23505` as though they belong to the same code system. One is a MySQL native code; the other is a PostgreSQL `SQLSTATE`.

### 1.3. Messages Can Change

Messages change due to:

- DBMS or driver upgrades.
- Language and locale settings.
- How a DBMS phrases the same error condition.
- Table, column, constraint, and data values.
- Verbosity or detail-display configuration.

Consequently, code like this is brittle:

~~~java
if (exception.getMessage().contains("duplicate")) {
    // Treat as duplicate.
}
~~~

It breaks if messages switch languages, add prefixes, or reword phrasing. Use `SQLSTATE`/native codes and official diagnostic APIs instead.

## 2. SQLSTATE Structure

`SQLSTATE` is a structured status code, normally **5 alphanumeric characters**. The first two characters form the **class** (error group); the last three characters form the **subclass** (more specific condition).

~~~text
SQLSTATE = CC SSS
             |  |
             |  +-- Subclass: last three characters
             +----- Class: first two characters
~~~

Example:

~~~text
23505
^^
||
|+-- Class 23: integrity constraint violation
+--- Subclass 505: specific code defined by standard/DBMS
~~~

Codes may come from the SQL standard or DBMS-specific extensions. Not all DBMSs support the same code set, and not all drivers map errors identically.

### 2.1. Common SQLSTATE Classes

| Class | Group | General Meaning |
|---|---|---|
| 00 | Successful completion | Completed successfully |
| 01 | Warning | Warning |
| 02 | No data | No data or no rows found per context |
| 08 | Connection exception | Connection error |
| 0A | Feature not supported | Unsupported feature |
| 21 | Cardinality violation | Row/value count violation per context |
| 22 | Data exception | Data or type conversion error |
| 23 | Integrity constraint violation | Constraint violation |
| 24 | Invalid cursor state | Invalid cursor state |
| 25 | Invalid transaction state | Invalid transaction state |
| 28 | Invalid authorization specification | Invalid credentials or authorization |
| 2D | Invalid transaction termination | Invalid transaction termination |
| 40 | Transaction rollback | Transaction rolled back |
| 42 | Syntax error or access rule violation | Syntax or access privilege error |
| 53 | Insufficient resources | Out of resources |
| 54 | Program limit exceeded | System/program limit exceeded |
| 55 | Object not in prerequisite state | Object not in required state |
| 57 | Operator intervention | Operator intervention, cancel, or shutdown per context |
| 58 | System error | System error |
| HY | ODBC/driver-specific class | States defined by ODBC or drivers |

This is an orientation map. When handling a specific code, consult the official docs for your exact DBMS and driver.

### 2.2. Class 22 — Data Exception

Class 22 typically involves data values:

- Failed string-to-number conversion.
- Numeric value out of range for column type.
- String exceeding maximum length.
- Invalid date/time value.
- Division by zero or invalid arithmetic per context.

PostgreSQL examples:

| `SQLSTATE` | Common Name | Scenario |
|---|---|---|
| 22003 | `numeric_value_out_of_range` | Number exceeds type range |
| 22007 | `invalid_datetime_format` | Invalid datetime format |
| 22012 | `division_by_zero` | Division by zero |
| 22001 | `string_data_right_truncation` | String truncated / too long |
| 22P02 | `invalid_text_representation` | Text cannot parse as target type |

Subclass codes vary by DBMS; never blindly copy PostgreSQL codes to another engine.

### 2.3. Class 23 — Integrity Constraint Violation

This class covers:

- Duplicate `PRIMARY KEY` or `UNIQUE`.
- Invalid `FOREIGN KEY` reference.
- `NOT NULL` violation.
- Failed `CHECK` constraint.

Common `SQLSTATE`s in PostgreSQL:

| `SQLSTATE` | Name | Meaning |
|---|---|---|
| 23000 | `integrity_constraint_violation` | General class |
| 23502 | `not_null_violation` | Writing NULL into a `NOT NULL` column |
| 23503 | `foreign_key_violation` | Foreign key violation |
| 23505 | `unique_violation` | `UNIQUE` / `PRIMARY KEY` violation |
| 23514 | `check_violation` | `CHECK` violation |

Class 23 errors normally require fixing data or business handling. Retrying the exact same statement with the exact same data rarely helps.

### 2.4. Class 40 — Transaction Rollback

Typical scenarios:

- Serialization failure.
- Deadlock causing the DBMS to abort the transaction as victim.

PostgreSQL:

| `SQLSTATE` | Name | Meaning |
|---|---|---|
| 40001 | `serialization_failure` | Transaction cannot complete under isolation |
| 40P01 | `deadlock_detected` | Deadlock detected |

Both errors can usually be resolved by retrying **the entire transaction** under a bounded retry policy after rolling back and starting a fresh transaction.

### 2.5. Class 42 — Syntax / Access Rule Violation

Common PostgreSQL codes:

| `SQLSTATE` | Name | Scenario |
|---|---|---|
| 42601 | `syntax_error` | Invalid SQL syntax |
| 42P01 | `undefined_table` | Table/relation not found |
| 42703 | `undefined_column` | Column not found |
| 42501 | `insufficient_privilege` | Missing privilege |
| 42883 | `undefined_function` | No matching function found |

Class 42 errors require fixing SQL, schemas, `search_path`, or privileges. Retrying the same statement will not fix them.

### 2.6. Class 08 — Connection Exception

Class 08 indicates connection problems. PostgreSQL includes codes like `08000` (connection exception), `08003` (connection does not exist), and `08006` (connection failure).

When a connection drops, transaction outcome may be ambiguous to the application: the server may have committed while the response was lost, or it may have rolled back. Never blindly resend non-idempotent writes without idempotency protection.

## 3. Systematic Error-Reading Workflow

When a query fails, inspect details in order:

1. **Identify the operation:** which statement, endpoint/job, and transaction step failed?
2. **Read `SQLSTATE`:** which class and specific subclass?
3. **Read vendor code:** does the DBMS provide a more granular native code?
4. **Read message and detail:** which object, column, constraint, data type, or value is involved?
5. **Read location:** line, position, procedure, schema, table, column.
6. **Inspect exception chain:** root cause, next exception, or secondary rollback/close errors?
7. **Determine transaction state:** still active, aborted/rolled back, or connection lost?
8. **Choose action:** fix input, fix SQL/schema, handle conflict, roll back/retry, or escalate to operations.

### 3.1. Example: Reading a UNIQUE Error

Suppose PostgreSQL returns:

~~~text
ERROR: duplicate key value violates unique constraint "customers_email_key"
DETAIL: Key (email)=(an@example.test) already exists.
SQLSTATE: 23505
~~~

Interpretation:

- Class 23: integrity constraint violation.
- Subclass 505: unique violation.
- Constraint: `customers_email_key`.
- Column: `email`.
- Duplicate value: `an@example.test`.

Action:

- If email must be unique: return an appropriate conflict/validation error.
- If this is a create-or-update flow: consider `UPSERT` targeting the exact business key.
- If duplicates should never occur here: investigate retries, duplicate requests, race conditions, and write paths.
- Never retry the plain `INSERT` with the same email unchanged.

### 3.2. Example: Reading a Type-Conversion Error

~~~text
ERROR: invalid input syntax for type integer: "abc"
SQLSTATE: 22P02
~~~

Interpretation:

- Class 22: data exception.
- `SQLSTATE` `22P02` in PostgreSQL: invalid text representation for target type.
- Input `"abc"` cannot parse as an integer.

Action:

- Check validation at the API layer.
- Check parameter binding types and schema.
- Never catch the error and substitute `0`, as that corrupts data.
- Log the input error without logging unnecessary sensitive data.

### 3.3. Example: Reading a Multi-Row Scalar Subquery Error

A scalar subquery in PostgreSQL returning multiple rows triggers a cardinality violation. This signals that the query assumed a unique result while actual data holds multiple rows.

Action:

- Inspect filter conditions and unique keys.
- If business logic needs one row, define an explicit selection rule.
- If business logic allows multiple rows, use `IN`/`EXISTS`/`JOIN` or a list-returning query.
- Never add `LIMIT 1` merely to silence the error without defining semantics.

## 4. PostgreSQL: SQLSTATE, Message, Detail, and Hint

PostgreSQL provides stable `SQLSTATE`s for programmatic classification. Message, detail, and hint help developers investigate.

### 4.1. Common Diagnostic Fields

Example unique error:

~~~text
ERROR: duplicate key value violates unique constraint "customers_email_key"
DETAIL: Key (email)=(an@example.test) already exists.
SCHEMA NAME: public
TABLE NAME: customers
CONSTRAINT NAME: customers_email_key
SQLSTATE: 23505
~~~

Depending on client and driver, schema/table/constraint fields may arrive in a structured diagnostic object rather than printed inline as text.

Key fields:

- Severity: `ERROR`, `WARNING`, `NOTICE`, etc.
- `SQLSTATE`: classification code.
- Message: short description.
- Detail: supplementary context.
- Hint: remediation hint.
- Position / Internal position: offset inside the SQL or internal SQL string.
- Context: PL/pgSQL call stack.
- Schema/table/column/constraint: affected database objects.

### 4.2. Frequent PostgreSQL Errors

| `SQLSTATE` | Name | Example Cause |
|---|---|---|
| 23502 | `not_null_violation` | `INSERT` missing `NOT NULL` value |
| 23503 | `foreign_key_violation` | Referenced FK value does not exist |
| 23505 | `unique_violation` | Duplicate unique key |
| 23514 | `check_violation` | Value fails `CHECK` |
| 22P02 | `invalid_text_representation` | String cannot parse into target type |
| 22003 | `numeric_value_out_of_range` | Number exceeds type limits |
| 22012 | `division_by_zero` | Division by zero |
| 42601 | `syntax_error` | Syntax error |
| 42P01 | `undefined_table` | Wrong table/schema name |
| 42703 | `undefined_column` | Wrong column name |
| 42501 | `insufficient_privilege` | Missing privilege |
| 40001 | `serialization_failure` | Serialization conflict |
| 40P01 | `deadlock_detected` | Deadlock |
| 55P03 | `lock_not_available` | Requested lock unavailable |
| 57014 | `query_canceled` | Query canceled or timed out per context |
| 08006 | `connection_failure` | Connection failure |

These are PostgreSQL codes, not a universal table across all DBMSs.

### 4.3. Reading SQLSTATE in psql

In `psql`, display `SQLSTATE` on errors using the verbosity setting:

~~~sql
\set VERBOSITY verbose
SELECT 1 / 0;
~~~

Verbose mode prints `SQLSTATE` and diagnostic location. Exact verbosity options depend on `psql` version. In application code, read `SQLSTATE` from the driver rather than parsing terminal output.

### 4.4. PL/pgSQL: GET STACKED DIAGNOSTICS

Inside an exception handler, extract structured diagnostics:

~~~sql
DO $$
DECLARE
    v_state TEXT;
    v_message TEXT;
    v_detail TEXT;
    v_hint TEXT;
    v_constraint TEXT;
BEGIN
    INSERT INTO customers_lab(customer_id, customer_name, email)
    VALUES (2, 'Duplicate Binh', 'binh@example.test');
EXCEPTION
    WHEN OTHERS THEN
        GET STACKED DIAGNOSTICS
            v_state = RETURNED_SQLSTATE,
            v_message = MESSAGE_TEXT,
            v_detail = PG_EXCEPTION_DETAIL,
            v_hint = PG_EXCEPTION_HINT,
            v_constraint = CONSTRAINT_NAME;

        RAISE NOTICE 'SQLSTATE=%', v_state;
        RAISE NOTICE 'MESSAGE=%', v_message;
        RAISE NOTICE 'DETAIL=%', v_detail;
        RAISE NOTICE 'HINT=%', v_hint;
        RAISE NOTICE 'CONSTRAINT=%', v_constraint;
END;
$$;
~~~

This snippet assumes `customers_lab` already has `customer_id = 2` and email `binh@example.test`. Adjust the fixture if needed so a unique violation fires.

In production, never catch all errors merely to print `NOTICE` and continue as if nothing happened. Decide which errors are handled and which must be re-thrown via `RAISE` or propagated to the application.

### 4.5. Distinguishing SQL Errors from Transaction State Errors

PostgreSQL marks an active transaction as failed (aborted) after a statement error. Subsequent statements in that transaction are rejected until `ROLLBACK` or `ROLLBACK TO SAVEPOINT`.

Example:

~~~sql
BEGIN;

INSERT INTO customers_lab(customer_id, customer_name, email)
VALUES (2, 'Duplicate', 'binh@example.test');

SELECT 1;
~~~

If the `INSERT` hits a unique violation, the following `SELECT` fails inside the aborted transaction. You need:

~~~sql
ROLLBACK;
~~~

or, if a savepoint was created before the potentially failing statement:

~~~sql
BEGIN;
SAVEPOINT before_optional_insert;

-- Statement that may fail.

ROLLBACK TO SAVEPOINT before_optional_insert;
-- Transaction can proceed from the savepoint.
COMMIT;
~~~

Savepoints are useful when an expected failure is caught and handled intentionally. Never use them to mask programming bugs or proceed with inconsistent data.

## 5. SQL Server: Error Number, State, Severity, and SqlException

SQL Server typically formats errors like:

~~~text
Msg 2627, Level 14, State 1, Line 1
Violation of PRIMARY KEY constraint ...
~~~

Components:

- **Error number:** native error code, e.g., `2627`.
- **Severity/Level:** severity level.
- **State:** sub-state distinguishing different code paths raising the same error number.
- **Line:** line number of the error.
- **Procedure:** stored procedure name if applicable.
- **Message:** error description.

SQL Server's `State` field is **not SQLSTATE**. Never confuse the two similarly named fields.

### 5.1. Common SQL Server Error Numbers

| Error Number | Scenario |
|---:|---|
| 2601 | Duplicate key in unique index |
| 2627 | Violation of `PRIMARY KEY` or `UNIQUE` constraint |
| 547 | Violation of `FOREIGN KEY` or `CHECK` constraint |
| 515 | Cannot insert NULL into `NOT NULL` column |
| 207 | Invalid column name |
| 208 | Invalid object name |
| 245 | Data type conversion failure in certain contexts |
| 8115 | Arithmetic overflow |
| 1205 | Transaction chosen as deadlock victim |
| 1222 | Lock request timeout |
| 18456 | Login failed |
| 4060 | Cannot open requested database |

These are SQL Server native error numbers. Drivers may also expose a JDBC/ODBC `SQLState`, yet native error numbers must never be treated as `SQLSTATE`.

### 5.2. Reading SqlException in C#

~~~csharp
try
{
    using var command = new SqlCommand(
        "INSERT INTO dbo.Customers(Email) VALUES (@email)",
        connection);

    command.Parameters.AddWithValue("@email", email);
    command.ExecuteNonQuery();
}
catch (SqlException ex)
{
    foreach (SqlError error in ex.Errors)
    {
        Console.WriteLine($"Number: {error.Number}");
        Console.WriteLine($"State: {error.State}");
        Console.WriteLine($"Class: {error.Class}");
        Console.WriteLine($"Procedure: {error.Procedure}");
        Console.WriteLine($"Line: {error.LineNumber}");
        Console.WriteLine($"Message: {error.Message}");
    }

    throw;
}
~~~

A `SqlException` can hold multiple `SqlError` entries in `Errors`. Never assume an exception always contains just one error.

In production, classify using `error.Number`; never return verbatim database messages to clients. For example, `2601`/`2627` can map to a conflict response when business rules treat it as a duplicate.

### 5.3. TRY...CATCH and ERROR_* in T-SQL

~~~sql
BEGIN TRY
    INSERT INTO dbo.Customers(Email)
    VALUES ('existing@example.test');
END TRY
BEGIN CATCH
    SELECT
        ERROR_NUMBER() AS error_number,
        ERROR_SEVERITY() AS error_severity,
        ERROR_STATE() AS error_state,
        ERROR_PROCEDURE() AS error_procedure,
        ERROR_LINE() AS error_line,
        ERROR_MESSAGE() AS error_message;
END CATCH;
~~~

The `ERROR_*` functions read error details inside `CATCH`. When transactions may need rollback, check `XACT_STATE()` and act according to your transaction policy.

### 5.4. Deadlocks and Retries

Error `1205` indicates the transaction was chosen as a deadlock victim. After rolling back the transaction, the application can retry **the entire unit of work** with bounded attempts and backoff.

Never replay only the last statement once the transaction rolled back. Ensure external side effects (emails, API calls, messages) are protected by an outbox or idempotency so they do not fire twice.

## 6. MySQL: SQLSTATE and Native Error Number

MySQL typically returns both:

- `SQLSTATE`, e.g., `23000`.
- Error number, e.g., `1062`.
- Message.

Example:

~~~text
ERROR 1062 (23000): Duplicate entry 'an@example.test' for key 'customers.email'
~~~

`1062` is the MySQL native code; `23000` is the integrity constraint violation `SQLSTATE` class.

### 6.1. Common MySQL Codes

| Error Number | Common `SQLSTATE` | Scenario |
|---:|---|---|
| 1062 | 23000 | Duplicate entry |
| 1452 | 23000 | Cannot add child row due to FK |
| 1451 | 23000 | Cannot delete/update referenced parent row |
| 1048 | 23000 | Column cannot be NULL |
| 1366 | 22007 or context/version-specific | Incorrect value / conversion |
| 1054 | 42S22 | Unknown column |
| 1146 | 42S02 | Table doesn't exist |
| 1064 | 42000 | Syntax error |
| 1213 | 40001 | Deadlock |
| 1205 | HY000 | Lock wait timeout |
| 1045 | 28000 | Access denied |
| 2006 | HY000 | MySQL server has gone away |
| 2013 | HY000 | Lost connection during query |

Specific `SQLSTATE` mappings can depend on error type and version. Verify against documentation for your MySQL version and connector.

### 6.2. Reading Errors in Python mysql-connector

~~~python
import mysql.connector

try:
    cursor.execute(
        "INSERT INTO customers(email) VALUES (%s)",
        (email,),
    )
    connection.commit()
except mysql.connector.Error as exc:
    print("errno:", exc.errno)
    print("sqlstate:", exc.sqlstate)
    print("message:", exc.msg)
    connection.rollback()
    raise
~~~

Attribute names depend on the connector. Other Python drivers use different attribute names; consult driver documentation rather than assuming all DB-API exceptions expose identical attributes.

### 6.3. MySQL Warnings Differ from Errors

MySQL distinguishes warnings from errors. A statement can complete while emitting warnings, such as implicit conversions or data truncation depending on `sql_mode`. Applications must know their `sql_mode` and data policy to decide whether warnings are acceptable.

Inspect warnings in a client with:

~~~sql
SHOW WARNINGS;
~~~

Never ignore warnings in environments where truncation or implicit conversion could corrupt business data.

## 7. SQLite: Primary Result Codes and Extended Result Codes

SQLite uses its own result-code system. Base primary codes cover broad categories; extended result codes provide finer causes.

### 7.1. Common Result Codes

| Code / Name | Meaning |
|---|---|
| `SQLITE_OK` (0) | Success |
| `SQLITE_ERROR` (1) | Generic SQL error |
| `SQLITE_BUSY` (5) | Database busy, cannot acquire access immediately |
| `SQLITE_LOCKED` (6) | Lock conflict |
| `SQLITE_NOMEM` (7) | Out of memory |
| `SQLITE_READONLY` (8) | Attempted write on read-only database |
| `SQLITE_IOERR` (10) | Disk I/O error |
| `SQLITE_CORRUPT` (11) | Database image may be malformed |
| `SQLITE_CONSTRAINT` (19) | Constraint violation |
| `SQLITE_MISMATCH` (20) | Data type mismatch per context |

Common extended constraint codes:

| Extended Code / Name | Meaning |
|---|---|
| `SQLITE_CONSTRAINT_CHECK` (275) | `CHECK` constraint |
| `SQLITE_CONSTRAINT_FOREIGNKEY` (787) | Foreign key |
| `SQLITE_CONSTRAINT_NOTNULL` (1299) | `NOT NULL` |
| `SQLITE_CONSTRAINT_PRIMARYKEY` (1555) | Primary key |
| `SQLITE_CONSTRAINT_UNIQUE` (2067) | `UNIQUE` |

Numeric extended values follow standard SQLite definitions; prefer library/driver constants over hardcoded numbers when available.

### 7.2. Reading Errors in Python sqlite3

On modern Python versions supporting sqlite3 exception error attributes:

~~~python
import sqlite3

try:
    cursor.execute(
        "INSERT INTO customers(email) VALUES (?)",
        (email,),
    )
    connection.commit()
except sqlite3.IntegrityError as exc:
    print("message:", exc)
    print("sqlite_errorcode:", getattr(exc, "sqlite_errorcode", None))
    print("sqlite_errorname:", getattr(exc, "sqlite_errorname", None))
    connection.rollback()
    raise
except sqlite3.DatabaseError:
    connection.rollback()
    raise
~~~

`sqlite_errorcode` and `sqlite_errorname` were added in Python 3.11. Use `getattr` or version checks when supporting older runtimes.

### 7.3. BUSY and LOCKED Are Different

`SQLITE_BUSY` usually means another connection holds a lock preventing the current operation from proceeding immediately. `SQLITE_LOCKED` involves another lock conflict, commonly within the same connection or shared cache depending on context.

Bounded retries can help for `BUSY`, provided you understand transaction modes, busy timeouts, and journal modes. Never loop indefinitely or sleep arbitrarily. `LOCKED` often requires fixing connection/cursor usage or transaction structure rather than retrying.

## 8. Oracle: ORA Error Codes, SQLCODE, and SQLERRM

Oracle typically reports errors with codes like:

~~~text
ORA-00001: unique constraint (...) violated
~~~

This is an **Oracle error number/code**, not `SQLSTATE`. In PL/SQL:

- `SQLCODE` returns the numeric error code of the current exception.
- `SQLERRM` returns the error message.
- Named exceptions such as `DUP_VAL_ON_INDEX` can be caught directly.

### 8.1. Common ORA Codes

| ORA Code | Meaning |
|---|---|
| `ORA-00001` | Unique constraint/index violated |
| `ORA-02291` | Parent key not found for foreign key |
| `ORA-02292` | Cannot delete parent because child records exist |
| `ORA-01400` | Cannot insert NULL into `NOT NULL` column |
| `ORA-01403` | `NO_DATA_FOUND` in PL/SQL |
| `ORA-00904` | Invalid identifier |
| `ORA-00942` | Table or view does not exist or lacks access |
| `ORA-01722` | Invalid number |
| `ORA-00060` | Deadlock detected |
| `ORA-08177` | Cannot serialize access for this transaction |

`ORA-00942` can occur either when the object does not exist or when the user lacks privileges, depending on context; never deduce a single cause solely from the message.

### 8.2. PL/SQL: SQLCODE and SQLERRM

~~~sql
DECLARE
    v_code NUMBER;
    v_message VARCHAR2(4000);
BEGIN
    INSERT INTO customers(email)
    VALUES ('existing@example.test');
EXCEPTION
    WHEN DUP_VAL_ON_INDEX THEN
        v_code := SQLCODE;
        v_message := SQLERRM;
        DBMS_OUTPUT.PUT_LINE('Code: ' || v_code);
        DBMS_OUTPUT.PUT_LINE('Message: ' || v_message);
        RAISE;
    WHEN OTHERS THEN
        v_code := SQLCODE;
        v_message := SQLERRM;
        DBMS_OUTPUT.PUT_LINE('Unexpected error: ' || v_code);
        RAISE;
END;
/
~~~

`DUP_VAL_ON_INDEX` is the named exception for duplicate violations. When catching `OTHERS`, usually log and re-`RAISE` unless handling specifically; swallowing exceptions tricks callers into thinking the operation succeeded.

### 8.3. Reading Stack and Backtrace

In PL/SQL, `DBMS_UTILITY.FORMAT_ERROR_STACK` and `FORMAT_ERROR_BACKTRACE` expose stack and backtrace details for diagnostics. Manage access carefully and avoid exposing raw internal details to end clients.

## 9. Quick Comparison Across DBMSs

| DBMS | Primary Code Typically Used | How to Read |
|---|---|---|
| PostgreSQL | 5-character `SQLSTATE` | JDBC `getSQLState`, PG JDBC server error fields, PL/pgSQL `GET STACKED DIAGNOSTICS` |
| SQL Server | Native error number + severity + state | `SqlException.Errors`, `ERROR_NUMBER`/`SEVERITY`/`STATE`/`MESSAGE` |
| MySQL | Native error number + `SQLSTATE` | Connector attributes, client error output |
| SQLite | Primary/extended result code | `sqlite3` exception attributes or API result code |
| Oracle | `ORA-nnnnn`, `SQLCODE`/`SQLERRM` | PL/SQL exceptions, JDBC vendor code/message |

**Never compare codes across different engines directly.** For example:

- PostgreSQL `23505`.
- MySQL `1062`.
- SQL Server `2627`.
- SQLite `SQLITE_CONSTRAINT_UNIQUE`.
- Oracle `ORA-00001`.

All five relate to duplicate/unique violations, yet belong to different code systems with differing nuances. Multi-DBMS applications should build a per-driver/per-DBMS error-mapping layer rather than guessing meaning from one raw integer.

## 10. JDBC: Reading SQLException Properly

JDBC exposes key diagnostic methods:

- `getSQLState()`: `SQLSTATE` if supplied by the driver.
- `getErrorCode()`: vendor-specific error code.
- `getMessage()`: message text.
- `getNextException()`: next `SQLException` in the chain.
- `getCause()`: underlying `Throwable` cause chain.

### 10.1. Printing the Entire SQLException Chain

~~~java
try {
    statement.executeUpdate(sql);
} catch (SQLException ex) {
    for (SQLException current = ex;
         current != null;
         current = current.getNextException()) {

        System.err.println("SQLState: " + current.getSQLState());
        System.err.println("Vendor code: " + current.getErrorCode());
        System.err.println("Message: " + current.getMessage());
    }

    throw ex;
}
~~~

Some drivers populate the cause chain, the next-exception chain, or both. For complete diagnostics, traverse both per driver guidance while guarding against cycles if a buggy driver forms loops.

### 10.2. Classifying Duplicates via SQLSTATE

PostgreSQL over JDBC example:

~~~java
try {
    insertCustomer(email);
} catch (SQLException ex) {
    if ("23505".equals(ex.getSQLState())) {
        throw new DuplicateEmailException(email, ex);
    }
    throw ex;
}
~~~

This example targets PostgreSQL. Do not check only `SQLSTATE` `"23505"` if the application also runs on other DBMSs whose drivers map different codes.

### 10.3. SQLTransientException and SQLIntegrityConstraintViolationException

JDBC defines semantic exception subclasses:

- `SQLTransientException`: potentially transient error, may be retryable under right conditions.
- `SQLNonTransientException`: error unlikely to succeed if retried unchanged.
- `SQLRecoverableException`: potentially recoverable after closing/reopening the connection per driver.
- `SQLIntegrityConstraintViolationException`: integrity constraint violation.

Drivers do not always map every error to the exact same subclass. Pair `SQLSTATE`/native codes and driver docs with exception types; never rely solely on the exception class.

### 10.4. Batch Errors

When calling `executeBatch()`, JDBC may throw `BatchUpdateException`. Inspect:

- `getUpdateCounts()`: affected row counts per batch item, depending on driver and error state.
- `getNextException()`: chained errors.
- `getSQLState()` / `getErrorCode()`: error codes.

Never assume a failing batch always commits prior items or always rolls back everything identically. Transaction mode, driver, and DBMS determine actual behavior. For atomicity, run batches inside an explicit transaction and roll back on failure.

## 11. Python: Exception Classes, SQLSTATE, and Native Codes

DB-API defines a standard exception hierarchy:

- `Warning`
- `Error`
- `InterfaceError`
- `DatabaseError`
- `DataError`
- `OperationalError`
- `IntegrityError`
- `InternalError`
- `ProgrammingError`
- `NotSupportedError`

Individual drivers may attach `SQLSTATE` or native code attributes.

### 11.1. Catching Exceptions by Category

~~~python
try:
    cursor.execute(
        "INSERT INTO customers(email) VALUES (?)",
        (email,),
    )
    connection.commit()
except sqlite3.IntegrityError:
    connection.rollback()
    # Handle conflict/constraint per business rules.
    raise
except sqlite3.OperationalError:
    connection.rollback()
    # Investigate locks, connections, or operational failures.
    raise
except sqlite3.DatabaseError:
    connection.rollback()
    raise
~~~

This is an SQLite example. With `psycopg` or `mysql-connector`, import and catch that driver's exception classes.

### 11.2. psycopg: Extracting SQLSTATE and Diagnostics

With `psycopg`:

~~~python
try:
    cursor.execute(
        "INSERT INTO customers(email) VALUES (%s)",
        (email,),
    )
except Exception as exc:
    sqlstate = getattr(exc, "sqlstate", None)
    diag = getattr(exc, "diag", None)

    print("SQLSTATE:", sqlstate)
    if diag is not None:
        print("message:", getattr(diag, "message_primary", None))
        print("detail:", getattr(diag, "message_detail", None))
        print("hint:", getattr(diag, "message_hint", None))
        print("schema:", getattr(diag, "schema_name", None))
        print("table:", getattr(diag, "table_name", None))
        print("column:", getattr(diag, "column_name", None))
        print("constraint:", getattr(diag, "constraint_name", None))
    raise
~~~

This illustrates accessing `psycopg` diagnostic fields. Attribute names/APIs can differ between `psycopg` 2 and 3; check your actual driver docs. In production, use a structured logger instead of `print`.

### 11.3. Never Catch Broad Exceptions and Swallow Errors

Avoid:

~~~python
try:
    cursor.execute(sql, params)
except Exception:
    return []
~~~

This turns syntax errors, permission denials, lost connections, and constraint violations into "no data found." It hides real bugs and corrupts API outputs.

Catch only error classes your application handles intentionally. Unknown errors must propagate or route to a global error handler.

## 12. Classifying Errors: Fix Data, Fix Code, Retry, or Stop?

Not every database error should be retried. Classify based on `SQLSTATE`, vendor code, transaction state, and business context.

### 12.1. Input or Data Errors — Usually Do Not Retry

Examples:

- Value cannot parse into integer/date.
- String exceeds length limit.
- `NOT NULL` or `CHECK` violated by user input.
- Foreign key does not exist.

Action:

- Inspect and validate input.
- Return an appropriate 4xx error when caused by client input.
- Do not replay the exact statement with the exact same bad data.
- Keep enough diagnostic detail to investigate without exposing internal schemas to clients.

### 12.2. Constraint Errors — Handle per Business Rules

A duplicate can stem from:

- User submitting duplicate data needing a conflict error.
- Request retry after a timeout.
- Two concurrent requests creating the same resource.
- Flawed key or idempotency design.

Never automatically treat every duplicate as success. When create-or-update is allowed, use `UPSERT` with an explicit conflict target. When duplicates must be rejected, map to a conflict response.

### 12.3. Syntax / Schema / Privilege Errors — Fix Config or Code

Examples:

- Syntax error.
- Undefined table/column.
- Permission denied.
- Feature not supported.

Retrying the same SQL will not help. Inspect migrations, schema `search_path`, role grants, DBMS version, and SQL dialect.

### 12.4. Transient Transaction Errors — Retry Entire Transaction

PostgreSQL examples:

- `40001` `serialization_failure`.
- `40P01` `deadlock_detected`.

SQL Server:

- `1205` deadlock victim.

MySQL:

- `1213` deadlock.

Action:

1. Roll back the failed transaction.
2. Wait with jittered backoff.
3. Start a fresh transaction.
4. Re-execute the entire unit of work.
5. Enforce a retry cap and record metrics.

Never retry indefinitely. If the same transaction deadlocks repeatedly, inspect lock acquisition order, indexes, and transaction scope.

### 12.5. Lock Timeouts and Lock Conflicts

A lock timeout may be retryable, yet often signals another transaction holding locks too long. Check:

- Which transaction holds the lock?
- Are long-running transactions stuck open?
- Are threads acquiring locks in inconsistent order?
- Are `UPDATE`/`DELETE` predicates missing indexes and locking extra rows?
- Is the timeout unrealistically short for the workload?

Unbounded retries only lengthen lock queues.

### 12.6. Connection Errors and Ambiguous Commit Outcomes

If a connection drops mid-`COMMIT`, the application may not know whether the server committed or rolled back. Never blindly resend non-idempotent writes.

Solutions:

- Idempotency keys backed by a `UNIQUE` constraint.
- Recording request/event IDs in the same transaction as business writes.
- Transactional outbox for external side effects.
- Querying state by business key before retrying.
- Designing APIs so client retries are safe.

### 12.7. Resource and System Failures

Out-of-memory, disk full, I/O errors, database shutdown, or corruption require severity-based triage. Some transient outages recover; others require operator intervention. Do not lump all of them into routine application retries.

## 13. Transaction State After an Error

Reading `SQLSTATE` alone is not enough; know whether the transaction remains usable.

### 13.1. PostgreSQL

After a statement error inside a transaction, the transaction usually enters an aborted state. Subsequent commands fail until `ROLLBACK` or `ROLLBACK TO SAVEPOINT`.

### 13.2. SQL Server

After an error, a transaction may remain committable, require rollback, or become uncommittable. Check `XACT_STATE()` in T-SQL:

- `1`: active and committable/rollbackable.
- `-1`: uncommittable, can only roll back.
- `0`: no active user transaction.

Example:

~~~sql
BEGIN TRY
    BEGIN TRANSACTION;

    -- Database operations.

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;
END CATCH;
~~~

### 13.3. MySQL

Transaction behavior depends on storage engine and error type. In InnoDB, many statement errors roll back only the single statement, while deadlocks roll back the entire transaction; lock wait timeouts often behave differently depending on configuration. Never assume all errors always roll back the whole transaction or roll back nothing.

### 13.4. SQLite

Some errors roll back a statement while others require handling at the transaction or connection level. `BUSY`/`LOCKED` vs. I/O/corruption errors should not share one generic handler.

### 13.5. Application Rules

After an error:

1. Check transaction state per driver/DBMS.
2. Roll back whenever the transaction cannot continue or business rules abort it.
3. Retry only after terminating the failed transaction and starting a new one.
4. Never return a connection in an unknown state to the pool.
5. If the failure occurred during commit with an unknown outcome, verify idempotency before resending.

## 14. Logging SQL Errors Safely

Logs must hold enough context to diagnose issues without leaking secrets or personal data.

### 14.1. Fields to Log

- Timestamp and correlation/request ID.
- Service, endpoint, or job name.
- Relevant DBMS, driver, and versions.
- Operation name or query fingerprint.
- `SQLSTATE` and vendor code.
- Exception class.
- Transaction/retry attempt number.
- Constraint/table/column names if permitted by policy.
- Duration and connection pool state where helpful.

### 14.2. Fields to Mask or Exclude

- Passwords, access tokens, API keys.
- Connection strings containing credentials.
- PII or customer payload contents.
- Raw bind parameters when they contain sensitive values.
- Raw SQL with interpolated literals.
- Detail messages exposing emails, account numbers, or identifiers.

Not every error message/detail is safe for centralized logs. Apply redaction aligned with data classification and log access controls.

### 14.3. Structured Logging

Example JSON log with sensitive values redacted:

~~~json
{
  "event": "database_query_failed",
  "request_id": "req-8f31",
  "operation": "create_customer",
  "dbms": "PostgreSQL",
  "sqlstate": "23505",
  "constraint": "customers_email_key",
  "retryable": false,
  "attempt": 1
}
~~~

Omit real email addresses or full raw exception details when unnecessary. If details must be retained for debugging, enforce strict access control and retention limits.

### 14.4. Do Not Log Messages While Dropping Error Codes

A log entry reading only:

~~~text
Database error: duplicate key
~~~

cannot separate unique violations, foreign keys, or other failures. Log `SQLSTATE`/vendor codes alongside controlled messages.

## 15. Never Return Raw Internal Errors to End Users

Database error messages can leak:

- Table, schema, column, index, and constraint names.
- Portions of actual stored data.
- Query structure and internal code paths.
- Host, user, or configuration details.

APIs should map errors to product-contract responses:

| Error Category | Appropriate API Response |
|---|---|
| Invalid input | 400 or 422 |
| Resource not found | 404 |
| Business duplicate / conflict | 409 |
| Unauthenticated / unauthorized | 401 / 403 per context |
| Transient / DB unavailable | 503 or appropriate system error |
| Unexpected internal SQL error | 500 with request ID |

Never mechanically map every Class 23 error to 409 when some stem from internal bugs or bad internal data. Inspect the specific operation and constraint.

## 16. Testing Errors Intentionally

A thorough database test suite verifies both happy paths and expected failures.

### 16.1. Create Constraint Fixtures

PostgreSQL:

~~~sql
CREATE TABLE error_lab_customers (
    customer_id INTEGER PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    age INTEGER CHECK (age >= 18)
);

CREATE TABLE error_lab_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES error_lab_customers(customer_id)
);
~~~

### 16.2. Testing Duplicate Key

~~~sql
INSERT INTO error_lab_customers VALUES (1, 'a@example.test', 25);
INSERT INTO error_lab_customers VALUES (2, 'a@example.test', 30);
~~~

The second statement raises a unique violation. Assert `SQLSTATE` `23505` and the matching constraint.

### 16.3. Testing Foreign Key

~~~sql
INSERT INTO error_lab_orders VALUES (10, 999);
~~~

Without customer 999, PostgreSQL raises `foreign_key_violation` (`23503`).

### 16.4. Testing NOT NULL and CHECK

~~~sql
INSERT INTO error_lab_customers(customer_id, email, age)
VALUES (3, NULL, 25);

INSERT INTO error_lab_customers(customer_id, email, age)
VALUES (4, 'b@example.test', 12);
~~~

The first violates `NOT NULL` (`23502`); the second violates `CHECK` (`23514`).

### 16.5. Testing Type Conversion Errors

~~~sql
SELECT 'abc'::INTEGER;
~~~

PostgreSQL raises `invalid_text_representation` (`22P02`).

### 16.6. Testing Syntax Errors

~~~sql
SELEC 1;
~~~

PostgreSQL raises `syntax_error` (`42601`). Never couple tests to exact full message text; assert `SQLSTATE` and essential conditions.

### 16.7. Testing Privilege Errors

Create a test role lacking `SELECT` privilege on the table and run a query. Verify `insufficient_privilege` (`42501`) in PostgreSQL. Run privilege tests in an isolated test database where roles and grants are controlled.

## 17. Writing Automated Tests for Errors

### 17.1. Asserting SQLSTATE in Java

~~~java
SQLException error = assertThrows(
    SQLException.class,
    () -> repository.insertCustomer("a@example.test")
);

assertEquals("23505", error.getSQLState());
~~~

This example targets PostgreSQL JDBC. On other drivers, `SQLSTATE` or exception subclasses may differ.

### 17.2. Asserting Vendor Code and SQLSTATE Separately

~~~java
assertEquals("23000", error.getSQLState());
assertEquals(1062, error.getErrorCode());
~~~

Example for a MySQL driver with matching mappings. Never reuse these assertions on PostgreSQL.

### 17.3. Testing Python Exceptions

~~~python
with pytest.raises(sqlite3.IntegrityError) as captured:
    cursor.execute(
        "INSERT INTO customers(email) VALUES (?)",
        ("a@example.test",),
    )

error = captured.value
assert error.sqlite_errorname in {
    "SQLITE_CONSTRAINT_UNIQUE",
    "SQLITE_CONSTRAINT_PRIMARYKEY",
}
~~~

This assumes the fixture already contains the duplicate email/key and Python provides `sqlite_errorname`. Adjust expected codes to match the triggered constraint.

### 17.4. Avoid Asserting Full Messages Unnecessarily

A test like:

~~~java
assertEquals(
    "duplicate key value violates unique constraint ...",
    error.getMessage()
);
~~~

is overly brittle. Assert `SQLSTATE`/vendor code, exception type, constraint name if exposed separately by the driver, and post-error data state.

### 17.5. Checking Transaction State After Errors

Tests should verify:

- Did the transaction become aborted?
- Does the connection require rollback before reuse?
- Does rolling back to a savepoint recover the transaction?
- Is the connection returned to the pool in a clean state?
- Do retries produce duplicate side effects?

## 18. Retry Policy: Bounds and Idempotency

Retries are valid only when the error is likely transient and the operation can be re-executed safely.

### 18.1. Backoff with Jitter

An illustrative policy:

~~~text
attempt 1: run immediately
attempt 2: wait ~100 ms + jitter
attempt 3: wait ~250 ms + jitter
attempt 4: wait ~500 ms + jitter
Then stop and fail
~~~

This is an example only, not universal tuning. Pick limits according to latency budgets, lock durations, timeouts, and operation criticality.

### 18.2. Retry the Whole Transaction

When a transaction hits serialization failure or deadlock, roll back and re-run the entire read-compute-write flow. Retrying only the final statement can use stale snapshot reads and break correctness.

### 18.3. Idempotency Keys

Example request-tracking table:

~~~sql
CREATE TABLE processed_requests (
    request_id UUID PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

Inside the same transaction, the application inserts `request_id` here alongside business writes. `UNIQUE` `request_id` prevents applying the same request twice when the flow is designed properly.

Idempotency keys alone do not protect external side effects outside the transaction; pair with an outbox or coordination mechanism.

### 18.4. Never Retry Permanent Errors

Never retry endlessly on:

- Syntax errors.
- Undefined tables/columns.
- Invalid inputs.
- Data-driven `NOT NULL`/`CHECK`/`FOREIGN KEY` violations.
- Permission denied.
- Feature not supported.

Retrying them only adds load and log noise.

## 19. Diagnosing Errors in Production

When an error occurs in production:

1. Grab the request/correlation ID.
2. Locate logs containing `SQLSTATE` and vendor codes.
3. Identify DBMS, version, and driver.
4. Identify the operation / query fingerprint.
5. Inspect transaction and retry attempts.
6. Check schema migrations, constraints, and privileges.
7. Check locks, connection pools, and resources if operational.
8. Correlate error onset with deployments or data changes.
9. Reproduce in a test environment with minimal fixtures.
10. Add a regression test asserting both error code and data state.

### 19.1. When Seeing a Duplicate Violation

Check:

- Was the request submitted twice?
- Did the client retry after a timeout?
- Did two workers process the same event?
- Is the unique key properly scoped per tenant?
- Is an `UPSERT` or idempotency key needed?
- Did a recent migration add a new constraint?

### 19.2. When Seeing a Foreign Key Violation

Check:

- Was the parent row created yet?
- Do IDs belong to the right tenant/schema?
- Is parent-child insert order right?
- Did another transaction delete the parent concurrently?
- Does the FK point to the right column and schema?

### 19.3. When Seeing Undefined Table / Column

Check:

- Did migrations run in this environment?
- Are schema names and `search_path` right?
- Are identifiers case-sensitive due to quoting?
- Is the application connected to the right database?
- Did new application code roll out ahead of migrations?

### 19.4. When Seeing Deadlocks or Lock Timeouts

Check:

- How long do transactions hold locks?
- In what order do code paths acquire locks?
- Is a query missing an index and locking extra rows?
- Are transactions staying open waiting on network/user input?
- Are batch updates/deletes overly large?

## 20. Error-Handling Decision Matrix

| Error Category | First Action | Retry? |
|---|---|---|
| Syntax / undefined object | Fix SQL, schema, or migrations | No |
| Invalid input / conversion | Validate and fix input data | No |
| Unique / FK / NOT NULL / CHECK | Handle conflict or fix data | Usually no |
| Serialization failure | Roll back and re-run transaction | Yes, bounded |
| Deadlock | Roll back, review lock order, retry transaction | Yes, bounded |
| Lock timeout / `BUSY` | Inspect locks and timeouts; backoff if appropriate | Conditional |
| Connection lost | Verify commit status and idempotency | Never blindly |
| Permission denied | Fix grants or connection identity | No |
| Resource / system failure | Check DB health and operations | Depends on root cause |

## 21. Checklist for Reading an SQL Error

When capturing an error, record:

- DBMS, version, and driver version.
- Operation name and request ID.
- `SQLSTATE` if available.
- Native/vendor error number if available.
- Exception type/class.
- Severity/state/line/procedure if provided by the DBMS.
- Message, detail, hint, and constraint/object fields per log policy.
- Transaction state and connection state.
- Retry attempt count and rollback outcome.
- Action taken and final data state.

When writing code:

- Classify via structured codes, never parse messages.
- Handle each error category intentionally.
- Never swallow unfamiliar exceptions.
- Roll back transactions when needed.
- Never return raw database messages to clients.
- Redact bind values and credentials from logs.
- Retry only transient errors when operations are idempotent or protected.
- Test constraint, type, syntax, privilege, lock, and connection errors in appropriate environments.

## 22. Practice Exercises with Answers

### Exercise 1 — How many characters is SQLSTATE?

**Answer:** Typically 5 characters; the first two are the class, and the last three are the subclass.

### Exercise 2 — What does Class 23 represent?

**Answer:** Integrity constraint violation—such as `UNIQUE`, `PRIMARY KEY`, `FOREIGN KEY`, `NOT NULL`, or `CHECK`.

### Exercise 3 — PostgreSQL 23505

**Answer:** `unique_violation`.

### Exercise 4 — PostgreSQL 23503

**Answer:** `foreign_key_violation`.

### Exercise 5 — PostgreSQL 23502

**Answer:** `not_null_violation`.

### Exercise 6 — PostgreSQL 22P02

**Answer:** `invalid_text_representation`, e.g., string `'abc'` failing to parse as an integer.

### Exercise 7 — PostgreSQL 42601

**Answer:** `syntax_error`.

### Exercise 8 — PostgreSQL 40001

**Answer:** `serialization_failure`; typically roll back and retry the entire transaction per policy.

### Exercise 9 — PostgreSQL 40P01

**Answer:** `deadlock_detected`.

### Exercise 10 — SQL Server 2627

**Answer:** Violation of `PRIMARY KEY` or `UNIQUE` constraint.

### Exercise 11 — Is SQL Server State the same as SQLSTATE?

**Answer:** No. `State` is a secondary sub-state field in SQL Server error info; `SQLSTATE` is the 5-character SQL status code.

### Exercise 12 — SQL Server 1205

**Answer:** Transaction chosen as deadlock victim.

### Exercise 13 — MySQL 1062

**Answer:** Duplicate entry; typically paired with `SQLSTATE` `23000`.

### Exercise 14 — MySQL 1213

**Answer:** Deadlock; typically paired with `SQLSTATE` `40001`.

### Exercise 15 — MySQL 1146

**Answer:** Table doesn't exist, typically `SQLSTATE` `42S02`.

### Exercise 16 — SQLite SQLITE_CONSTRAINT_UNIQUE

**Answer:** `UNIQUE` constraint violation; an extended result code under the constraint category.

### Exercise 17 — SQLite BUSY

**Answer:** Database busy; may require waiting or bounded retries depending on transaction mode and configuration.

### Exercise 18 — Oracle ORA-00001

**Answer:** Unique constraint/index violated.

### Exercise 19 — Oracle ORA-01403

**Answer:** `NO_DATA_FOUND` in PL/SQL.

### Exercise 20 — Oracle SQLCODE and SQLERRM

**Answer:** `SQLCODE` returns the numeric error code; `SQLERRM` returns the error message of the current exception.

### Exercise 21 — Why avoid parsing error messages?

**Answer:** Messages can change across versions, drivers, locales, and object names; structured codes are far more stable for classification.

### Exercise 22 — How do vendor codes differ from SQLSTATE?

**Answer:** `SQLSTATE` is a structured SQL/driver status code; vendor codes are DBMS/driver-specific codes. Never compare the two code systems directly.

### Exercise 23 — Where do you get SQLSTATE in JDBC?

**Answer:** `SQLException.getSQLState()`; native code via `getErrorCode()`; chained exceptions via `getNextException()`.

### Exercise 24 — Can one SQLException hold multiple errors?

**Answer:** Yes. Traverse `getNextException()` and inspect the cause chain per driver.

### Exercise 25 — Does Python DB-API define one universal SQLSTATE attribute across all drivers?

**Answer:** No. DB-API defines exception categories; `SQLSTATE`/native code attributes vary by driver.

### Exercise 26 — What happens after a PostgreSQL statement error inside a transaction?

**Answer:** The transaction typically enters an aborted state; `ROLLBACK` or `ROLLBACK TO SAVEPOINT` is required before continuing.

### Exercise 27 — After a deadlock, should you retry the statement or the transaction?

**Answer:** Roll back and retry the entire transaction with bounds and backoff, because earlier reads and calculations may no longer be valid.

### Exercise 28 — Connection dropped during COMMIT

**Answer:** Commit outcome may be ambiguous. Check state via idempotency key before resending writes.

### Exercise 29 — Is a duplicate error always an HTTP 500?

**Answer:** No. If it is a business conflict, the API may return 409 or an appropriate domain response. Check the exact constraint and operation.

### Exercise 30 — Should raw SQL messages be returned to clients?

**Answer:** No. Messages can leak schemas, data, or internal structure. Return a safe message with a request ID.

## 23. Quick Reference Table

| Question | How to Read |
|---|---|
| What is `SQLSTATE`? | 5-char status code: 2-char class + 3-char subclass |
| Class 22 | Data exception |
| Class 23 | Integrity constraint violation |
| Class 40 | Transaction rollback |
| Class 42 | Syntax/access rule violation |
| PostgreSQL duplicate | `23505` |
| PostgreSQL foreign key | `23503` |
| PostgreSQL serialization | `40001` |
| SQL Server duplicate | `2601` or `2627` |
| SQL Server deadlock | `1205` |
| MySQL duplicate | Native `1062`, `SQLSTATE` typically `23000` |
| MySQL deadlock | Native `1213`, `SQLSTATE` typically `40001` |
| SQLite constraint | `SQLITE_CONSTRAINT` and extended codes |
| Oracle duplicate | `ORA-00001` |
| JDBC `SQLSTATE` | `SQLException.getSQLState()` |
| JDBC vendor code | `SQLException.getErrorCode()` |
| PL/pgSQL diagnostics | `GET STACKED DIAGNOSTICS` |
| T-SQL diagnostics | `ERROR_NUMBER()`, `ERROR_MESSAGE()`, `XACT_STATE()` |
| PL/SQL diagnostics | `SQLCODE`, `SQLERRM`, error stack/backtrace |
| Retries | Transient errors only, roll back and re-run transaction when safe |
| Logging | Structured codes, request ID, sensitive data redacted |

## Conclusion

**`SQLSTATE`, vendor error codes, and messages are three distinct layers of information, each serving its own role when reading SQL errors.** `SQLSTATE` classifies by class/subclass; native codes give DBMS-level granularity; messages, details, hints, and positions help humans investigate root causes.

When handling errors:

- **Read `SQLSTATE` and vendor codes first**, never rely on substring matching inside messages.
- **Use each DBMS's exact code system**: PostgreSQL `SQLSTATE`, SQL Server error number/state/severity, MySQL native code + `SQLSTATE`, SQLite result codes, and Oracle `ORA`/`SQLCODE`.
- **Inspect both transaction state and exception chains**; a single statement error can render a transaction unusable.
- **Do not retry data, syntax, or privilege errors** by re-running the same statement.
- **Retry transient transaction errors with bounded limits** after rollback; guard writes with idempotency when commit outcomes are uncertain.
- **Write structured logs with sensitive fields redacted**; return safe client messages instead of raw database text.
- **Test errors deliberately** and assert error codes, transaction state, and final data rather than brittle full-message strings.

Once you read error codes per DBMS and interpret them in transaction context, debugging shifts from guessing over a single message line to a verifiable, automatable, and operationally safe discipline.
