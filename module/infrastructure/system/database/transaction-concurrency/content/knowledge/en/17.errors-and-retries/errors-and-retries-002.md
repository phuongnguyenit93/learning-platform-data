# Identifying Deadlock or Serialization Errors by DBMS Error Code

When multiple transactions access data concurrently, the DBMS may have to abort a transaction to break a deadlock or to ensure a serializable execution schedule. The application needs to accurately identify the error type to decide whether to re-run the entire transaction or return an error to the caller.

Do not rely solely on error message text such as "deadlock", "transaction aborted", or "lock timeout". Messages can vary by version, language, driver, and framework. A more reliable approach is to combine **SQLSTATE**, the **vendor error code**, and the context of the connected DBMS.

## 1. Distinguishing Three Common Error Categories

Concurrency errors are often confused with one another, yet they represent different situations.

| Error category | What happened? | Typical handling approach |
|---|---|---|
| Deadlock | Transactions formed a lock wait cycle. The DBMS chooses one transaction as the victim and aborts it. | Roll back and retry the entire transaction if business logic allows. |
| Serialization failure | The concurrent schedule cannot be accepted as a valid serial order under the isolation level. The DBMS aborts a transaction. | Start a new transaction, re-read data, and re-execute the entire business operation. |
| Lock wait timeout | A lock request waited past the configured deadline. This does not prove a deadlock cycle exists. | Investigate the cause of waiting; may perform bounded retries after rollback, or return an error if waiting indicates excessive load. |

### 1.1. Deadlock

For example, two transactions lock two rows in opposite order:

- T1 holds the lock on row A and waits for row B.
- T2 holds the lock on row B and waits for row A.

Neither transaction can proceed to release its lock on its own. The DBMS detects the cycle, selects a victim, and returns an error to that transaction.

A deadlock is a contention error that can occur even when every individual SQL statement is valid. The application can usually retry the aborted transaction.

### 1.2. Serialization Failure

At the SERIALIZABLE isolation level, the DBMS must guarantee results equivalent to some serial execution order. If concurrent operations produce a schedule that violates this guarantee, a transaction may be aborted.

This error does not necessarily involve a deadlock or a transaction waiting on a lock. For example, PostgreSQL uses Serializable Snapshot Isolation to track read-write dependencies and can return a serialization failure when it detects a dangerous execution schedule.

The application must re-read data in a new transaction. Keeping decisions computed from the old snapshot and only re-running the final UPDATE statement is unsafe.

### 1.3. Lock Wait Timeout

A timeout indicates that a lock request waited longer than configured. There might simply be one transaction holding a lock for a long time, with no wait cycle at all.

For example, T1 updates a row and then performs long-running work before committing. T2 needs a lock on the same row and times out waiting. T2 receives a timeout even though T1 is not waiting on T2.

Timeouts usually warrant investigating transaction duration, slow queries, hot rows, and wait limits. Retrying is possible if that is the application's policy, but timeouts should not be logged as deadlocks.

## 2. How Do SQLSTATE and Vendor Error Codes Differ?

**SQLSTATE** is a five-character status code standardized by SQL conventions. It helps classify error groups in a relatively vendor-independent manner.

**Vendor error code** is a numeric code defined by a specific DBMS. It often distinguishes specific errors more clearly, such as a deadlock victim or lock wait timeout.

Examples:

- PostgreSQL uses SQLSTATE **40P01** for deadlock detected and **40001** for serialization failure.
- MySQL InnoDB uses vendor code **1213** for deadlock; the SQLSTATE for this error is **40001**.
- SQL Server uses error number **1205** for deadlock victim.
- Oracle uses code **ORA-00060** for deadlock detected.

Important point: the same SQLSTATE does not necessarily carry the same detailed semantics across every DBMS. MySQL uses **40001** for an InnoDB deadlock, whereas PostgreSQL uses **40001** for a serialization failure and **40P01** for a deadlock.

Therefore, if an application supports multiple DBMSs, combine the code with the database vendor. Do not write a generic rule like "SQLSTATE 40001 is always a deadlock".

## 3. Common Error Codes by DBMS

### 3.1. PostgreSQL

| Scenario | SQLSTATE | Name/meaning |
|---|---|---|
| Deadlock | **40P01** | deadlock_detected |
| Serialization failure | **40001** | serialization_failure |
| Cannot acquire lock immediately | **55P03** | lock_not_available |
| Statement canceled due to statement timeout | **57014** | query_canceled |

PostgreSQL example:

~~~sql
BEGIN;

UPDATE account
SET balance = balance - 100
WHERE account_id = 10;

-- If another transaction creates a wait cycle,
-- PostgreSQL may return SQLSTATE 40P01.

COMMIT;
~~~

With SERIALIZABLE:

~~~sql
BEGIN ISOLATION LEVEL SERIALIZABLE;

SELECT COUNT(*)
FROM doctor_shift
WHERE shift_id = 42
  AND on_call = TRUE;

-- Subsequent read/write operations may create
-- unserializable dependencies.

COMMIT;
~~~

If PostgreSQL returns **40001**, the application must roll back and re-run the entire transaction. After an error causes a transaction to be marked aborted, that transaction cannot continue to be used to re-run SQL statements.

**55P03** can appear when using NOWAIT or configuring lock_timeout. This is a failure to acquire the lock as requested, not a deadlock code. **57014** is query canceled; the cause may be a statement timeout or a cancellation request. Check the context rather than automatically treating every occurrence as a retryable concurrency error.

In JDBC, the PostgreSQL driver normally provides SQLSTATE via SQLException.getSQLState(). You can also check driver-specific exception classes, but SQLSTATE is a primary basis for classification.

### 3.2. MySQL InnoDB

| Scenario | Vendor error code | SQLSTATE | Meaning |
|---|---:|---|---|
| Deadlock | **1213** | **40001** | ER_LOCK_DEADLOCK |
| Lock wait timeout | **1205** | **HY000** | ER_LOCK_WAIT_TIMEOUT |
| Duplicate key | **1062** | **23000** | ER_DUP_ENTRY |

Deadlock example:

~~~sql
START TRANSACTION;

UPDATE account
SET balance = balance - 100
WHERE account_id = 10;

-- Another transaction holds a needed lock
-- and forms a wait cycle.

COMMIT;
~~~

When InnoDB detects a deadlock, it selects one transaction as the victim and rolls back that transaction. The error usually has vendor code **1213**.

Error **1205** differs from **1213**: it indicates a lock wait timeout. By default, InnoDB usually rolls back the timed-out statement; rolling back the entire transaction depends on settings like innodb_rollback_on_timeout. The application should proactively roll back the current transaction before retrying to avoid continuing in an unintended state.

MySQL uses SQLSTATE **40001** for InnoDB deadlocks. Therefore, when classifying MySQL errors, prioritize vendor code **1213** to identify deadlocks and **1205** to identify lock wait timeouts. Do not look only at SQLSTATE and label every 40001 error a deadlock.

### 3.3. SQL Server

| Scenario | Error number | Meaning |
|---|---:|---|
| Deadlock victim | **1205** | Transaction chosen as deadlock victim and rolled back |
| Lock request timeout | **1222** | Lock request exceeded wait timeout |
| Snapshot update conflict | **3960** | SNAPSHOT transaction encountered an update conflict |

Deadlock victim example:

~~~sql
BEGIN TRANSACTION;

UPDATE dbo.Account
SET Balance = Balance - 100
WHERE AccountId = 10;

-- If SQL Server chooses the transaction as the deadlock victim,
-- error 1205 is returned and the transaction is rolled back.

COMMIT TRANSACTION;
~~~

**1205** is a clear indicator of a deadlock. **1222** is a lock timeout and does not prove a deadlock. **3960** is a conflict when using snapshot isolation; the application usually has to start a new transaction and re-read data.

With the SQL Server JDBC Driver, the error code can be retrieved via SQLServerException.getErrorCode() or the inherited SQLException.getErrorCode() method. SQLSTATE is also provided, but the vendor error number helps distinguish specific SQL Server scenarios.

### 3.4. Oracle Database

| Scenario | Oracle error | Meaning |
|---|---|---|
| Deadlock | **ORA-00060** | Deadlock detected while waiting for resource |
| Serialization conflict | **ORA-08177** | Cannot serialize access for this transaction |
| Resource busy with NOWAIT | **ORA-00054** | Resource busy and acquire with NOWAIT specified |
| Lock wait timeout expired | **ORA-30006** | Resource busy; acquire with WAIT timeout expired |

**ORA-00060** is a deadlock error. Oracle normally rolls back the statement that caused the deadlock; the application must roll back the transaction according to business boundaries and retry the entire unit of work so previous decisions are not retained.

**ORA-08177** occurs when a transaction in SERIALIZABLE cannot proceed because data was modified in a way that conflicts with the transaction's snapshot. This is a serialization error, not a deadlock.

**ORA-00054** and **ORA-30006** reflect failure to acquire a resource under the wait policy. They do not by themselves prove a deadlock cycle exists.

In Oracle JDBC, the vendor code can be obtained via SQLException.getErrorCode(). Typically the returned code is the numeric part of the Oracle error, such as **60** for ORA-00060 and **8177** for ORA-08177; the message may contain the ORA prefix. Verify the driver and how frameworks wrap exceptions in the actual application.

## 4. Quick Reference Table

| DBMS | Deadlock | Serialization conflict | Lock timeout / lock unavailable |
|---|---|---|---|
| PostgreSQL | SQLSTATE **40P01** | SQLSTATE **40001** | **55P03** for lock not available; **57014** may be query canceled |
| MySQL InnoDB | Code **1213**, SQLSTATE **40001** | Depends on scenario and engine; distinguish by specific code | Code **1205**, SQLSTATE **HY000** |
| SQL Server | Error **1205** | Error **3960** for snapshot update conflict | Error **1222** |
| Oracle | **ORA-00060** / vendor code **60** | **ORA-08177** / vendor code **8177** | **ORA-00054**, **ORA-30006** |

The codes above are common ones for the listed scenarios. Drivers, versions, frameworks, and timeout configurations can affect how exceptions are wrapped or how SQLSTATE is provided. Confirm against the documentation for the exact deployed version and inspect both vendor codes and SQLSTATE.

## 5. Identifying Errors in Java JDBC

JDBC provides several useful exception classes:

- **SQLException:** base class for data access errors; includes SQLSTATE, vendor code, and a chained next exception.
- **SQLTransactionRollbackException:** indicates the transaction was rolled back due to a concurrency error or related reason per driver classification.
- **SQLTransientException:** a transient error where the operation might succeed if retried.
- **SQLTimeoutException:** the operation exceeded the allowed time.

Not every driver maps all deadlocks or serialization failures to the same exception class. Therefore, do not rely solely on instanceof SQLTransientException. Inspect both SQLSTATE and vendor code across the exception chain.

Example helper reading the entire SQLException chain:

~~~java
import java.sql.SQLException;

static boolean containsSqlState(SQLException error, String expected) {
    for (SQLException current = error;
         current != null;
         current = current.getNextException()) {

        if (expected.equals(current.getSQLState())) {
            return true;
        }
    }
    return false;
}

static boolean containsVendorCode(SQLException error, int expected) {
    for (SQLException current = error;
         current != null;
         current = current.getNextException()) {

        if (current.getErrorCode() == expected) {
            return true;
        }
    }
    return false;
}
~~~

Some drivers place the underlying error in getCause() instead of only in getNextException(). In production code, traverse the cause chain as well while guarding against infinite loops if an exception has circular references. If using a framework, you may need to unwrap from the framework exception down to the underlying JDBC cause.

### 5.1. Classifying by Database Vendor

Do not classify solely based on a shared generic code. Example:

~~~java
enum DatabaseVendor {
    POSTGRESQL,
    MYSQL,
    SQL_SERVER,
    ORACLE
}

enum ConcurrencyFailure {
    DEADLOCK,
    SERIALIZATION_FAILURE,
    LOCK_TIMEOUT,
    OTHER
}
~~~

Classification logic can follow this principle:

~~~java
static ConcurrencyFailure classify(
        SQLException error,
        DatabaseVendor vendor) {

    switch (vendor) {
        case POSTGRESQL:
            if (containsSqlState(error, "40P01")) {
                return ConcurrencyFailure.DEADLOCK;
            }
            if (containsSqlState(error, "40001")) {
                return ConcurrencyFailure.SERIALIZATION_FAILURE;
            }
            if (containsSqlState(error, "55P03")) {
                return ConcurrencyFailure.LOCK_TIMEOUT;
            }
            break;

        case MYSQL:
            if (containsVendorCode(error, 1213)) {
                return ConcurrencyFailure.DEADLOCK;
            }
            if (containsVendorCode(error, 1205)) {
                return ConcurrencyFailure.LOCK_TIMEOUT;
            }
            break;

        case SQL_SERVER:
            if (containsVendorCode(error, 1205)) {
                return ConcurrencyFailure.DEADLOCK;
            }
            if (containsVendorCode(error, 3960)) {
                return ConcurrencyFailure.SERIALIZATION_FAILURE;
            }
            if (containsVendorCode(error, 1222)) {
                return ConcurrencyFailure.LOCK_TIMEOUT;
            }
            break;

        case ORACLE:
            if (containsVendorCode(error, 60)) {
                return ConcurrencyFailure.DEADLOCK;
            }
            if (containsVendorCode(error, 8177)) {
                return ConcurrencyFailure.SERIALIZATION_FAILURE;
            }
            if (containsVendorCode(error, 54)
                    || containsVendorCode(error, 30006)) {
                return ConcurrencyFailure.LOCK_TIMEOUT;
            }
            break;
    }

    return ConcurrencyFailure.OTHER;
}
~~~

This is an illustrative example for a list of common codes, not a complete classification library. Codes may need to be added depending on version, driver, storage engine type, and application configuration. For PostgreSQL, **55P03** typically means the requested lock could not be acquired; separating NOWAIT from lock timeout requires additional configuration context or driver details.

An application supporting multiple databases should determine the vendor from DataSource configuration or DatabaseMetaData.getDatabaseProductName(), and then use the corresponding classifier. Do not infer the vendor by searching for keywords in error messages.

## 6. Frameworks Can Wrap Underlying Error Codes

When using Spring JDBC or Spring Data, JDBC errors are commonly translated into exceptions in the DataAccessException hierarchy.

Possible types include:

- **DeadlockLoserDataAccessException:** deadlock victim.
- **CannotSerializeTransactionException:** transaction cannot be serialized.
- **PessimisticLockingFailureException:** pessimistic locking failure.
- **TransientDataAccessException:** transient error category where retry may be considered.

Exact class names depend on the Spring version and exception translation mechanism. To classify accurately, inspect the root cause and original error codes rather than relying solely on the outermost exception class.

For example, a DataAccessException may wrap a SQLException, which in turn has another exception chain. Preserve SQLSTATE and vendor code information in logs so investigations do not lose details.

## 7. Retry at the Proper Transaction Boundary

When receiving a deadlock or serialization failure, the current transaction has usually been rolled back or is no longer in a continuable state. Therefore, a new transaction must be created and the entire business unit of work re-run.

Procedure:

1. Classify the error based on database vendor, SQLSTATE, and vendor code.
2. Roll back or close the current transaction.
3. Start a new transaction.
4. Re-read all necessary data.
5. Recompute business decisions.
6. Re-execute write statements.
7. Commit if successful; if a concurrency error recurs, retry within configured limits.

Do not re-run only the final UPDATE statement in a rolled-back transaction. For example, if a transaction read a balance of 1,000, computed a new balance of 800, and was aborted, the retry must read the current balance and recompute from scratch.

### 7.1. Retry Example with JDBC

The illustrative code below assumes performBusinessOperation executes the entire business logic within the passed connection. Each attempt uses a new transaction:

~~~java
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class TransactionRunner {
    private final DataSource dataSource;
    private final int maxAttempts;

    public TransactionRunner(DataSource dataSource, int maxAttempts) {
        this.dataSource = dataSource;
        this.maxAttempts = maxAttempts;
    }

    public Result execute() throws Exception {
        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try (Connection connection = dataSource.getConnection()) {
                connection.setAutoCommit(false);

                try {
                    Result result = performBusinessOperation(connection);
                    connection.commit();
                    return result;
                } catch (SQLException | RuntimeException error) {
                    try {
                        connection.rollback();
                    } catch (SQLException rollbackError) {
                        error.addSuppressed(rollbackError);
                    }
                    throw error;
                }
            } catch (SQLException error) {
                ConcurrencyFailure failure =
                    classify(error, DatabaseVendor.POSTGRESQL);

                boolean retryable =
                    failure == ConcurrencyFailure.DEADLOCK
                    || failure == ConcurrencyFailure.SERIALIZATION_FAILURE;

                if (!retryable || attempt == maxAttempts) {
                    throw error;
                }

                pauseBeforeRetry(attempt);
            }
        }

        throw new IllegalStateException("Unreachable");
    }

    private Result performBusinessOperation(Connection connection)
            throws SQLException {
        // Read data, validate conditions, and write within this transaction.
        throw new UnsupportedOperationException("Implement business operation");
    }

    private void pauseBeforeRetry(int attempt) throws InterruptedException {
        long baseMillis = 50L;
        long capMillis = 1000L;
        long exponential = Math.min(
            capMillis,
            baseMillis * (1L << Math.min(attempt - 1, 10))
        );

        long jitter = java.util.concurrent.ThreadLocalRandom.current()
            .nextLong(Math.max(1L, exponential / 2), exponential + 1);

        try {
            Thread.sleep(jitter);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw interrupted;
        }
    }
}
~~~

In the example, the classifier needs to receive the actual vendor of the DataSource. If using MySQL, SQL Server, or Oracle, pass the corresponding vendor. The performBusinessOperation method must perform the full read-check-write sequence and must not rely on values read in a previous attempt.

The example above only retries deadlocks and serialization failures. Lock timeouts can be added to a separate retry policy if the application understands the wait cause and wants to retry. Never automatically retry every SQLException.

In production code, use a small, configurable maximum number of attempts to avoid unbounded retry loops when the database is overloaded. Also avoid shift overflow in backoff calculations and use a jitter generator appropriate for system policy.

### 7.2. Retrying with Spring

When using Spring transaction management, each attempt must invoke a fresh transaction boundary. TransactionTemplate can be used so each execute call creates a separate transaction:

~~~java
for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
        return transactionTemplate.execute(status -> {
            return performBusinessOperation();
        });
    } catch (RuntimeException error) {
        ConcurrencyFailure failure = classifyFrameworkException(error);

        if (!isRetryable(failure) || attempt == maxAttempts) {
            throw error;
        }

        pauseBeforeRetry(attempt);
    }
}
~~~

The retry loop should sit outside the transactionally managed method. If you catch the error and retry inside the same @Transactional method, subsequent attempts may still run inside a transaction already marked rollback-only or corrupted.

If using @Retryable, configure the ordering between the retry interceptor and transaction interceptor so that each retry creates a new transaction. Do not assume the default ordering of every configuration satisfies this.

## 8. Which Errors Should Not Be Automatically Retried?

Not every SQL error is transient.

| Error type | Common code examples | Should retry as-is? |
|---|---|---|
| Deadlock | PostgreSQL 40P01, MySQL 1213, SQL Server 1205, Oracle 60 | Can retry entire transaction |
| Serialization failure | PostgreSQL 40001, SQL Server 3960, Oracle 8177 | Can retry entire transaction |
| Lock timeout | MySQL 1205, SQL Server 1222, PostgreSQL 55P03 in lock context | Depends on policy and wait cause |
| Duplicate key | PostgreSQL 23505, MySQL 1062, SQL Server 2601/2627, Oracle 1 | Usually no; handle as business or data conflict |
| Foreign key violation | PostgreSQL 23503, MySQL 1452, SQL Server 547, Oracle 2291 | Do not retry if input data is unchanged |
| Syntax/permission error | Corresponding syntax or access privilege codes | Do not retry |
| Connection failure | Network error or lost connection | Only retry when commit state and idempotency are verified |

A special case is losing the connection immediately after sending COMMIT. The client may not know whether the transaction committed or not. Never assume a connection error means the transaction did not commit. Use an idempotency key or reconciliation mechanism to determine the outcome before re-running an operation with financial impact or non-repeatable effects.

## 9. Retries Must Be Safe with Side Effects

Suppose a transaction creates an order and then sends a confirmation email. If the database deadlocks after the application has already sent the email, retrying the entire business logic could send the email twice.

Some approaches:

- Only send the email after the transaction commits successfully.
- Write the event to be sent into an outbox table in the same transaction.
- A worker reads the outbox after commit and dispatches the event.
- Use an idempotency key or unique event ID to prevent duplicate processing.
- Ensure external API calls have an idempotency mechanism if the provider supports it.

Transaction retries should only repeat business logic that can be rolled back in the database. External side effects need to be deferred or designed to be idempotent.

## 10. Logging to Identify Root Causes Accurately

When catching concurrency errors, logs should contain sufficient information for investigation without exposing sensitive data:

- Database vendor and driver version.
- SQLSTATE and vendor error code.
- Classified error type: deadlock, serialization failure, lock timeout, or other.
- Business operation name or transaction operation.
- Current retry attempt and maximum limit.
- Transaction execution duration before the error occurred.
- Correlation ID or request ID.
- Deadlock graph or diagnostic information provided by the DBMS when available.

Do not simply log "retry failed". If logs contain SQLSTATE and vendor code, operations teams can distinguish deadlock errors from timeouts or data errors.

Avoid logging full payloads, payment details, tokens, or personal data. Log permitted identifiers, request IDs, and necessary diagnostic details.

## 11. When Deadlocks or Serialization Failures Happen Frequently

Retry is a recovery mechanism, not the sole way to deal with a high-contention design.

If error rates climb, check:

1. Are any transactions holding locks for too long?
2. Do multi-table update flows acquire locks in the same order?
3. Do triggers read or write additional tables that the application is unaware of?
4. Are queries scanning wide ranges due to missing indexes?
5. Are summary rows or hot resources being updated by many transactions?
6. Is the isolation level higher than necessary or are predicate reads too broad?
7. Can checks and updates be combined into a single atomic statement?
8. Can the workload be partitioned or transaction duration reduced?

Inspect deadlock graphs, lock wait reports, execution plans, and retry statistics. Simply increasing the retry count without addressing the root cause can generate additional load and worsen response times.

## 12. Error Identification and Handling Checklist

- [ ] Have database vendor and driver version been identified?
- [ ] Are SQLSTATE and vendor error code extracted from the root exception?
- [ ] Are deadlocks distinguished from serialization failures?
- [ ] Are lock timeouts distinguished from deadlocks?
- [ ] Are the entire SQLException chain and framework cause chain inspected?
- [ ] Are only errors identified as transient and recoverable retried?
- [ ] Does each retry use a new transaction?
- [ ] Are all read, check, and write steps re-executed?
- [ ] Is the retry count bounded and equipped with backoff/jitter?
- [ ] Are external side effects idempotent or handled via an outbox?
- [ ] Do logs record SQLSTATE, vendor code, operation, and retry attempt count?
- [ ] When errors occur frequently, are deadlock graphs and lock waits investigated instead of just increasing retries?

Identifying errors via SQLSTATE and vendor error codes helps applications reliably distinguish deadlocks, serialization failures, and lock timeouts. After classification, only appropriate errors are retried; each attempt must execute in a new transaction and recompute from current data. A bounded retry policy helps the system recover from short-term contention, while tracking error codes and deadlock diagnostics helps pinpoint causes to fix in query and transaction design.
