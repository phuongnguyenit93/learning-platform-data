# Distinguishing flushStatements from transaction commit

`flushStatements()` and `commit()` solve two different tasks. With a batch executor, flush sends pending statements to JDBC to execute and retrieve results. Commit completes the transaction according to the transaction manager in use.

A statement executed in the database is not necessarily committed. If it is inside a non-auto-commit JDBC transaction, the application can still roll back after flushing. Conversely, committing on a batch session typically must execute any remaining pending statements before completing the transaction.

This lesson primarily examines plain MyBatis with `JdbcTransactionFactory` and `autoCommit = false`. When using Spring or another coordinator, the party holding commit authority changes, but the distinction between batch execution and transaction completion remains.

## 1. Three states to distinguish

```mermaid
flowchart LR
    A[Mapper call queues statement in batch] --> B[flushStatements]
    B --> C[Statements executed inside transaction]
    C --> D[commit]
    D --> E[Changes committed]
    C --> F[rollback]
    F --> G[Uncommitted changes canceled]
```

| State | What has happened | What cannot yet be concluded |
| --- | --- | --- |
| Queued in batch | MyBatis/JDBC is holding pending operations | DB has executed them or constraints have been fully checked |
| Flushed | Pending batch was requested to execute and returned results or errors | Transaction is committed |
| Committed per active protocol | Transaction unit has been completed | Caches or external systems automatically synchronize every state |

If a connection error occurs at commit time, the caller can also face an undetermined server-side outcome. Therefore, do not turn a commit exception into definitive proof that no changes were saved.

## 2. Executor type determines whether a pending batch exists

| Executor | Typical DML execution behavior | Role of flushStatements |
| --- | --- | --- |
| SIMPLE | Statement executes when the operation is called | Usually no batch queue to return results from |
| REUSE | Reuses matching JDBC statements but still executes operations under that mechanism | Not a batch-accumulation mode merely because of reuse |
| BATCH | Can accumulate statements to execute in batches | Actively executes pending batch and returns BatchResult |

Opening a batch session in plain MyBatis JDBC:

```java
try (SqlSession session = sqlSessionFactory.openSession(
        ExecutorType.BATCH, false)) {
    // Queue statements, flush, and commit according to design.
}
```

`ExecutorType` and `SqlSession` belong to `org.apache.ibatis.session`.

Choosing BATCH does not automatically enable auto-commit. Turning off auto-commit also does not automatically enable batch. These are two independent choices: one about how operations are sent, and one about transaction boundaries.

## 3. Contract of flushStatements

Signature:

```java
List<BatchResult> flushStatements();
```

`BatchResult` belongs to `org.apache.ibatis.executor`.

With a pending batch, this call can:

- Execute the accumulated groups of statements.
- Receive update counts from the driver.
- Populate generated keys on parameter objects when configuration and driver support it.
- Surface errors such as unique constraint violations or other JDBC errors.
- Release batch resources already processed according to executor behavior.

It is not a commit command. The newly executed changes remain subject to the current transaction if the connection is non-auto-commit.

If no batch is pending, the returned list may be empty. That does not prove the transaction has no changes: statements may have been executed earlier via SIMPLE, or flushed at another point.

## 4. Immediate return value from a mapper is not the final batch result

Example:

```java
int result = mapper.insert(account);
```

With SIMPLE, `result` is usually the affected row count. With BATCH, it may be an internal value indicating the operation was queued in the batch, not the number of rows the DB successfully processed.

Do not use the following logic for batch:

```java
if (mapper.insert(account) != 1) {
    throw new IllegalStateException("Insert failed");
}
```

Results need to be inspected after the batch executes:

```java
List<BatchResult> results = session.flushStatements();
for (BatchResult result : results) {
    int[] updateCounts = result.getUpdateCounts();
    // Interpret per JDBC and business contract.
}
```

One `BatchResult` may represent an execution group with multiple parameter objects, not necessarily corresponding to a single row or a single mapper call.

## 5. Reading update counts according to JDBC rules

Elements in update counts are not always non-negative integers:

| Value | Meaning to handle |
| --- | --- |
| Non-negative integer | Row count reported by driver for the corresponding operation |
| `Statement.SUCCESS_NO_INFO` | Operation succeeded but driver does not provide a specific count |
| `Statement.EXECUTE_FAILED` | Code indicating the operation failed in the corresponding batch mechanism |

`Statement` belongs to `java.sql`. When a batch fails, the driver may also throw an exception and provide partial results; do not assume you always receive a full array with one element per queued operation.

An illustrative check policy for single-row INSERT, where the application accepts success without a specific count:

```java
private static void verifyInsertResults(List<BatchResult> results) {
    for (BatchResult result : results) {
        for (int count : result.getUpdateCounts()) {
            if (count != 1 && count != Statement.SUCCESS_NO_INFO) {
                throw new IllegalStateException(
                        "Unexpected batch insert result: " + count);
            }
        }
    }
}
```

This is the example's policy, not a universal validator for every DML statement. Multi-row UPDATEs or INSERTs with conflict-skipping rules have different contracts. If business logic strictly requires knowing the exact row count, `SUCCESS_NO_INFO` cannot be treated as proof that the count is 1.

When the driver throws an exception during batch execution, the catch path must handle the failure and transaction; do not merely iterate over received partial results and treat earlier parts as committed.

## 6. Example: flush per chunk, commit once

Suppose table `app_account` has a DB-generated key `id` and a unique `email` column. Mapper:

```java
public interface AccountBatchMapper {
    @Insert("INSERT INTO app_account (email) VALUES (#{email})")
    @Options(useGeneratedKeys = true, keyProperty = "id", keyColumn = "id")
    int insert(NewAccount account);
}
```

Command:

```java
public class NewAccount {
    private Long id;
    private final String email;

    public NewAccount(String email) {
        this.email = email;
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getEmail() {
        return email;
    }
}
```

The annotations belong to `org.apache.ibatis.annotations`. The mapper is registered in a factory configured with JDBC transactions.

Import unit:

```java
public void importAccounts(List<NewAccount> accounts) {
    try (SqlSession session = sqlSessionFactory.openSession(
            ExecutorType.BATCH, false)) {
        try {
            AccountBatchMapper mapper = session.getMapper(AccountBatchMapper.class);
            int pending = 0;

            for (NewAccount account : accounts) {
                mapper.insert(account);
                pending++;
                if (pending == 500) {
                    verifyInsertResults(session.flushStatements());
                    pending = 0;
                }
            }

            if (pending > 0) {
                verifyInsertResults(session.flushStatements());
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

The remaining imports are `java.util.List`, `java.sql.Statement`, `org.apache.ibatis.executor.BatchResult`, `org.apache.ibatis.session.SqlSession`, and `ExecutorType`.

The example has multiple flushes but only one commit point. If the last chunk fails before commit and rollback runs within a valid transaction, the chunks flushed earlier still belong to uncommitted changes that will be canceled.

The threshold 500 is only an example, not an optimal size for every driver. Choose based on statement type, parameter volume, memory, and actual DB behavior.

## 7. Flush bounds the queue, not the entire transaction

Flushing in chunks can reduce the number of parameter objects and statements held waiting by the executor. However:

- The transaction remains open until commit or rollback.
- Write locks and DB resources may continue to be held.
- Undo data, logs, and transaction overhead can continue growing.
- A fully loaded input list still consumes memory even after the internal batch is flushed.

Therefore, "flush every 500" does not mean "memory and locks are always equivalent to 500 rows." Observe both the application side and the database side.

If atomicity must be preserved for the entire job, accepting a long transaction may be a trade-off to evaluate. If splitting commits to shorten transactions, the business contract also changes.

## 8. Committing per chunk is a different boundary

Comparison:

```text
Option A
  queue chunk 1 -> flush
  queue chunk 2 -> flush
  queue chunk 3 -> flush
  commit all

Option B
  queue chunk 1 -> flush -> commit
  queue chunk 2 -> flush -> commit
  queue chunk 3 -> error
```

In Option A, earlier chunks are still uncommitted when chunk 3 runs. In Option B, rolling back chunk 3 cannot undo chunks 1 and 2 that have already committed.

Per-chunk commits can fit large imports when the application has checkpoints, detection of processed data, and a resume mechanism. It is unsuitable if the contract requires the entire file to be applied or canceled together without additional design.

Do not replace `flushStatements()` with `commit()` just to reduce memory and assume atomicity stays unchanged.

## 9. Commit can automatically flush remaining pending batch statements

In standard MyBatis JDBC, the executor's commit path processes pending statements before completing the transaction when needed. Thus, a batch may be executed right at:

```java
session.commit();
```

That explains why a loop of mapper calls throws no error, yet commit throws a constraint exception.

Explicitly calling flush before commit is useful when you need to:

- Detect errors early at chunk boundaries.
- Read `BatchResult` and verify update counts.
- Receive generated keys before subsequent steps under driver-supported contracts.
- Bound the volume of queued operations.

If you let commit flush automatically, the caller does not receive the `BatchResult` list directly from the return value of `commit()`. Choose based on what needs to be observed, not just line count.

## 10. Some queries can trigger a batch flush

The batch executor must ensure pending operations are processed before an eligible JDBC query to preserve operation order. Thus, a SELECT actually sent to the DB by the batch executor can trigger a batch flush prior to reading.

```java
mapper.insert(account);
mapper.findById(someId);
```

Do not use SELECT as an ambiguous substitute for `flushStatements()`. Caching or another execution path can affect whether the query truly hits JDBC, and the caller does not receive `BatchResult` cleanly from a flush intent.

Nor should you conclude that `clearCache()` flushes the batch simply because a subsequent SELECT caused write statements to appear in logs. Clearing local cache and executing batch are two separate operations.

## 11. Ordering, statement grouping, and generated keys

The batch executor can group consecutive operations sharing the same mapped statement and matching SQL. It does not automatically reorder all work into one single group by table type.

Dynamic SQL producing multiple UPDATE or INSERT shapes can produce multiple `BatchResult` groups. A batch having multiple groups does not mean multiple commits.

Regarding generated keys:

- IDs may not be populated immediately after the mapper call.
- Keys can usually only be retrieved once the corresponding batch portion has executed and the driver returns keys.
- An ID assigned after flush still does not prove the transaction has committed.
- If rolled back, Java objects may continue holding the assigned IDs.

Do not assume key ordering or key counts across all drivers. Test accurate assignment per object, especially with multi-row INSERTs or DB-specific mechanisms.

## 12. Rollback handles flushed and pending parts in two ways

In a non-auto-commit JDBC transaction, two types of work can coexist:

```text
chunk A: already flushed, currently uncommitted changes in DB
chunk B: still queued in executor/JDBC batch
```

When rolling back via the proper mechanism:

- Part A is requested to roll back in the DB.
- Part B needs to be discarded, not executed just to be rolled back.

This is why rollback does not mean calling regular flush and then processing results. The executor has a dedicated path for terminating on failure.

If one batch group executed successfully but a later group failed, the earlier group's success is only execution success, not commit success. Under a valid local transaction, the application typically rolls back the entire unit of work rather than trying to infer partial completion from update counts.

If the connection is auto-commit or a component already committed earlier, the ability to roll back everything no longer holds as assumed above. Determine transaction state before interpreting batch errors.

## 13. Calling flush via Mapper or in a Spring application

MyBatis provides the `@Flush` annotation to declare a mapper method as a flush point:

```java
@Flush
List<BatchResult> flush();
```

`@Flush` belongs to `org.apache.ibatis.annotations`. This method needs no separate SQL; it delegates to the session's flush operation. The name `flush` does not mean commit.

In MyBatis-Spring, a template or mapper can be configured with the BATCH executor and use Spring-managed transactions. When an explicit flush is needed, the corresponding supported API can be used, but do not manually call `commit()` or `rollback()` on `SqlSessionTemplate`.

If using a batch template, keep the executor type consistent within the session/transaction scope bound to the factory. Creating another template does not automatically permit switching executor types arbitrarily within the same transaction.

`@Transactional` surrounding multiple flushes can still be a single transaction if configured and invoked properly. Conversely, multiple methods executed in independent transactions do not automatically become atomic just because they share a batch mapper.

## 14. Testing the difference via an error after the first flush

A valuable test case:

1. Prepare unique emails for the first chunk of 500 accounts.
2. Flush the first chunk without committing.
3. In the next chunk, create an INSERT that violates a unique constraint.
4. When flush fails, roll back the unit of work.
5. Use an appropriate observing transaction to verify the first 500 rows were not retained.

Afterward, you can separately test the commit-per-chunk option and verify the first 500 rows persist when the later chunk fails. The two different outcomes demonstrate that the transaction boundary changed.

Additional tests:

| Case | What to verify |
| --- | --- |
| Flush with no pending batch | Appropriate result; do not infer committed |
| Flush then rollback | Executed but uncommitted data is canceled |
| Commit without explicit flush | Pending batch is processed and errors may appear at commit |
| Generated keys after flush | Keys assigned to proper objects, yet rollback still persists no rows |
| Driver returns SUCCESS_NO_INFO | Business policy does not assume count equals 1 |
| Multiple SQL shapes | Multiple BatchResults can occur within one transaction |
| Interleaved SELECT | Does not lose awareness of when batch executes |
| Spring-managed | Flush and service commit boundary coordinate properly |

When observing from another connection, choose an isolation level suited to the test goal. Do not use dirty-read capability as proof that a chunk committed merely because it sees incomplete changes.

## 15. Key takeaways

Flush is a batch execution boundary; commit is a transaction completion boundary. You can flush multiple times and commit once, and flushed changes can still be rolled back in a valid non-auto-commit transaction.

Read batch results after execution time, handle JDBC codes properly, and do not treat generated keys as proof of commit. When changing from per-chunk flush to per-chunk commit, treat it as a change to the atomicity contract and test all corresponding failure paths.