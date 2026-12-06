# Handling Partial Failures and Batch Rollback Scope

When a batch fails, some statements may already have been executed by the database, some belong to the failing group, and some have not been sent yet. That does not mean the data was partially committed.

Rollback scope is governed by the transaction, not by the number of `BatchResult` items, flush calls, or successful entries in update counts. If those executions remain inside a non-auto-commit transaction, the application can roll back the executed-but-uncommitted changes of that transaction.

This lesson focuses on reading error details, preserving rollback boundaries, and choosing a recovery strategy. The primary examples use plain MyBatis, `ExecutorType.BATCH`, `JdbcTransactionFactory`, and `autoCommit = false`.

## 1. Distinguish Three Meanings of "Partial"

| Concept | What actually happened | Does it prove data was partially committed? |
| --- | --- | --- |
| Partial execution | Some statements ran before encountering an error | No |
| Partial result reporting | The driver or exception provides info for only some operations | No |
| Partial commit of overall job | Some transactions committed while others did not complete | Yes, if those commit boundaries actually completed |

Example within the same transaction:

```text
chunk A -> flush succeeded
chunk B -> flush failed
rollback transaction
```

Chunk A executed but did not commit. Rolling back the transaction must still cover it under valid transactional mechanics.

Conversely:

```text
chunk A -> flush -> commit
chunk B -> flush failed -> rollback
```

Rolling back chunk B does not undo chunk A's commit. These are two transactions, even though one import job orchestrates them.

## 2. Errors Can Occur at Multiple Points

A batch mapper call may only queue an operation. Errors like duplicate emails, invalid foreign keys, or data constraints may appear only upon execution.

| Timing | Example error |
| --- | --- |
| Parameter building or binding | Wrong property path, incompatible value type |
| `flushStatements()` | Unique constraint, driver error, or SQL error when batch runs |
| Related query sent to JDBC | Executor must process pending batch before reading |
| `commit()` | Remaining pending batch executes, or DB rejects transaction completion |
| Communication at commit | Connection failure leaves final outcome unknown to caller |

Do not wrap only a mapper call in `try/catch` and assume the rest is risk-free. Both flush boundaries and transaction completion must be covered by the failure-handling strategy.

## 3. One Flush Can Contain Multiple Groups

The batch executor can form groups by mapped statement and matching SQL in the operation sequence. Conceptual example:

```text
group 1: INSERT account
group 2: INSERT profile
group 3: INSERT auxiliary data
```

Suppose group 1 executes successfully, group 2 fails, and MyBatis has not yet executed group 3 in this flush:

```mermaid
flowchart LR
    A[Group 1 executed] --> B[Group 2 failed]
    B --> C[Group 3 not executed]
    B --> D[Rollback transaction]
    A --> D
    D --> E[Undo uncommitted changes of transaction]
```

Within the failing group, the driver may also have partial per-item results according to its batch mechanism. Thus, metadata about completed groups and metadata about individual operations in the failing group exist at two different levels.

Do not assume one `BatchResult` corresponds to one input row. Dynamic SQL or interleaving mapper methods can change how groups are split.

## 4. Read Update Counts Without Over-Interpreting

JDBC codes to distinguish:

| Value | Meaning |
| --- | --- |
| Non-negative number | Row count reported by the driver for that operation |
| `Statement.SUCCESS_NO_INFO` | Executed successfully without a specific row count |
| `Statement.EXECUTE_FAILED` | Failure code in the relevant batch result reporting mechanism |

`Statement` belongs to `java.sql`.

When `BatchUpdateException` occurs, the driver may report results for processed items or report statuses according to whether it continues execution. Do not treat missing positions in the array as operations guaranteed to have succeeded.

Also do not sum negative codes as affected row counts. When exact per-operation confirmation of one row is needed, `SUCCESS_NO_INFO` does not provide enough evidence.

Driver batch optimizations or rewrites can change result granularity. Verify the actual contract before using update counts to produce per-row reports.

## 5. Information from BatchExecutorException

MyBatis may report `BatchExecutorException` in the cause chain of the outer exception. This class belongs to:

```java
org.apache.ibatis.executor.BatchExecutorException
```

Useful information includes:

```java
batchFailure.getSuccessfulBatchResults();
batchFailure.getFailingStatementId();
batchFailure.getFailingSqlStatement();
batchFailure.getBatchUpdateException();
```

| Information | What it is used for | What must not be concluded |
| --- | --- | --- |
| Successful `BatchResult`s before failing group | Knowing which groups finished executing earlier | That they committed |
| Failing statement ID | Identifying the relevant mapped statement | Immediately knowing a single failing input row for sure |
| SQL of failing group | Checking statement shape | Inferring all bound parameter values |
| `BatchUpdateException` | Reading counts, SQLState, driver error code | Knowing full post-commit business state automatically |

This information supports diagnostics and handling decisions. It is not an API to roll back a single batch group selectively.

### Finding Causes Without Depending on a Fixed Wrapper Depth

Example helper:

```java
private static <T extends Throwable> T findCause(
        Throwable failure, Class<T> expectedType) {
    for (Throwable current = failure;
         current != null;
         current = current.getCause()) {
        if (expectedType.isInstance(current)) {
            return expectedType.cast(current);
        }
    }
    return null;
}
```

Inside an error-handling branch:

```java
BatchExecutorException batchFailure =
        findCause(failure, BatchExecutorException.class);

if (batchFailure != null) {
    String statementId = batchFailure.getFailingStatementId();
    int completedGroups = batchFailure.getSuccessfulBatchResults().size();
    BatchUpdateException jdbcFailure = batchFailure.getBatchUpdateException();
    int[] partialCounts = jdbcFailure.getUpdateCounts();
    String sqlState = jdbcFailure.getSQLState();
    int vendorCode = jdbcFailure.getErrorCode();
    // Feed needed metadata into the application's diagnostic mechanism.
}
```

`BatchUpdateException` belongs to `java.sql`. Not every error on the batch path carries this exact cause class, so still handle the case where it is not found.

## 6. Example: Entire Import Within One Transaction

Suppose a table has a unique email column and uses an appropriate transaction mechanism:

```sql
CREATE TABLE app_account (
    id    BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email VARCHAR(320) NOT NULL UNIQUE
);
```

The DDL uses PostgreSQL-style identity syntax; adapt for the target DBMS.

Command carrying source row number for diagnostics:

```java
public final class ImportAccount {
    private final int sourceRowNumber;
    private final String email;

    public ImportAccount(int sourceRowNumber, String email) {
        this.sourceRowNumber = sourceRowNumber;
        this.email = email;
    }

    public int getSourceRowNumber() {
        return sourceRowNumber;
    }

    public String getEmail() {
        return email;
    }
}
```

Mapper:

```java
public interface AccountImportMapper {
    @Insert("INSERT INTO app_account (email) VALUES (#{email})")
    void insert(ImportAccount row);
}
```

`@Insert` belongs to `org.apache.ibatis.annotations`. The command only writes part of its data; the source row number need not be a DB column to be helpful in diagnostic manifests.

Coordination scope:

```java
public void importAll(List<ImportAccount> rows) {
    try (SqlSession session = sqlSessionFactory.openSession(
            ExecutorType.BATCH, false)) {
        try {
            AccountImportMapper mapper = session.getMapper(AccountImportMapper.class);
            int pending = 0;

            for (ImportAccount row : rows) {
                mapper.insert(row);
                if (++pending == 500) {
                    List<BatchResult> executed = session.flushStatements();
                    // Inspect or store execution metadata per the required contract.
                    pending = 0;
                }
            }
            if (pending > 0) {
                session.flushStatements();
            }

            session.commit();
        } catch (RuntimeException | Error failure) {
            try {
                session.rollback();
            } catch (RuntimeException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        }
    }
}
```

Related imports:

```java
import java.util.List;
import org.apache.ibatis.executor.BatchResult;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;
```

The example emphasizes rollback scope. If business rules require verifying concrete row counts, inspect results of every flush according to the driver's policy rather than capturing them unused and ignoring that requirement.

500 is an illustrative size. Multiple flushes occur with only one commit, so an error in a later chunk before commit must still roll back flushed changes from earlier chunks.

## 7. Rollback Scope Is Not "Just the Latest Flushed Chunk"

In the example above:

```text
rows 1..500: flush succeeded
rows 501..750: processing, an INSERT violates unique constraint
rollback transaction
```

The expected result is that no new records from the entire import remain, even though the first 500 rows were executed by the DB.

`session.rollback()` does not take a `BatchResult` or a chunk index to undo only that chunk. It operates on the active transaction according to the configured management mechanism.

Remaining pending work must also be discarded via the executor's rollback path, not executed further only to be undone. After an error, a flush returning an empty list does not prove the DB rolled back or committed; the executor may have cleared the pending queue during error handling.

Close out the unit of work cleanly and release the session. Do not keep using a failed session scope as if all state remained intact.

## 8. Conditions That Prevent Rollback from Covering the Entire Task

| Condition | Limitation |
| --- | --- |
| Auto-commit is enabled | Completed statements or groups may no longer sit inside the transaction to roll back |
| An earlier chunk already committed | Current rollback does not undo committed chunks |
| Child repository opens and commits its own session | Not sharing the caller's boundary |
| Table or resource lacks required transaction support | Local rollback cannot undo all effects |
| Writing to a different DataSource | Not automatically part of the same local transaction |
| Side effects outside the DB | Notifications, files, or external APIs do not roll back with JDBC |

Confirm these conditions before claiming "the batch rolls back completely". BATCH does not provide atomicity on its own; a valid transaction creates that boundary.

## 9. Choose All-or-Nothing vs. Per-Chunk Before Writing Recovery

### Entire Task Must Be Atomic

One transaction wraps all required work. You can flush multiple times to bound pending queues, but commit only after the entire task satisfies the contract.

When any step fails, roll back the entire unit of work and report failure. Count metadata aids diagnostics; it must not be used to announce partial persistence when the transaction is about to be aborted.

### Each Chunk Can Complete Independently

Each chunk has its own transaction and durable checkpoint:

```text
chunk A -> commit
chunk B -> commit
chunk C -> error, rollback C
```

A and B are retained. The application must know how to resume from C, prevent reprocessing committed chunks, and report accurately that the overall job only completed partially.

If checkpoints reside in the same DB, design them to update inside the same transaction as the chunk's effects. Storing checkpoints in a separate resource introduces a gap requiring coordination.

## 10. Do Not Retry Blindly Based on Partial Counts

A dangerous pattern is taking positions that look successful and retrying only the rest without verifying whether the transaction rolled back or committed.

| Verified state | Recovery approach to consider |
| --- | --- |
| Uncommitted, full rollback succeeded | Retry a fresh unit of work per error policy |
| Some chunks committed with reliable checkpoint | Resume from recorded boundary |
| Commit has indeterminate outcome | Reconcile data via request key or idempotency mechanism |
| Permanent data error | Fix or reject per contract; do not retry indefinitely |
| Transient concurrency or resource error | Limited retry in a new transaction if contract permits |

Do not use objects already populated with IDs as proof that rows committed. A DB rollback does not automatically clear IDs or restore Java object state.

Retries require stable inputs, appropriate business keys, and a fresh transaction boundary. A failed transaction is not a sound base for sending more statements hoping it recovers.

## 11. If You Need to Pinpoint Failing Input Rows

A batch may not isolate a single input row, especially when the driver rewrites statements or returns incomplete counts.

Strategies available once the contract is clear:

- Pre-validate format errors and constraints verifiable without contending on live data.
- Keep an input manifest containing import ID, chunk ID, source row number, and business key.
- Load data into a staging area, then validate or apply in appropriate stages.
- After rollback, test smaller groups in a fresh transaction to isolate data errors when the contract allows.

Pre-validation does not replace DB constraints because concurrent data can change. Isolating by splitting is not free either: it can alter ordering, commit boundaries, and row-to-row interactions.

If splitting a failing group in half and committing valid halves, the system shifts to a partial-success contract. State that explicitly rather than describing it as a retry preserving full-file atomicity.

Apply error isolation only to appropriately classified error types. A transient connection drop does not prove a specific row's data is invalid.

## 12. Savepoints Do Not Automatically Roll Back One BatchResult Group

JDBC supports savepoints in capable environments, yet batch queues and transaction savepoints are not automatically the same construct.

If you place a savepoint while statements are still pending, then flush and partially roll back, you must know precisely what executed before versus after the savepoint. Local cache, parameter objects, and executor state must also stay coordinated.

Standard `SqlSession.rollback()` rolls back the current transaction per contract; it does not automatically target a savepoint at the most recent flush chunk. Do not insert raw JDBC savepoint calls as a quick fix without testing the entire lifecycle.

If business rules only permit all-or-nothing units of work, savepoints are no reason to retain earlier work after failure. If partial success is needed, designing explicit boundaries and recovery records is usually easier to reason about than hidden mid-session state chains.

## 13. Error Handling with MyBatis-Spring

In Spring, batch mappers or templates participate in transactions managed by the transaction manager. When a flush fails, propagate the failure or mark rollback through supported mechanisms.

Do not call commit or rollback manually on `SqlSessionTemplate`. Those manual management APIs do not share the same contract as a raw session.

A `@Transactional` method catching an error and returning a "partial success" status can produce unintended outcomes:

- The transaction may already be marked rollback-only and be rejected at the outer boundary.
- If the error was swallowed without marking the transaction as expected, code may attempt to complete an invalid unit of work.
- Callers may receive reports mismatched with actually committed data.

Place rollback policies and response statuses at the right boundary. If using checked exceptions, configure rollback rules accordingly rather than assuming all exceptions behave like `RuntimeException`.

Independent transactions or different propagation settings also alter rollback scope. A step committed in a separate transaction is not undone merely because an outer service fails.

## 14. Diagnostics Need Sufficient Context Without Equating Flush to Commit

A useful diagnostic record can include:

| Field | Purpose |
| --- | --- |
| Import ID and chunk ID | Identifies unit of work |
| Source row number range | Links back to original input |
| Mapped statement ID | Identifies MyBatis operation |
| SQLState and driver code | Classifies root cause by environment |
| Completed group count prior to failing group | Understands execution progress before failure |
| Received update counts | Preserves execution evidence including special status codes |
| Whether commit was requested | Distinguishes pre-commit error from reconciliation case |
| Rollback outcome or indeterminate status | Guides subsequent recovery |

Do not log "500 rows saved" merely because 500 rows flushed. Log "500 operations executed, transaction uncommitted" if that reflects actual state.

Preserve the original exception and attach rollback failure details without masking the root cause. If transaction outcome cannot be confirmed after a connection error, mark it indeterminate rather than guessing absolute success or failure.

## 15. Testing Failure After a Successful Flush

An important test case:

1. Prepare 500 valid, non-duplicate emails.
2. Flush the first group inside an uncommitted transaction.
3. In the next group, submit an already-existing email to trigger a unique violation.
4. Roll back the transaction after the error.
5. Inspect from an appropriate transaction to confirm no new rows from the first group remain.

Then separately test a per-chunk commit contract and confirm committed chunks persist when a later chunk fails. Together, these two tests prove distinct rollback scopes.

Additional cases:

| Test case | Expectation |
| --- | --- |
| Error in first group | Never announce success from immediate mapper return values |
| Earlier group succeeds, later group fails | Successful counts are not treated as committed |
| Driver returns `SUCCESS_NO_INFO` | Handling policy never turns it into 1 |
| Multiple mapped statements in flush | Group-to-input correlation does not get mixed up |
| Rollback error | Original exception preserved; resources closed properly |
| Connection error at commit | Recovery uses reconciliation/idempotency on indeterminate result |
| Retry | Produces no duplicate records or effects outside contract |
| Spring | Real proxy and transaction manager paths roll back properly |

Do not merely mock a mapper throwing an exception if the goal is proving JDBC rollback. Test against an appropriate database and driver, while noting that test-framework-managed transactions can mask application boundaries.

## 16. Key Takeaways

A partial batch failure conveys information about execution progress or result observability. It does not automatically mean data was partially committed. Rollback covers the current transaction, including flushed-but-uncommitted chunks within valid transactional boundaries.

Decide between whole-job atomicity and per-chunk atomicity before writing recovery logic. Keep an input manifest, interpret exceptions and update counts accurately, roll back explicitly, and retry only after verifying transaction state and required idempotency contracts.