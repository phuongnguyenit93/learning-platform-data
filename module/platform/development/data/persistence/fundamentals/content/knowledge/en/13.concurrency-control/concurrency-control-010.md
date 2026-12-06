# Retrying Transactions When Conflicts Are Detected

In multi-user systems, two transactions can read or update data at the same time. The database must sometimes **pick one transaction to abort** to prevent inconsistent results or break lock-wait cycles. A Java application should not treat every abort as a permanent error: certain conflicts can be resolved by **retrying the entire transaction** after a short wait.

This lesson sits in the **Concurrency Control** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, connecting Java persistence boundary design with isolation, connection error handling, data integrity, and performance. The focus is deciding **when retrying is allowed, what scope to retry, and how to bound it** so a retry remains both business-correct and free from amplifying contention.

SQL examples use PostgreSQL and its SQLSTATE codes. The general principles apply to any transactional database, though exact error codes and conflict detection must be verified per DBMS/driver.

## 1. What Does a Conflicted Transaction Mean?

A transaction may execute completely validly in isolation yet fail to complete alongside another transaction in a concurrent schedule. Three situations are common:

1. **Write conflict on the same data:** two transactions try to modify the same row or data version; one may wait, fail, or be asked to rerun.
2. **Deadlock:** T1 holds lock A and waits for lock B, while T2 holds B and waits for A. The DBMS picks one transaction as a victim and rolls it back so the other can proceed.
3. **Serialization failure:** reads and writes form dependency cycles such that committing all transactions cannot correspond to any valid serial execution order; one transaction is aborted to preserve isolation.

These differ from **persistent data or business errors**, such as missing foreign keys, negative values violating a `CHECK`, genuinely exceeded quotas, or missing permissions. Re-running verbatim rarely fixes persistent errors.

### Quick Example: Two Transactions Booking the Last Spot

A class has only **one spot** left. Two users submit enrollment requests simultaneously.

~~~text
Initially: capacity = 10, enrolled = 9

T1: reads 9 < 10 -> space available
T2: reads 9 < 10 -> space available
T1: inserts enrollment for user A
T2: inserts enrollment for user B

If both commit: 11 enrollments > 10, breaking the business rule.
~~~

With properly designed transactions and concurrency control, the DBMS or application layer must prevent schedules exceeding capacity. In PostgreSQL under **`SERIALIZABLE`**, the DBMS can reject one transaction with **`SQLSTATE 40001`**. The retry must **recount enrollments**: seeing the class now has 10 spots filled, the application returns "class full" instead of inserting again.

That is the core difference between **business-level retry** and **blindly resending the `INSERT` statement**.

## 2. Why Does the DBMS Actively Abort a Transaction?

Concurrent transactions deliver high throughput because CPU and I/O can overlap across multiple tasks. To keep data consistent, the transaction manager, locks, and row versions must resolve incompatible dependencies.

~~~mermaid
flowchart TD
    A["Begin transaction"] --> B["Read, check, write data"]
    B --> C{"Can outcome commit?"}
    C -->|Yes| D["COMMIT succeeds"]
    C -->|Retryable conflict| E["Transaction rejected"]
    C -->|Business/non-retryable error| F["Return error or reject"]
    E --> G["ROLLBACK / clean up resources"]
    G --> H{"Retry budget left?"}
    H -->|Yes| I["Backoff + jitter outside transaction"]
    I --> A
    H -->|No| J["Return transient failure"]
~~~

A **serialization failure** can arise mid-transaction or right at **`COMMIT`**. A deadlock can also be detected while waiting for a lock. Once a transaction is rejected, **the snapshot, `SELECT` results, and business decisions from that attempt must be discarded**.

**Correct retry:** open a fresh transaction, re-read data, re-evaluate conditions, rerun writes, and commit.

**Wrong retry:** reuse old `COUNT`/`SELECT` results, continue on a connection holding an aborted transaction, or rerun only the last `UPDATE`. Those approaches reproduce stale decisions and break data invariants.

## 3. Identifying Retryable Errors

Never write **`catch (SQLException) -> retry`**. JDBC exposes **`SQLException.getSQLState()`**, and additional error details may sit in the **`getNextException()`** chain. Maintain an explicit allowlist per DBMS.

### 3.1. PostgreSQL Reference Table

| SQLSTATE | Meaning | Common Action |
|---|---|---|
| **`40001`** | serialization_failure | **Retry the entire transaction** after cleaning up the failed one |
| **`40P01`** | deadlock_detected | Typically **retry the entire transaction**, while reviewing lock order |
| **`55P03`** | lock_not_available | May retry per policy if using `NOWAIT` or similar locking intentionally; must bound |
| **`57014`** | query_canceled | Can indicate statement timeout or cancel request; **do not retry by default**, check root cause and deadline |
| **`23505`** | unique_violation | Typically a data/business error; **do not retry by default** |
| **`23503`** | foreign_key_violation | Constraint violation; **do not retry by default** |
| **`08xxx`** | Connection error class | May leave **commit outcome unknown**; reconcile rather than blindly retrying writes |

Codes **`40001`** and **`40P01`** are a sensible starting **allowlist** for transaction retries in PostgreSQL. Still, policy must account for **idempotency**, deadlines, and business side effects.

**Special case worth analyzing:** in certain concurrent schedules, PostgreSQL may surface contention as **`23505`** or another constraint error that a serial schedule would have avoided. That **does not mean** every `23505` should be retried: understand how keys are generated and ensure no infinite loop forms. For genuine duplicate business keys, retrying will never resolve it.

### 3.2. Differences Across DBMSs

Do not treat PostgreSQL SQLSTATE codes as a universal protocol across all engines:

- **MySQL/InnoDB:** deadlocks typically report vendor error code **`1213`**, lock wait timeouts **`1205`**; check driver behavior for rollback scope and SQLSTATE (some deadlocks report SQLSTATE `40001`).
- **SQL Server:** deadlock victim typically carries error code **`1205`**; do not confuse it with MySQL's `1205` if checking raw integers.
- **Oracle:** **`ORA-00060`** is a deadlock; **`ORA-08177`** can appear when a transaction cannot serialize access.

Configure error mapping in the data-access layer or DBMS adapter rather than scattering error-string matching across controllers.

### 3.3. Distinguishing Conflicts from Business Outcomes

An enrollment attempt might return "class is full" after a retry. That is a **valid business outcome**. It is not a SQL error and must not be retried further.

Conversely, a transaction aborted with **`40001`** does not mean the business request was invalid; it means that concurrent execution was not accepted. The application should rerun with fresh reads if budget remains.

## 4. Two-Session SQL Demonstration

Suppose PostgreSQL manages classes and enrollments:

~~~sql
CREATE TABLE classes (
    id BIGINT PRIMARY KEY,
    capacity INTEGER NOT NULL CHECK (capacity > 0)
);

CREATE TABLE class_enrollments (
    request_id VARCHAR(80) PRIMARY KEY,
    class_id BIGINT NOT NULL REFERENCES classes(id),
    student_id BIGINT NOT NULL,
    UNIQUE (class_id, student_id)
);

INSERT INTO classes (id, capacity) VALUES (42, 1);
~~~

The example uses a class with capacity **`1`**, initially empty. Each transaction reads capacity and enrollment count, inserting only if space remains. This check **depends on multiple rows**, so a `CHECK` on `classes` alone cannot bound total rows in `class_enrollments`.

### 4.1. Session A

~~~sql
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE;

SELECT capacity FROM classes WHERE id = 42;
-- 1

SELECT COUNT(*) FROM class_enrollments WHERE class_id = 42;
-- 0

INSERT INTO class_enrollments (request_id, class_id, student_id)
VALUES ('REQUEST-A', 42, 1001);

-- Pause here; switch to Session B to execute its reads and INSERT.
-- Afterward COMMIT:
COMMIT;
~~~

### 4.2. Session B

~~~sql
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE;

SELECT capacity FROM classes WHERE id = 42;
-- 1

SELECT COUNT(*) FROM class_enrollments WHERE class_id = 42;
-- 0 if interleaved before A commits

INSERT INTO class_enrollments (request_id, class_id, student_id)
VALUES ('REQUEST-B', 42, 1002);

COMMIT;
~~~

To observe this, you need **two separate connections** timed so both transactions take snapshots seeing an empty class. Running Session A completely before B lets B read `COUNT = 1` and reject enrollment on its own with no abort conflict.

In overlapping execution at PostgreSQL `SERIALIZABLE`, the DBMS can reject one transaction with:

~~~text
SQLSTATE 40001
ERROR: could not serialize access due to read/write dependencies among transactions
~~~

Exact error wording and which statement receives the error can vary. **Never classify errors by matching error message text.** After rolling back, the aborted transaction retries from the beginning, reads `COUNT = 1`, and returns "class full." Capacity is preserved.

You could also maintain **a remaining-seats counter updated via `UPDATE ... WHERE available > 0`** to avoid counting all enrollments on every request; that design must update both counter and enrollment row in **the same transaction** and enforce the rule across all write paths.

## 5. Full-Transaction Retry Workflow

A sound retry policy should answer six questions:

1. **Which transactions may retry?** Only operations with clear boundaries, no irreversible side effects inside the retryable section, and idempotency support where needed.
2. **Which errors trigger retry?** A controlled allowlist of transient DBMS codes, such as PostgreSQL `40001`/`40P01`.
3. **Where does retry restart?** From **creating a fresh transaction + re-reading data**, never from the failed statement.
4. **How many times?** Cap total attempts and total elapsed time; never retry infinitely.
5. **How long to wait?** Exponential backoff with jitter so competing requests do not hammer a hot row simultaneously.
6. **What when retries exhaust?** Return a clear transient error, preserve cause details, emit metrics, and never silently report success.

Safe sequence for one attempt:

~~~text
1. Acquire new connection / transaction
2. Configure required isolation + timeouts
3. Read data needed for validation
4. Recompute business decision
5. Write changes
6. COMMIT
7. On 40001/40P01: ROLLBACK or clean up transaction, release connection safely
8. Only if budget remains: wait backoff outside transaction, return to step 1
~~~

**Where backoff waits happen:** always **outside the transaction**; never hold a connection or locks while sleeping for backoff.

### 5.1. Bounding Attempts and Total Time

Define clearly:

- **`maxAttempts = 3`** means at most **three total tries**—one initial run and at most two retries.
- **Deadline** means total time spent executing, waiting on locks, hitting SQL timeouts, and backing off stays within operational budgets.
- **Failure budget** means once exhausted, fail fast to the caller (e.g., HTTP 503 or suitable application error) rather than holding requests indefinitely.

A request with three attempts taking 800 ms each plus two backoffs of 100 ms and 200 ms already consumes **2.7 seconds** with zero successful SQL at the end. For an API with a 2-second timeout, such configuration is unsound.

### 5.2. Backoff and Jitter

Commonly used is **bounded exponential backoff**, e.g., per-attempt ceilings of 50 ms, 100 ms, 200 ms, 400 ms, capped at 500 ms. With **full jitter**, each attempt picks a random wait from 0 up to that ceiling.

~~~text
Attempt 1: execute immediately
Fails -> pick random delay in [0, 50] ms
Attempt 2: execute again
Fails -> pick random delay in [0, 100] ms
Attempt 3: execute again (if budget remains)
~~~

Jitter keeps colliding clients from retrying in lockstep after a conflict. Still, **backoff does not cure recurring deadlocks**. If code acquires locks in opposite orders, fix the lock design.

## 6. JDBC Implementation: Retrying a Reservation Transaction

This example uses the schema from section 4, **`DataSource`**, and JDBC 4.x. Each attempt uses **an independent connection** and a **`SERIALIZABLE`** transaction. The **`requestId`** stays fixed across attempts to aid tracing and prevent duplicate business effects.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.concurrent.ThreadLocalRandom;
import javax.sql.DataSource;

public final class EnrollmentService {
    public enum Result { CREATED, ALREADY_REGISTERED, FULL }

    private static final int MAX_ATTEMPTS = 3;
    private static final long MAX_BACKOFF_MS = 500;

    private final DataSource dataSource;

    public EnrollmentService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Result enroll(long classId, long studentId, String requestId)
            throws SQLException, InterruptedException {
        if (classId <= 0 || studentId <= 0
                || requestId == null || requestId.isBlank()) {
            throw new IllegalArgumentException("Invalid enrollment parameters");
        }

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            try {
                return enrollOnce(classId, studentId, requestId);
            } catch (SQLException failure) {
                if (!isRetryable(failure) || attempt == MAX_ATTEMPTS) {
                    throw failure;
                }
                long capMs = Math.min(MAX_BACKOFF_MS, 50L << (attempt - 1));
                long delayMs = ThreadLocalRandom.current()
                        .nextLong(capMs + 1);
                // The previous attempt's connection is already closed here.
                Thread.sleep(delayMs);
            }
        }
        throw new IllegalStateException("Invalid retry loop exit");
    }

    private static boolean isRetryable(SQLException failure) {
        // PostgreSQL example; adjust error codes per DBMS.
        String state = failure.getSQLState();
        return "40001".equals(state) || "40P01".equals(state);
    }

    private Result enrollOnce(long classId, long studentId, String requestId)
            throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            if (!connection.getAutoCommit()) {
                throw new SQLException("Expected connection outside transaction");
            }

            int originalIsolation = connection.getTransactionIsolation();
            connection.setTransactionIsolation(
                    Connection.TRANSACTION_SERIALIZABLE);
            connection.setAutoCommit(false);

            boolean transactionEnded = false;
            try {
                // Check idempotency using stable request ID.
                try (PreparedStatement q = connection.prepareStatement(
                        "SELECT class_id, student_id "
                        + "FROM class_enrollments WHERE request_id = ?")) {
                    q.setString(1, requestId);
                    try (ResultSet rs = q.executeQuery()) {
                        if (rs.next()) {
                            if (rs.getLong(1) != classId
                                    || rs.getLong(2) != studentId) {
                                throw new IllegalArgumentException(
                                        "requestId already used for different data");
                            }
                            connection.commit();
                            transactionEnded = true;
                            return Result.ALREADY_REGISTERED;
                        }
                    }
                }

                Integer capacity = null;
                try (PreparedStatement q = connection.prepareStatement(
                        "SELECT capacity FROM classes WHERE id = ?")) {
                    q.setLong(1, classId);
                    try (ResultSet rs = q.executeQuery()) {
                        if (rs.next()) {
                            capacity = rs.getInt(1);
                        }
                    }
                }
                if (capacity == null) {
                    throw new IllegalArgumentException("Class does not exist");
                }

                long enrolled;
                try (PreparedStatement q = connection.prepareStatement(
                        "SELECT COUNT(*) FROM class_enrollments WHERE class_id = ?")) {
                    q.setLong(1, classId);
                    try (ResultSet rs = q.executeQuery()) {
                        rs.next();
                        enrolled = rs.getLong(1);
                    }
                }

                if (enrolled >= capacity) {
                    connection.commit(); // Close read-only transaction.
                    transactionEnded = true;
                    return Result.FULL;
                }

                try (PreparedStatement insert = connection.prepareStatement(
                        "INSERT INTO class_enrollments "
                        + "(request_id, class_id, student_id) VALUES (?, ?, ?)")) {
                    insert.setString(1, requestId);
                    insert.setLong(2, classId);
                    insert.setLong(3, studentId);

                    if (insert.executeUpdate() != 1) {
                        throw new SQLException("Failed to insert enrollment");
                    }
                }

                connection.commit();
                transactionEnded = true;
                return Result.CREATED;
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                    transactionEnded = true;
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            } finally {
                if (transactionEnded) {
                    // Never enable autoCommit if rollback failed:
                    // setAutoCommit(true) may commit an open transaction.
                    connection.setAutoCommit(true);
                    connection.setTransactionIsolation(originalIsolation);
                }
            }
        }
    }
}
~~~

### 6.1. Which Scenarios Does This Code Handle?

| Scenario | Outcome |
|---|---|
| Class has space, transaction commits | **`CREATED`** |
| `requestId` already exists with matching `classId`, `studentId` | **`ALREADY_REGISTERED`** |
| Class is full under accepted snapshot | **`FULL`** |
| Two transactions overlap; one fails with **`40001`** | Rejected attempt cleans up, waits randomly, then **re-reads from start** |
| Deadlock returning **`40P01`** | Retries similarly, though lock order should still be reviewed |
| Missing class or `requestId` reused with mismatched data | Business error, **no retry** |
| `INSERT` violates `UNIQUE` (**`23505`**) | Not retried automatically; classify duplicate `requestId` vs duplicate student per rules |

Note: **`ALREADY_REGISTERED`** here only checks matching **`requestId`**. If the same student sends a new `requestId` to enroll in the same class, **`UNIQUE(class_id, student_id)`** rejects the `INSERT`. Production services may handle `23505` by looking up the existing row, verifying payload alignment, and returning "already enrolled" if policy allows; never blindly treat every `UNIQUE` violation as success.

### 6.2. Key Limitations of This Example

This is a controlled illustration of service-owned JDBC transactions. Production requires **overall deadlines**, SQL timeouts, tracing, retry metrics, pool validation/eviction of broken connections, and driver/framework exception classification. If cleanup or configuration reset throws, preserve the original cause and check connection health before returning it to the pool.

When **rollback fails**, the connection must be treated as untrusted until the pool/driver proves it safe. When **`COMMIT` throws a connection error**, whether it committed may be unknown; the example's **`40001`/`40P01`-only** retry policy intentionally avoids auto-retrying arbitrary connection failures.

**Never make HTTP calls, send emails, or publish external events inside `enrollOnce`.** A retried transaction runs its body multiple times; external side effects do not roll back with the database.

## 7. Errors During `COMMIT`: Limits of Retrying

A technically retryable error is not always safe to retry at the business level.

Consider this sequence:

~~~text
Client -> DB:  COMMIT transfer of 1,000,000 VND
DB:            Committed
Network:       Connection drops before reply reaches client
Client:        Sees SQLException
~~~

From the client's perspective, **you cannot conclude from a `SQLException` alone that `COMMIT` failed**. Immediately starting a new transaction with a fresh request ID could credit the recipient twice.

For non-repeatable actions like payments, orders, or grants, you need:

1. A **stable operation ID / idempotency key** for the logical request.
2. **Writing the operation ID and business changes in the same transaction** so a successful commit leaves verifiable evidence.
3. **Reconciling against the authoritative data store** after connectivity recovers to verify whether the key exists and matches the original payload.
4. **Re-executing only** according to an explicit idempotency protocol; never equate "no response received" with "not executed."

For **`40001`**, where the DBMS guarantees the transaction was aborted, rerunning the full transaction is standard. For network/timeout errors around `COMMIT`, take the **unknown commit outcome** path and reconcile first.

## 8. Retrying with Spring and ORMs

In Spring apps, transactions commonly live on Spring-managed service methods:

~~~java
@Service
public class EnrollmentCommandService {
    private final EnrollmentRepository repository;

    public EnrollmentCommandService(EnrollmentRepository repository) {
        this.repository = repository;
    }

    @Transactional(isolation = Isolation.SERIALIZABLE)
    public EnrollmentResult enrollOnce(EnrollmentCommand command) {
        EnrollmentResult existing = repository.findExisting(command);
        if (existing != null) {
            return existing;
        }

        int capacity = repository.getCapacity(command.classId());
        long count = repository.countEnrollments(command.classId());

        if (count >= capacity) {
            return EnrollmentResult.full();
        }

        repository.insert(command);
        return EnrollmentResult.created();
    }
}
~~~

This is **architectural pseudocode**; types `EnrollmentRepository`, `EnrollmentCommand`, and `EnrollmentResult` are application-defined, and Spring imports are needed for direct compilation.

Crucially, **the retry loop must wrap outside the transaction boundary**. Spring may only encounter a serialization failure when the transaction interceptor commits **after the method returns**. If a retry loop sits inside the **`@Transactional`** method, it will miss commit-time errors or keep retrying inside a transaction marked rollback-only.

A sound structure:

~~~text
HTTP handler / application service
    |
    +-- Retry policy (maxAttempts + backoff + deadline)
           |
           +-- Call @Transactional bean through Spring proxy
                  |
                  +-- check condition -> write -> COMMIT/ROLLBACK
           |
           +-- On 40001/40P01: invoke bean again => fresh transaction
~~~

When using **`@Retryable`**, **`RetryTemplate`**, or custom interceptors, verify **AOP advice ordering** so each attempt genuinely opens a fresh transaction. Calling **`@Transactional`** via **self-invocation** (methods in the same object calling one another) can bypass the proxy, leaving transaction semantics unapplied.

Additionally, JPA/Hibernate may wrap `SQLException` inside ORM exceptions, and Spring may translate them into its own exception hierarchy. Classification logic must inspect **SQLSTATE or vendor codes at the root cause** where appropriate; avoid retrying every **`DataAccessException`**. After a transaction error, an **`EntityManager`/persistence context** holding stale entities must not be reused as valid on retry; every attempt needs a clean transaction and persistence context.

## 9. How to Prevent Retry Storms

A **retry storm** occurs when many requests fail simultaneously and all retry immediately, overloading hot rows or the database further. A resilient retry policy combines:

- **Attempt caps:** e.g., 3, never unbounded.
- **Backoff with jitter:** desynchronizes colliding requests.
- **Deadline limits:** stop retrying once remaining time is too short to matter.
- **Concurrency bounds:** connection pools and request queues are finite; retries consume capacity too.
- **Error classification:** logic errors, `UNIQUE` violations, and permission errors stay out of automatic retry loops.
- **Short transactions:** keep HTTP calls, email sending, and heavy computation outside transactions.
- **Reducing root contention:** standardize lock order, tune indexes, narrow read scope, use atomic `UPDATE`s, or adjust data modeling where fitting.

### 9.1. Deadlocks Require Both Retries and Lock-Order Redesign

Suppose transferring between two accounts: T1 locks account A before B, while T2 locks B before A. Both transactions can wait on each other in a cycle.

Reduce risk by **locking the lower account ID first**, then the other, consistently across all transfer paths. Retries help recover from an isolated deadlock; standardized lock ordering reduces deadlock frequency over the long haul.

~~~text
Wrong:
T1: lock A -> wait for B
T2: lock B -> wait for A

Consistent design:
T1: lock min(A,B) -> lock max(A,B)
T2: lock min(A,B) -> lock max(A,B)
~~~

Locks can increase wait times, so measure under real load. `SERIALIZABLE`/SSI can also generate serialization failures even without symmetric two-lock deadlocks.

### 9.2. Choosing Isolation Levels and Write Mechanisms

A transaction updating a single row via:

~~~sql
UPDATE inventory
SET available = available - 1
WHERE sku = 'SKU-42' AND available > 0;
~~~

performs check and write on the same row to avoid many business contention bugs. The app must confirm **exactly one row updated** and keep related steps in the same transaction. This is often cleaner than "`SELECT` quantity → compute in Java → `UPDATE`."

By contrast, a rule like "at most N records in a set without a coordinating summary row" usually demands strong isolation, explicit locking, or tighter set-update design.

Never pick retries as a substitute for **missing database constraints** or broken concurrency design. Retries only rerun rejected executions; they do not make a flawed algorithm correct.

## 10. Consistency of External Side Effects

A transaction sending a confirmation email **before `COMMIT`** can hit a conflict and roll back after the email went out. On retry, the email can send again even though only one write ultimately commits.

Classify side effects carefully:

| Effect | Automatically Rolls Back with DB Transaction? | Design Direction |
|---|---|---|
| `INSERT`/`UPDATE`/`DELETE` on the same DB and connection | Yes, per DBMS transaction guarantees | Keep inside transaction |
| Sending email/SMS | No | Send post-commit reliably, e.g., outbox + worker |
| HTTP payment gateway call | No | Partner idempotency keys, request state, saga/compensation when appropriate |
| Publishing event to independent message broker | Not by default | Transactional outbox or infrastructure-level coordination |
| Writing technical diagnostic logs | Not necessarily | Safe to repeat when tagged with correlation ID and attempt number |

A **transactional outbox** stores outgoing messages in an outbox table **inside the same transaction as business data**. A separate worker reads committed rows and publishes externally. Downstream consumers still typically need idempotent processing in case of duplicate delivery.

Never publish "reservation succeeded" when a transaction has only inserted a row and **has not committed yet**.

## 11. Measuring Retries to Tell Whether the System Is Healthy or Struggling

An API may report 99.9% success while running every transaction three times underneath; DB load and latency may be climbing dangerously. Measure **both final outcomes and attempt costs**.

Recommended metrics:

| Metric | How to Read It |
|---|---|
| **`transaction_attempts_total`** | Total executions, including initial try and all retries |
| **`transaction_retry_total{reason}`** | Retries broken down by `40001`, `40P01`, or classified reason |
| **`transaction_retry_exhausted_total`** | Requests that exhausted retry budget without completing |
| **`transaction_duration_ms`** | Per-attempt duration |
| **`request_duration_ms`** | End-to-end duration including all attempts and backoff |
| **`transaction_commits_total`** | Successfully committed transactions |
| **deadlock / serialization failure rate** | Contention rate requiring DB and app resolution |
| **`pool_active_connections` / queue wait** | Sign that retries are starving the connection pool |

In PostgreSQL, inspect aggregate database stats:

~~~sql
SELECT datname, xact_commit, xact_rollback, deadlocks
FROM pg_stat_database
WHERE datname = current_database();
~~~

**`xact_rollback` does not count only `40001` errors**—it includes rollbacks from all causes. To measure retry rates accurately, emit application metrics classified by **SQLSTATE** alongside DB logs. **`deadlocks`** also does not capture all serialization failures.

Inspect long-running open transactions:

~~~sql
SELECT pid, state, now() - xact_start AS transaction_age,
       wait_event_type, wait_event
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start;
~~~

Observability must respect access permissions and logging policies. Never log sensitive data, passwords, or full request bodies inside retry messages.

### 11.1. Controlled Concurrency Testing

A useful test should:

1. Create a class with small capacity, e.g., **`1` or `2`** spots.
2. Use multiple Java threads and independent connections to submit near-simultaneous enrollments, each with its own `requestId`.
3. Ensure every run executes checks and `INSERT` inside the same `SERIALIZABLE` transaction.
4. Record total attempts, `40001`/`40P01` counts, `CREATED`/`FULL` results, latency, and connection usage.
5. Verify afterward that **`COUNT(class_enrollments) <= capacity`**.
6. Rerun with a duplicated `requestId` and capped retry config to verify no duplicate enrollments are created.

Tests must synchronize overlapping execution sufficiently; running two requests sequentially proves nothing against write skew. For ambiguous `COMMIT` error handling, add dedicated idempotency reconciliation tests.

## 12. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Retrying **only the final `UPDATE`/`INSERT`** | Acts on stale reads | Retry the whole transaction including `SELECT`s |
| Retrying on the same aborted transaction | DBMS keeps rejecting statements | Roll back and open a fresh transaction |
| Retrying every `SQLException` | Infinitely loops data errors or duplicates effects | Use a DBMS-specific transient-error allowlist |
| Infinite retries without backoff | Retry storm, rising load and latency | `maxAttempts` + jitter + deadline |
| Sleeping while still holding connections/locks | Increases contention and starves pools | Clean up transaction before sleeping |
| Sending emails directly inside attempts | Emails can send multiple times | Outbox or reliable post-commit dispatch |
| Retrying `COMMIT` network errors like `40001` | Can double-apply committed operations | Idempotency keys and reconciliation |
| Swallowing SQL errors and committing anyway | Saves half-finished state | Mark failure, roll back, and surface error |
| Placing Spring retries inside `@Transactional` | Loops inside broken tx; misses commit errors | Wrap retry outside transaction proxy |
| Not measuring attempts and `40001` rates | Hides real DB cost and rising contention | Instrument per-attempt and end-to-end metrics |
| No timeout bounds | Requests stall despite repeated SQL aborts | Deadlines, statement timeouts, and retry caps |

## 13. Scenario Exercises

### Exercise 1. Serialization Failure at `COMMIT`

An app runs `SELECT` to check count, `INSERT`s enrollment, and calls `COMMIT`. JDBC throws **`SQLSTATE 40001`**. An engineer reruns only the `INSERT` because "the `SELECT` succeeded." What is wrong?

**Hint:** the entire snapshot and decision of the old attempt were rejected. The fresh run must open a new transaction, re-read and re-check remaining capacity, then decide whether to `INSERT`.

### Exercise 2. Handling `UNIQUE` Violations

Two requests generate the same order code **`ORDER-100`**. The second gets **`23505`**. Should you unconditionally retry three times?

**Hint:** no. If the code is deterministic, retrying keeps colliding. Determine whether this is an idempotent request with identical payload, an ID-generation bug, or a conflict solvable by generating a new code per verified policy.

### Exercise 3. Retrying After `COMMIT` Timeout

A client submits a payment transaction and loses connection during `COMMIT`. Can it default to creating a new request with a different ID?

**Hint:** no. The transaction may already have committed. Reconcile using a stable operation ID against the authoritative store to avoid double-charging.

### Exercise 4. Two-Account Deadlock

T1 locks account 10 before 20; T2 locks account 20 before 10. Name two ways to reduce failures.

**Hint:** (1) acquire locks in consistent ID order; (2) for transient deadlocks, roll back and retry the entire transaction with bounds/backoff. Re-measure deadlock rate after the fix.

### Exercise 5. Sizing a Retry Budget

A booking API has a 1-second deadline, and each attempt can take up to 400 ms. Is configuring up to five attempts with 100–500 ms backoff suitable?

**Hint:** usually not. In the worst case, even three attempts exceed the deadline. Align per-attempt timeouts, backoff, and total request deadline.

### Exercise 6. Spring Transaction Proxy

A **`@Transactional`** service contains an internal retry loop catching **`DataAccessException`**. Why can it still fail at commit?

**Hint:** commit occurs in the transaction interceptor after the method returns; an internal loop cannot catch commit-time errors. Retries must wrap outside each proxied call so each gets a fresh transaction.

### Exercise 7. Interpreting Metrics

After deployment, end-to-end success rate stays flat while **`transaction_attempts_total / transaction_commits_total`** climbs from ~1 to 2.5. How do you interpret this?

**Hint:** the system is doing far more DB work per committed transaction. Check contention, hot keys, transaction duration, retry policy, and concurrent load even if users do not yet see errors.

## 14. Key Takeaways and Application

**Retrying transactions on conflict** is part of concurrency control design, not just a `catch` loop. Retries make sense only when **the DBMS reports a transient error and repeating the business operation is safe**. In PostgreSQL, two common signals are **`40001`** (serialization failure) and **`40P01`** (deadlock), yet attempts must still be bounded and aligned with deadlines.

Every new attempt needs a **new transaction, fresh reads, and fresh business decisions**. Wait during backoff outside transactions; keep external side effects out of repeatable scopes; use idempotency and reconciliation when `COMMIT` outcomes are unclear. Finally, track conflict and retry rates to uncover root causes like inconsistent lock ordering, overly long transactions, or overly broad read scopes. That is how you keep data consistent, sustain performance, and run Java persistence reliably.
