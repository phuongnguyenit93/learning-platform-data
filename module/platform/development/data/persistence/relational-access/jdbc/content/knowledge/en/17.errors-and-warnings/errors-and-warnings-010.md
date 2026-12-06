# Translating JDBC Exceptions into Data Access Layer Errors

When Java accesses a relational database via **JDBC**, errors can occur at `DataSource.getConnection()`, `PreparedStatement.executeUpdate()`, `ResultSet.next()`, `Connection.commit()`, or during resource closing. JDBC primarily represents errors using `SQLException` and its subclasses. If the business layer had to read driver-specific `SQLState`s or codes directly, the application would become hard to maintain, hard to migrate between DBMSs, and prone to leaking technical details through APIs.

In the **Errors and Warnings** chapter, this lesson covers **translating JDBC exceptions into unified data access layer errors** (*exception translation*). We will design the boundary between DAO/repository and service, classify errors from `SQLException`, preserve the root cause for diagnostics, and manage rollback, retry, batching, and `SQLWarning` with proper separation of concerns. Examples use standard Java APIs, JDBC, `DataSource`, `PreparedStatement`, and `ResultSet`; no ORM is required.

## 1. Why Not Propagate `SQLException` Through Every Layer?

Look at the following signature:

```java
public Customer findById(long id) throws SQLException {
    // JDBC query...
}
```

If services, controllers, and APIs calling this method all have to handle `SQLException`, they become directly coupled to how the driver reports errors. There may be proprietary `SQLState` codes, database numbers, and messages containing SQL or table names. A controller should not decide "email already exists" just because it found the word `duplicate` in `SQLException.getMessage()`.

A cleaner model:

```text
Application / HTTP
       ▲    returns verified business error or incident code
       │
     Service
       ▲    handles business rules, transactions, retries
       │
  DataAccessFailure
       ▲    unified error + original SQLException in cause
       │
DAO / Repository
       ▲    parameterized SQL, ResultSet mapping, error translation
       │
JDBC driver / Database
       └──── SQLException, SQLState, vendorCode
```

The DAO translates **technical failures of the data operation**. The service understands **business meaning** and decides whether to return a conflict to the user, continue, or retry. Exception translation **does not perform rollback** or heal connection errors on its own; those are separate responsibilities.

Nor is every "unsuccessful" outcome a JDBC exception:

- `SELECT` with no rows can return `Optional.empty()`.
- `UPDATE` affecting `0` rows may mean "record not found" or a version conflict. The DAO should return the row count or a clearly defined business error.
- Malformed input detected before executing SQL normally belongs to input validation; do not synthesize `SQLException` to represent it.

## 2. Information That Must Be Read from `SQLException`

`SQLException` contains much more than a message:

| API | Return Value | What It Is Used For |
| --- | --- | --- |
| `getClass()` | Specialized subclass if used by driver | Distinguishes timeout, constraint, connection error, transaction rollback... |
| `getSQLState()` | SQLState code, may be `null` | Classifies error by driver-reported SQLState class |
| `getErrorCode()` | Vendor-defined integer | Identifies the specific error **within that exact driver/DBMS** |
| `getNextException()` | Next exception in the JDBC chain | Reads multiple related errors, often useful for batches |
| `getCause()` | Cause per Java exception chaining | Preserves lower-level error info |
| `getSuppressed()` | Secondary errors, e.g., when closing resources | Avoids losing `try-with-resources` cleanup errors |
| `getMessage()` | Driver/server-generated message | Internal diagnostics; may contain sensitive data |

**The first two characters of SQLState** usually indicate the error class; however, the code may be absent, follow vendor conventions, or be mapped differently by drivers:

| SQLState Class | Common Meaning | Do Not Infer |
| --- | --- | --- |
| `08` | Connection exception | Every retry is safe |
| `22` | Data exception, wrong type or conversion | Error definitely came from user input |
| `23` | Integrity constraint violation | Definitely duplicate email/unique key |
| `40` | Transaction rollback | Every code in the group can be retried unconditionally |
| `42` | SQL syntax **or access rule** | Only syntax error, cannot relate to permissions |
| `0A` | Feature not supported | Can be solved by retrying |
| `23505` | Unique violation, e.g., in PostgreSQL | All drivers use the same code for every unique violation |
| `40001` | Serialization failure in many DBMSs | Only the final SQL statement needs to be retried |

For example, when `getSQLState()` starts with `23`: the reasonable conclusion is **constraint violation**; concluding **unique constraint on the email column** requires knowing the specific error and schema in use.

A diagnostic method for inspecting exception chains:

```java
import java.sql.SQLException;

public static void inspect(SQLException root) {
    int i = 0;
    for (SQLException current = root;
         current != null && i < 20;
         current = current.getNextException(), i++) {
        System.err.println(
                "JDBC[" + i + "] class="
                + current.getClass().getSimpleName()
                + ", SQLState=" + current.getSQLState()
                + ", vendorCode=" + current.getErrorCode());
    }

    for (Throwable suppressed : root.getSuppressed()) {
        System.err.println("Cleanup error: "
                + suppressed.getClass().getSimpleName());
    }
}
```

Printing error codes is for illustration only. Production applications should use access-controlled internal logs, request/trace IDs, and data-masking policies; do not print raw SQL, sensitive parameters, or database messages to public responses.

## 3. `SQLException` Subclasses and Practical Meaning

JDBC provides a hierarchy enabling classification even when `SQLState=null`:

| Exception Type | Interpretation | Watch Out For |
| --- | --- | --- |
| `SQLTransientException` | Transient cause may disappear | Does not guarantee retrying operations with side effects is safe |
| `SQLTransientConnectionException` | Temporary connection error | May require a new connection |
| `SQLNonTransientConnectionException` | Connection error unlikely to resolve on identical repeat | Check configuration, credentials, or server state |
| `SQLTransactionRollbackException` | Transaction aborted, e.g., serialization/deadlock | Retry must re-run **the entire transaction** |
| `SQLIntegrityConstraintViolationException` | Data constraint violated | Insufficient to tell apart unique, foreign key, check, not null |
| `SQLDataException` | Invalid data/cast | May stem from schema or parameter |
| `SQLSyntaxErrorException` | Invalid SQL or access rule | Fix SQL/permissions, do not retry identically |
| `SQLTimeoutException` | JDBC operation exceeded time limit | Server-side operation outcome may be indeterminate |
| `SQLFeatureNotSupportedException` | Feature/API not supported | Change approach or driver |
| `SQLRecoverableException` | Recovery step needed, typically re-establishing connection | Do not reuse old connection by default |

A driver may throw a specialized subclass, or throw a plain `SQLException` with SQLState/vendor code. A translator should rely on **exception type and SQLState**, optionally adding verified driver-specific rules. Classifying by `getMessage()` strings breaks easily when server versions or message locales change.

## 4. Building a Unified Error for the Data Access Layer

There are two common design styles: a single `DataAccessException` class with an error-kind enum, or a hierarchy of subclasses such as `ConstraintViolationException`, `ConnectionFailureException`, `TransactionAbortedException`. The following example chooses **one unchecked exception** with a `Kind` field. This avoids forcing callers to declare `throws SQLException`, while preserving the original `SQLException`.

Create the Java file `SqlErrorTranslator.java` in the application:

```java
import java.sql.SQLException;
import java.sql.SQLDataException;
import java.sql.SQLFeatureNotSupportedException;
import java.sql.SQLIntegrityConstraintViolationException;
import java.sql.SQLNonTransientConnectionException;
import java.sql.SQLRecoverableException;
import java.sql.SQLSyntaxErrorException;
import java.sql.SQLTimeoutException;
import java.sql.SQLTransactionRollbackException;
import java.sql.SQLTransientConnectionException;
import java.util.Objects;

public final class SqlErrorTranslator {
    private SqlErrorTranslator() {
    }

    public enum Kind {
        CONNECTION_FAILURE,
        CONSTRAINT_VIOLATION,
        TRANSACTION_ABORTED,
        INVALID_DATA,
        INVALID_SQL_OR_ACCESS_RULE,
        TIMEOUT,
        UNSUPPORTED_FEATURE,
        OTHER
    }

    public static final class DataAccessFailure extends RuntimeException {
        private final Kind kind;
        private final String sqlState;
        private final int vendorCode;

        private DataAccessFailure(
                Kind kind, String operation, SQLException cause) {
            // operation is a fixed operation name supplied by the DAO.
            super("Data access failure during " + operation
                    + " [" + kind + "]", cause);
            this.kind = kind;
            this.sqlState = cause.getSQLState();
            this.vendorCode = cause.getErrorCode();
        }

        public Kind getKind() {
            return kind;
        }

        public String getSqlState() {
            return sqlState;
        }

        public int getVendorCode() {
            return vendorCode;
        }
    }

    public static DataAccessFailure translate(
            String operation, SQLException cause) {
        Objects.requireNonNull(operation, "operation");
        Objects.requireNonNull(cause, "cause");

        Kind kind = classify(cause);
        SQLException next = cause.getNextException();
        int inspected = 0;

        // Some drivers place error details in nextException.
        while (kind == Kind.OTHER && next != null && inspected < 20) {
            kind = classify(next);
            next = next.getNextException();
            inspected++;
        }

        // Cause preserves the original nextException/suppressed chain.
        return new DataAccessFailure(kind, operation, cause);
    }

    private static Kind classify(SQLException error) {
        String state = error.getSQLState();

        if (error instanceof SQLTimeoutException) {
            return Kind.TIMEOUT;
        }
        if (error instanceof SQLFeatureNotSupportedException
                || stateClass(state, "0A")) {
            return Kind.UNSUPPORTED_FEATURE;
        }
        if (error instanceof SQLTransientConnectionException
                || error instanceof SQLNonTransientConnectionException
                || error instanceof SQLRecoverableException
                || stateClass(state, "08")) {
            return Kind.CONNECTION_FAILURE;
        }
        if (error instanceof SQLTransactionRollbackException
                || stateClass(state, "40")) {
            return Kind.TRANSACTION_ABORTED;
        }
        if (error instanceof SQLIntegrityConstraintViolationException
                || stateClass(state, "23")) {
            return Kind.CONSTRAINT_VIOLATION;
        }
        if (error instanceof SQLDataException
                || stateClass(state, "22")) {
            return Kind.INVALID_DATA;
        }
        if (error instanceof SQLSyntaxErrorException
                || stateClass(state, "42")) {
            return Kind.INVALID_SQL_OR_ACCESS_RULE;
        }
        return Kind.OTHER;
    }

    private static boolean stateClass(String state, String prefix) {
        return state != null && state.startsWith(prefix);
    }
}
```

Intentional design choices in this example:

- `DataAccessFailure` uses `super(message, cause)`, making it possible to trace back to **the original `SQLException` object**, including `nextException` and `suppressed`. Never create a new exception that loses the `cause` relationship.
- `Kind` is a **technical category**, asserting no business meaning. `CONSTRAINT_VIOLATION` does not by itself mean "email already exists."
- `SQLState` can be `null`, so `stateClass(...)` checks before calling `startsWith(...)`.
- `OTHER` is the unclassified group; do not turn misunderstood errors into "transient" errors.
- Inspecting at most 20 `nextException`s is a simple bound for the example. Production code can add cycle detection and vendor-specific details.
- `operation` must be a fixed label like `customer.insert`, never a raw SQL query or user data as the exception message.

This translator illustrates **basic classification**; each DBMS may need additional rules based on vendor codes, constraint names, or specific exception classes. Those rules should be tested against real driver versions and schemas, then mapped back to the shared contract instead of having services check vendor codes directly.

## 5. Applying the Translator at the DAO Boundary

Example `CustomerDao` using `DataSource`, parameterized SQL via `PreparedStatement`, reading `ResultSet`, and catching `SQLException` **outside the try-with-resources block**:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;

public final class CustomerDao {
    private final DataSource dataSource;

    public CustomerDao(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public Optional<Customer> findById(long id) {
        String sql = "SELECT id, email FROM customers WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);

            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }
                return Optional.of(new Customer(
                        rs.getLong("id"), rs.getString("email")));
            }
        } catch (SQLException failure) {
            throw SqlErrorTranslator.translate(
                    "customer.findById", failure);
        }
    }

    public void insert(long id, String email) {
        String sql = "INSERT INTO customers (id, email) VALUES (?, ?)";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);
            statement.setString(2, email);

            int affectedRows = statement.executeUpdate();
            if (affectedRows != 1) {
                throw new IllegalStateException(
                        "Expected one inserted customer, got "
                        + affectedRows);
            }
        } catch (SQLException failure) {
            throw SqlErrorTranslator.translate(
                    "customer.insert", failure);
        }
    }

    public static final class Customer {
        private final long id;
        private final String email;

        public Customer(long id, String email) {
            this.id = id;
            this.email = email;
        }

        public long getId() {
            return id;
        }

        public String getEmail() {
            return email;
        }
    }
}
```

Assume table `customers` has columns `id BIGINT PRIMARY KEY` and `email VARCHAR(...)`. When `SELECT` has no rows, the DAO returns `Optional.empty()`. When `INSERT` causes `SQLException`, the DAO translates it into `DataAccessFailure`. When the affected row count does not match the single-row insert contract, the example chooses a dedicated `IllegalStateException`; that does not mean the driver threw `SQLException`.

**Why place `catch` outside `try-with-resources`?** If `close()` on `ResultSet`, statement, or connection throws `SQLException`, that exception is also handled. If there was an earlier primary SQL error, Java keeps resource-closing errors in `suppressed` of the primary error, and the translator preserves that chain.

When a DAO **acquires its own connection** and runs a single command, it can rely on the configured default `autoCommit` mode. For multi-step business operations within **one transaction**, the DAO should provide methods accepting `Connection` from the transaction-owning layer; it must not open new connections mid-flow and break atomicity.

## 6. Do Not Confuse Data Errors with Business Errors

The service can inspect `Kind` on the data access error:

```java
try {
    customerDao.insert(101L, "lan@example.com");
} catch (SqlErrorTranslator.DataAccessFailure failure) {
    switch (failure.getKind()) {
        case CONSTRAINT_VIOLATION:
            // Cannot conclude yet that this is duplicate email:
            // could be PRIMARY KEY, CHECK, FOREIGN KEY...
            throw failure;
        case CONNECTION_FAILURE:
        case TIMEOUT:
            // Server-side INSERT outcome may be unclear.
            throw failure;
        case TRANSACTION_ABORTED:
            // May need to re-run the entire transaction
            // under a bounded retry policy.
            throw failure;
        default:
            throw failure;
    }
}
```

This example shows **how to recognize error groups**, without establishing HTTP response rules. To return "email already registered," the service needs to know the error arose from **the specific unique constraint on email**, via verified database-specific rules. That cannot be deduced from SQLState class `23` alone.

You can evolve the contract into subclasses like `ConstraintViolationException`, `ConnectionFailureException`, `TransactionAbortedException`, etc. if the project prefers catching by class. Whether using an enum or a class hierarchy, the consistent rule is **do not force callers to handle `SQLException` directly and do not lose the root cause**.

## 7. Exception Translation Must Coordinate with Rollback and Retry

**Translation only changes how the error is represented.** Transactions must still be terminated in the layer owning `Connection`. With `autoCommit=false`, if a second `UPDATE` fails after the first succeeded, merely throwing a new translated exception **does not undo** already-executed changes.

Illustration of proper ordering inside a scope that **owns the transaction with `autoCommit=false`**:

```java
try {
    debitAndCredit(connection); // May throw SQLException.
    connection.commit();
} catch (SQLException original) {
    try {
        connection.rollback();
    } catch (SQLException rollbackFailure) {
        original.addSuppressed(rollbackFailure);
    }
    throw SqlErrorTranslator.translate(
            "money.transfer", original);
}
```

This is the **core block**, not the full opening, closing, and connection-state restoration logic. If rollback fails, transaction state is unknown. Do not mechanically re-enable `setAutoCommit(true)` because switching from `false` to `true` can commit an active transaction. Suspect connections must be invalidated by the pool using its own mechanism. If `commit()` loses contact after the server committed, a subsequent rollback call also does not prove the initial operation did not happen.

### Error Groups and Retry Policies

| Error | Default Handling | When to Retry |
| --- | --- | --- |
| Constraint violation (`23`) | Identify constraint and fix data/business rules | Only when conditions truly changed; repeating identical parameters usually keeps failing |
| Syntax/access violation (`42`) | Check SQL, schema, and permissions | Do not retry as-is when SQL is wrong |
| Transaction rollback (`40`) | Roll back, evaluate conflict | May retry **entire transaction** with attempt limit and backoff |
| Connection failure (`08`) | Do not reuse broken connection unless recovered | Only when operation state is known or idempotency/reconciliation exists |
| Timeout | Investigate failure timing and server state | Do not auto-repeat `INSERT`/`UPDATE` when commit outcome is uncertain |
| Unsupported feature (`0A`) | Change API, SQL, or driver | Do not retry identically |
| Unknown error (`OTHER`) | Record, report appropriately | Not retryable by default |

`SQLTransientException` hints that retrying **after the cause clears** may succeed, but does not guarantee retrying every operation is safe. For operations sending emails, processing payments, or emitting events, design idempotency keys, outbox, or equivalent mechanisms before retrying. Avoid infinite retries inside DAOs; the transaction-owning service layer should re-run **read data → decide → write data** in a new transaction with clear bounds.

## 8. Handling `BatchUpdateException` in JDBC Batching

`PreparedStatement.executeBatch()` can throw `BatchUpdateException`. Alongside standard `SQLException` info, it carries `getUpdateCounts()` with batch item outcomes per driver-provided details:

```java
import java.sql.BatchUpdateException;
import java.sql.Statement;

// Illustrative snippet in DAO; statement has called addBatch().
try {
    statement.executeBatch();
} catch (BatchUpdateException failure) {
    int[] counts = failure.getUpdateCounts();

    for (int i = 0; i < counts.length; i++) {
        int count = counts[i];
        if (count == Statement.EXECUTE_FAILED) {
            System.err.println("Batch item failed: " + i);
        } else if (count == Statement.SUCCESS_NO_INFO) {
            System.err.println("Batch item succeeded; count unknown");
        } else {
            System.err.println("Affected rows: " + count);
        }
    }

    throw SqlErrorTranslator.translate(
            "customer.batchInsert", failure);
}
```

Depending on the driver, a batch may stop immediately when one item fails or continue executing remaining items. Thus, `counts.length` does not necessarily equal the number of statements added to the batch. The DBMS may also report further errors via `getNextException()`; the translator must keep `cause` so diagnosticians can access the error chain.

If the batch belongs to an active transaction, the owner must decide `rollback()` or `commit()`. Do not assume `executeBatch()` is atomic across all drivers and under `autoCommit=true`.

## 9. How Does `SQLWarning` Differ from a Thrown `SQLException`?

`SQLWarning` is a subclass of `SQLException`, yet JDBC usually **provides warnings to be read separately** via `Connection.getWarnings()`, `Statement.getWarnings()`, or `ResultSet.getWarnings()`. An SQL operation can succeed while generating warnings about data conversion, rounding, or issues that do not cause the driver to throw an exception.

Example reading statement warnings right after `executeUpdate()`:

```java
import java.sql.SQLWarning;

int affectedRows = statement.executeUpdate();

for (SQLWarning warning = statement.getWarnings();
     warning != null;
     warning = warning.getNextWarning()) {
    System.err.println(
            "Warning SQLState=" + warning.getSQLState()
            + ", vendorCode=" + warning.getErrorCode());
}

statement.clearWarnings();
```

This snippet assumes `statement` is still open. Some warnings may be cleared when running the next statement, so read them at the proper time. Do not automatically turn every `SQLWarning` into a business error: know which warnings are critical per your system's data quality standards. If string truncation is unacceptable, validate data sizes, column constraints, and handle the driver's actual warning types.

## 10. Logging for Diagnostics Without Exposing Data

When reporting errors at the data access boundary, include:

- Stable operation name, e.g., `customer.insert`, alongside trace ID or transaction ID.
- `Kind`, `SQLState`, `vendorCode`, exception type, and rollback/resource-close error info.
- Driver, database/version, and timestamp if needed for investigation; restrict log read access.
- Separation between internal logs and **user-facing messages**; never return stack traces, connection strings, raw SQL with parameters, or verbatim `getMessage()` to public responses.

If using a logger supporting `{}` placeholders, the call may look like:

```java
logger.warn(
        "DB operation={} kind={} sqlState={} vendorCode={} traceId={}",
        "customer.insert",
        failure.getKind(),
        failure.getSqlState(),
        failure.getVendorCode(),
        traceId);
```

This is an example using an SLF4J-style logger API, **not a `java.util.logging` method**. Avoid logging the same full exception at every layer; choose one primary logging boundary while other layers propagate trace IDs and contract-stable errors.

## 11. Testing Translation Logic and DAO Integration

You can test `SqlErrorTranslator` without a database yet by constructing synthetic `SQLException` instances:

```java
import java.sql.SQLException;
import java.sql.SQLTimeoutException;

public final class SqlErrorTranslatorCheck {
    public static void main(String[] args) {
        SQLException constraint = new SQLException(
                "constraint violation", "23505", 0);

        SqlErrorTranslator.DataAccessFailure error =
                SqlErrorTranslator.translate(
                        "customer.insert", constraint);

        if (error.getKind()
                != SqlErrorTranslator.Kind.CONSTRAINT_VIOLATION) {
            throw new AssertionError("Wrong classification");
        }
        if (error.getCause() != constraint) {
            throw new AssertionError("Original SQLException lost");
        }
        if (!"23505".equals(error.getSqlState())) {
            throw new AssertionError("SQLState lost");
        }

        SQLException timeout = new SQLTimeoutException(
                "timeout", null, 0);
        if (SqlErrorTranslator.translate(
                "customer.findById", timeout).getKind()
                != SqlErrorTranslator.Kind.TIMEOUT) {
            throw new AssertionError("Timeout not recognized");
        }

        SQLException unknown = new SQLException("unknown", null, 17);
        if (SqlErrorTranslator.translate(
                "other", unknown).getKind()
                != SqlErrorTranslator.Kind.OTHER) {
            throw new AssertionError("Unknown error misclassified");
        }
    }
}
```

Cases to include in testing:

| Case | Passing Condition |
| --- | --- |
| `SQLState` `null`, plain error | `OTHER` and no `NullPointerException` |
| Root exception `OTHER` but `getNextException()` carries SQLState `23` | Translator detects constraint while preserving original `cause` |
| `SQLException` containing suppressed exceptions | Cleanup errors remain retrievable from cause |
| `findById()` finds no row | Returns `Optional.empty()`, does not report error |
| `INSERT` violates unique key on real database | DAO throws `DataAccessFailure` wrapping original `SQLException` |
| Batch with failed item | Preserves `BatchUpdateException` and `getUpdateCounts()` |
| Rollback or connection close fails | Primary error not lost; secondary error saved and suspect connection handled |

Testing with synthetic exceptions verifies the **Java contract**, while integration testing verifies **real driver behavior**. Test against the exact DBMS, driver version, schema, isolation level, and `DataSource` configuration to be deployed.

### Practice Exercise

1. Create a table `products(id BIGINT PRIMARY KEY, sku VARCHAR(40) UNIQUE, price DECIMAL(12,2))` and write a DAO using `PreparedStatement` to insert products. Wrap `SQLException` using the translator above.
2. Insert the same `sku` twice. Record the actual `SQLException` type, SQLState, and vendor code. Compare with the `CONSTRAINT_VIOLATION` group returned by the translator.
3. Run an SQL query with an invalid column name. Check whether the error falls into `INVALID_SQL_OR_ACCESS_RULE` or if the driver uses a different code.
4. With `executeBatch()`, trigger a constraint violation on one item in a test database, and inspect `getUpdateCounts()`, `getNextException()`, and rollback.
5. Simulate an `SQLTimeoutException`; verify the translator **does not auto-retry** and the service does not tell the user the SQL definitely did not execute.
6. Test `SELECT` finding no row and `UPDATE` affecting `0` rows. Design appropriate contract results without forcing them into database exceptions.

## 12. Key Principles

| Goal | Design Rule |
| --- | --- |
| Stable DAO API | Return data results or `DataAccessFailure`; avoid leaking driver dependencies to services |
| Complete diagnostics | Keep `SQLException` in `cause` along with SQLState, vendor code, nextException, and suppressed |
| Evidence-based classification | Use verified exception types/SQLState; add vendor rules only when truly needed |
| Accurate business handling | Conclude duplicate email or specific conflict only when exact constraint/context is known |
| Transaction safety | Connection owner must `commit()` or `rollback()`; translation does not replace cleanup |
| Bounded retry | Evaluate retryability and idempotency, always considering the whole transaction |
| Warning separation | Handle `SQLWarning` by severity; do not treat every warning as an error |
| Information protection | Public responses stay stable; detailed logs only in access-controlled places |

**Remember:** Translating JDBC errors is designing the **data access layer's contract**, not catching `SQLException` just to throw a generic `RuntimeException`. A good DAO classifies well enough for callers to decide next steps, always preserves the original error for diagnostics, manages resources properly, and keeps database details out of public messages.
