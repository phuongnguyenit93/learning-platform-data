# Distinguishing a Successful Batch Flush from a Committed Transaction

A successful `flushStatements()` indicates that pending commands were sent to JDBC and executed by the driver according to the returned results. Inside a non-auto-commit transaction, that does not mean data has been finalized. Changes can still roll back or encounter an error at commit.

Therefore, an application must distinguish at least three milestones: added to batch, batch executed, and transaction confirmed. Progress reporting, event emission, and post-failure retries must align with the right milestone.

## 1. Milestones of a Write Batch

```text
Mapper call
    -> Bind parameters and addBatch
    -> flushStatements / executeBatch
    -> Inspect execution results
    -> commit
    -> Caller receives confirmation of success
```

| Milestone | What can be concluded? | What cannot yet be concluded? |
| --- | --- | --- |
| Added to batch | Executor accepted the command in current flow | SQL has definitely executed |
| Flush succeeded | Commands in this flush executed per driver info | Transaction has committed |
| `BatchResult` checked | Additional evidence of row counts/execution status | All remaining commit conditions are guaranteed to succeed |
| Commit returned normally | Client received success result for transaction confirmation | All caches/replicas/other callers observe identical data immediately |
| Error at commit boundary | An incident requires classification | Transaction definitely never committed |

In this lesson, "flush succeeded" means the batch execution call completed normally, not merely that the application wrote some bytes to the network.

## 2. Example: Flushed Yet Still Rollbackable

Suppose a product's initial price is 100000:

```text
Open BATCH session, auto-commit false
    -> Queue price update to 120000
    -> Flush succeeds
    -> Same transaction reads back 120000
    -> Subsequent business step fails
    -> Rollback

A new transaction reads again:
    -> Stored price is still 100000
```

There is no contradiction: a transaction can read its own uncommitted changes, while rollback still undoes that work per the database's transactionality.

If code logs "flushed 1,000 commands" and then notifies "successfully saved 1,000 updates", the application is conflating two different milestones. An error at the end of the transaction can undo everything just reported as saved.

This example assumes transactional tables and engine, commands sharing one connection/transaction, and no intermediate commits.

## 3. Auto-Commit Changes the Interpretation

| Mode | After flush succeeds |
| --- | --- |
| Auto-commit false | Executed changes still await the transaction decision |
| Auto-commit true | Statements may be confirmed under JDBC/driver auto boundaries; no promise the whole batch is one atomic transaction |
| Framework-managed transaction | Must wait for the transaction manager boundary to finish per configuration |

Do not assume auto-commit true is a simple way to make an entire batch atomic. If one portion is confirmed while another fails, subsequent rollback cannot undo what already committed.

With plain MyBatis and a unit of work needing atomicity, typically disable auto-commit and commit intentionally. With Spring, use the transaction manager and properly integrated mappers rather than opening a separate auto-commit session for part of the operations.

## 4. Illustrative Mapper and Model

Example using Java 17:

```java
package example.model;

import java.math.BigDecimal;
import java.util.Objects;

public record PriceChange(long productId, BigDecimal price) {
    public PriceChange {
        Objects.requireNonNull(price, "price is required");
        if (price.signum() < 0) {
            throw new IllegalArgumentException("price must not be negative");
        }
    }
}
```

Mapper:

```java
package example.persistence;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Update;

public interface ProductBatchMapper {

    @Update("UPDATE product SET unit_price = #{price} WHERE id = #{id}")
    void updatePrice(@Param("id") long id, @Param("price") BigDecimal price);
}
```

`void` on the write method makes explicit that callers do not receive a final row count when queuing the command into the batch. If using `int`, never treat `BatchExecutor`'s sentinel as updated rows.

## 5. Separating Flush Points and Commit Points in Code

```java
package example.service;

import example.model.PriceChange;
import example.persistence.ProductBatchMapper;
import java.sql.Statement;
import java.util.List;
import org.apache.ibatis.executor.BatchResult;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class BatchPriceService {
    private final SqlSessionFactory factory;

    public BatchPriceService(SqlSessionFactory factory) {
        this.factory = factory;
    }

    public void executeAndCommit(List<PriceChange> changes) {
        try (SqlSession session = factory.openSession(ExecutorType.BATCH, false)) {
            try {
                ProductBatchMapper mapper =
                        session.getMapper(ProductBatchMapper.class);

                for (PriceChange change : changes) {
                    mapper.updatePrice(change.productId(), change.price());
                }

                List<BatchResult> executed = session.flushStatements();
                verifyExecution(executed);
                // Up to here: executed, not yet commit confirmation.

                session.commit();
                // Only here has commit returned normally.
            } catch (RuntimeException failure) {
                try {
                    session.rollback();
                } catch (RuntimeException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

    private static void verifyExecution(List<BatchResult> results) {
        for (BatchResult result : results) {
            for (int count : result.getUpdateCounts()) {
                if (count < 0 && count != Statement.SUCCESS_NO_INFO) {
                    throw new IllegalStateException("A batch command failed");
                }
            }
        }
    }
}
```

This example assumes the mapper is registered, uses an appropriate JDBC transaction, and list size is bounded by the application. For large datasets, you can flush across multiple chunks while still committing once at the end.

`verifyExecution` checks only execution status and accepts success without a specific row count. It does not require every update to affect exactly one row; if business rules mandate that, add a verification policy and handle driver reporting limits.

The handler preserves rollback failures via `addSuppressed`. Attempting rollback on error is not proof that a commit that already occurred can be undone; errors at the commit boundary also need separate classification.

## 6. BatchResult Proves Execution, Not Commit

`BatchResult` contains metadata for flushed statement groups, including SQL, parameters, and update counts when provided by the driver.

| JDBC result | Interpretation |
| --- | --- |
| Non-negative number | Row count reported by driver per its rules |
| `Statement.SUCCESS_NO_INFO` | Command succeeded without an exact row count |
| `Statement.EXECUTE_FAILED` | Failure status in relevant batch metadata |

Do not sum all values in update counts like ordinary row counts. Do not use array length as proof that all business records exist exactly as requested.

Even when every update count is `1`, the transaction may not have committed yet. A deferred constraint, conflict, or failure during confirmation can make the transaction outcome differ from what the application inferred from batch execution alone.

When the driver gives no exact row counts, decide whether that level of evidence is acceptable. A requirement that "every input code must match one row" is not satisfied solely because the driver reported successful execution.

## 7. Commit Can Automatically Flush Remaining Pending Work

If no explicit flush is called, `session.commit()` must process pending batches before confirming the transaction.

```text
commit()
    -> Execute pending batch
    -> End transaction
```

Thus, an exception raised on the `commit()` line may be a statement error inside the batch rather than an error sending COMMIT itself to the database.

Separating an explicit flush point helps when results must be inspected and failure stages observed. Even so, it does not guarantee a future commit will succeed.

A query actually reaching `BatchExecutor` can also flush before reading. Results of that implicit flush are not returned by the SELECT as `BatchResult`; when counts must be checked, use an explicit flush point. Queries answered from cache must be evaluated separately and are not a guarantee that the batch ran.

## 8. Multiple Flushes Can Still Roll Back Together

```text
Chunk 1 -> Flush succeeded
Chunk 2 -> Flush succeeded
Chunk 3 -> Error
Rollback transaction
```

If no commit occurred between chunks and changes share a rollback-capable transaction, chunks 1 and 2 are also undone with the uncommitted work.

Compare with:

```text
Chunk 1 -> Flush -> Commit
Chunk 2 -> Flush -> Commit
Chunk 3 -> Error -> Rollback
```

In the second flow, rolling back chunk 3 does not undo the two committed chunks. Splitting commits changes the contract to partial completion, rather than being merely a batch memory-saving technique.

Flushing reduces pending state in the executor, yet database locks or transaction resources can remain held until commit/rollback. Do not infer shortened transaction hold times from the number of flushes.

## 9. Data Re-Read Before Commit Is Not Proof of Durable Persistence

After flush, a SELECT in the same transaction can observe the new price. A re-read object or an assigned generated key may also exist in application memory prior to commit.

Those facts show a step in the pipeline completed:

```text
Generated key present
    -> Execution/key mechanism supplied the value.

Same transaction reads new row
    -> Transaction observes its own changes.
```

They do not replace commit confirmation. If rollback follows, Java objects can still hold keys or values describing state that was undone in the database.

When verifying committed data, use an appropriate read scope from another session/transaction. Also account for caches, snapshots, and read sources; a stale replica or a transaction holding an older snapshot may not yet see a new commit even though the write transaction succeeded.

## 10. Report Progress Using Exact Milestone Names

For an import job, separate metrics:

| Metric | Meaning |
| --- | --- |
| Commands received/prepared | Input accepted and prepared for processing |
| Added to batch | Executor holds the operations |
| Flushed/executed | Batch execution completed per driver information |
| Exact row count | Sum of rows from valid counts, without mixing unspecified statuses |
| Units confirmed committed | Transaction confirmed successful based on available evidence |
| Units with indeterminate outcome | Boundary error requiring reconciliation |

Never relabel "flushed" as "saved completely" if commit still lies ahead. Users or monitoring systems may make decisions based on that label.

If updating job status to `COMPLETED` in the same transaction as the data, that status commits together with the entire unit of work. If writing progress in a separate transaction for real-time visibility, keep status names accurate so they reflect that business data may still be uncommitted.

An in-memory log or internal callback is not a durable marker for crash recovery.

## 11. Spring Finalizes Transactions After the Method Body

In a `@Transactional` service, the method body may have already flushed and built a return value while the transaction proxy still has to commit afterward.

```text
Service body:
    Add batch
    Flush
    Check results
    Return

Transaction interceptor:
    Commit
    Return result to caller or throw error
```

Logging "business committed" inside the method body immediately after flush runs ahead of the transaction manager's decision.

Actions required post-commit must attach to the application's proper transaction-completion mechanism. If an action must be guaranteed even across process crashes, consider recording intent like an outbox in the same transaction instead of relying solely on a non-durable callback.

Do not manually call commit/rollback on a MyBatis-Spring-managed session to "lock in" a batch early. Doing so breaks the transaction management contract or is disallowed by the integration layer.

## 12. Errors at Commit Can Leave Outcomes Indeterminate

If the connection drops right at commit, either possibility fits the client-side error:

- The server did not commit and the transaction was not confirmed.
- The server committed, but the success response never reached the client.

Beyond network issues, an error in post-commit processing also needs accurate classification. An exception along the completion path does not automatically revert already-committed data.

Therefore, after an indeterminate failure, never blindly resubmit the whole batch with new identifiers. Reconcile against the authoritative data source using a stable request/job ID and an appropriate idempotency mechanism.

If a result marker is written in the same transaction and published only when all work completes, it can assist reconciliation. Not finding the marker in one immediate read is not necessarily proof of rollback if the old transaction is still finishing or the read path hits a stale replica/cache.

## 13. Rollback Is Not an Operation to Flush Pending Batches

When an error occurs:

```text
Flushed-but-uncommitted portion
    -> May need rollback in the DB.

Pending portion in executor
    -> Discard; no need to execute further.
```

Do not flush pending work inside a catch block thinking "send everything before closing". Once business logic has failed, doing so can run unwanted SQL.

Closing a session is not a way to request commit either. Raw sessions require explicit ending boundaries and resource cleanup even on error paths. Sessions/connections broken after communication failures must not be reused as normal transactional environments.

## 14. Testing Each Milestone Separately

An integration test suite should include:

| Scenario | Evidence to verify |
| --- | --- |
| Commands added but not flushed | Do not treat mapper return as final row count |
| Flush succeeded then rollback | Uncommitted data is undone |
| Flush then read in same transaction | Reads own changes yet still rolls back |
| Multiple flushed chunks, last fails | Whole uncommitted work rolls back per contract |
| Flush and commit succeed | Another session/transaction reads confirmed state under proper source/caching |
| Error in flush triggered by commit | Distinguish statement execution error from transaction confirmation error |
| Simulate DB committed while client receives error | Retry/reconciliation does not duplicate business effects |
| Transactional Spring service | Progress and notifications align with when the proxy completes |

A test that only mocks `flushStatements()` returning a success list does not prove commit or rollback works. A test verifying only mapper call counts does not prove the driver executed a batch.

Data tests should observe from an independent scope when verifying persisted state. If a test wraps everything in an outer test transaction, recognize that it can alter the commit scope of the code under test.

## 15. How to Read a Batch Job's Status

Ask in order: have commands entered the batch, has the batch executed, have results been checked, has the transaction been confirmed, and has the caller received confirmation or does reconciliation remain necessary?

The answers can differ at any given moment. Keeping them distinct lets the application report progress accurately, roll back uncommitted work properly, and recover from errors without mistaking a successful flush for durable persistence of the entire business operation.