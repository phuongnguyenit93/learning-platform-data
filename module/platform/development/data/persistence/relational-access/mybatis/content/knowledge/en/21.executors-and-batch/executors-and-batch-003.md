# Grouping Update Operations with ExecutorType.BATCH

`ExecutorType.BATCH` allows MyBatis to accumulate write operations into a JDBC batch and execute them upon flush. For many update statements sharing the same structure, this can reduce repeated execution overhead and leverage the driver's batching capabilities.

Batching changes execution timing and how results are received. A mapper call returning without error does not mean the SQL has run yet, the immediate return value is not the final updated row count, and flushing does not mean committing the transaction.

## 1. From Per-Call Updates to Batch Accumulation

With SIMPLE, the standard write flow looks like:

```text
Mapper call 1 -> Execute update
Mapper call 2 -> Execute update
Mapper call 3 -> Execute update
```

With BATCH:

```text
Mapper call 1 -> Bind parameters -> Add batch
Mapper call 2 -> Bind parameters -> Add batch
Mapper call 3 -> Bind parameters -> Add batch

Flush -> JDBC executeBatch -> Receive results
Commit -> Confirm transaction if not auto-commit
```

The driver may perform its own optimizations or rewrites. Do not interpret batching as a guarantee that all commands use exactly one network round trip or are converted into a single SQL statement.

Atomicity comes from transaction boundaries and database capabilities, not from the executor name.

## 2. Opening a Non-Auto-Commit BATCH Session

```java
try (org.apache.ibatis.session.SqlSession session = factory.openSession(
        org.apache.ibatis.session.ExecutorType.BATCH, false)) {
    // Accumulate commands, flush, then commit or rollback.
}
```

`ExecutorType.BATCH` and `false` address two distinct concerns:

| Choice | Role |
| --- | --- |
| BATCH | Accumulates write statements for JDBC batch execution |
| Auto-commit false | Holds executed changes pending a joint commit/rollback decision |

Do not rely on auto-commit true to guarantee that the entire batch succeeds or rolls back together. If the driver executes part of a batch and then encounters an error, portions already auto-committed may no longer be undoable as desired.

## 3. Which Operations Does MyBatis Group Together?

In the standard `BatchExecutor` mechanism, continuing to add to the current group depends on having the same `MappedStatement` and the same generated SQL string, in contiguous order.

Example:

```text
A, A, A       -> Can form one batch group
A, B, A       -> Separate groups A, B, A in order
```

Even if two statements both update table `product`, they do not automatically belong to the same group. A different mapper method, a different dynamic SQL branch, or a different placeholder count can produce a different SQL structure.

Different parameter values do not prevent grouping when the SQL template remains identical:

```sql
UPDATE product SET unit_price = ? WHERE id = ?
```

```text
Parameter set 1: [120000, 42]
Parameter set 2: [150000, 43]
Parameter set 3: [180000, 44]
```

This is one reason workloads with uniform updates are good candidates for evaluating batching. If you want to reorder commands to improve grouping, verify whether reordering alters business logic, constraints, or locking behavior.

## 4. Mappers Do Not Read Row Counts Immediately After Each Call

The illustrative mapper uses `void` to avoid creating an expectation of an immediate final row count:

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

If a mapper method is declared to return `int`, `BatchExecutor` may return a sentinel value for the queued operation. Do not write:

```java
if (mapper.updatePrice(id, price) != 1) {
    // Not the right way to check row counts for BATCH.
}
```

A `boolean` return type derived from an immediate row count is likewise unsuitable for proving update success in a batch. Inspect `BatchResult` after flush according to business policy.

Some parameter-binding or Java errors can still occur immediately when adding the command. Errors requiring the database to execute SQL typically surface later when the batch executes.

## 5. Update Model and Chunked Flush Example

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

Direct MyBatis service, keeping one transaction for the whole list while flushing every 500 operations:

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

public final class ProductBatchWriter {
    private final SqlSessionFactory factory;

    public ProductBatchWriter(SqlSessionFactory factory) {
        this.factory = factory;
    }

    public void applyChanges(List<PriceChange> changes) {
        try (SqlSession session = factory.openSession(ExecutorType.BATCH, false)) {
            try {
                ProductBatchMapper mapper =
                        session.getMapper(ProductBatchMapper.class);
                int pending = 0;

                for (PriceChange change : changes) {
                    mapper.updatePrice(change.productId(), change.price());
                    pending++;

                    if (pending == 500) {
                        checkResults(session.flushStatements());
                        pending = 0;
                    }
                }

                if (pending > 0) {
                    checkResults(session.flushStatements());
                }
                session.commit();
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

    private static void checkResults(List<BatchResult> results) {
        for (BatchResult result : results) {
            for (int count : result.getUpdateCounts()) {
                if (count == Statement.EXECUTE_FAILED) {
                    throw new IllegalStateException("A batch command failed");
                }
                if (count == Statement.SUCCESS_NO_INFO) {
                    continue;
                }
                if (count != 1) {
                    throw new IllegalStateException(
                            "Expected one updated row, got " + count);
                }
            }
        }
    }
}
```

This example assumes the mapper is registered, uses an appropriate JDBC transaction, and the tables support transactions. The number 500 is an illustrative size, not an optimal value for every driver and workload.

The `checkResults` policy is: if a specific row count is available, require it to be 1; if the driver reports success without supplying a row count, accept that status. If business rules strictly require proving each command updated exactly one row, `SUCCESS_NO_INFO` is insufficient evidence; you need a driver/configuration that provides counts or a separate verification step per the contract.

A driver may distinguish matched rows from changed rows when reassigning the existing value. Verify that before relying on `count == 1` in your deployment environment.

## 6. Flushing Does Not Split a Transaction into Committed Parts

In the example above:

```text
500 commands -> Flush
500 commands -> Flush
200 commands -> Flush
Commit once
```

With auto-commit false, the three flushes send statements to the database without committing piecemeal. If the final chunk fails and rollback succeeds on a transactional database, changes from earlier chunks in the same transaction are also undone.

Comparison:

| Approach | Atomicity boundary |
| --- | --- |
| Flush per chunk, commit at end | Entire unit of work remains a single transaction |
| Flush and commit per chunk | Previously committed parts can no longer be rolled back with later parts |

Flushing helps release retained statements/objects waiting in the batch, but it does not release all transaction overhead on the database. Locks and transaction resources may still be held until commit/rollback.

If you need to commit per chunk to shorten transaction duration, determine explicitly whether the business allows partial completion. That is a contract change, not just a batch size tweak.

## 7. Reading BatchResult Properly

`session.flushStatements()` returns a list of `BatchResult`, typically corresponding to accumulated statement groups. Each group holds details such as mapped statement, SQL, parameter objects, and update counts after successful execution.

Important JDBC values:

| Value | Meaning |
| --- | --- |
| Non-negative integer | Row count reported by the driver for the command |
| `Statement.SUCCESS_NO_INFO` | Command succeeded, but exact row count is unavailable |
| `Statement.EXECUTE_FAILED` | Failure status in batch information provided by the driver |

Do not blindly sum every element of `getUpdateCounts()` as normal row counts. Negative constants are status codes, not negative row counts.

`BatchResult` does not guarantee that one group always equals the entire loop. Dynamic SQL or different mappers can produce multiple groups. When correlating a result with an input, use the group's metadata and parameters in matching order while accounting for driver reporting limits.

A mapper call queuing successfully and a successful update count after flush still do not prove the transaction has committed.

## 8. Errors Can Be Deferred Until Flush or Commit

Example:

```java
mapper.updatePrice(42L, priceA);
mapper.updatePrice(43L, priceB);
mapper.updatePrice(44L, priceC);

session.flushStatements();
```

A constraint violation on the second command may only appear at `flushStatements()`. Without an explicit flush, the error may surface at `commit()`, because commit must process pending commands before ending the transaction.

Error handling must encompass accumulation, flush, and commit. Do not place a `catch` only around each mapper call and assume everything added to the batch succeeded.

When JDBC reports a batch error, the driver may have already executed some preceding commands. With a non-auto-commit transaction and rollback-capable resources, the application can undo the uncommitted changes together. Do not assume no part of the batch ran just because flush threw an exception.

MyBatis can wrap batch errors with details on groups that ran and the failing group. Inspect the cause chain, JDBC metadata, and relevant update counts; the outermost error message alone is insufficient to determine which commands took effect.

## 9. Interleaved SELECTs Can Trigger Early Flushes

`BatchExecutor` must process pending write commands before a query that actually reaches that executor, so the query does not read a state that ignores accumulated writes from the same unit of work.

```text
Update A -> Add batch
Update B -> Add batch
SELECT executes -> Flushes batch before query
Update C -> Starts new accumulation
```

If a SELECT is interleaved after every update, batch grouping efficiency can drop sharply. If the query is served from another cache layer, the execution path needs separate observation; do not treat an arbitrary SELECT as an API guarantee that all batches were flushed as intended.

When you need to control execution timing and retrieve `BatchResult`, call `flushStatements()` explicitly. Avoid issuing a query just to "push the batch out" while discarding the results you need to inspect.

## 10. Batch Size and Memory

Before flush, the executor retains statements and associated parameter objects. An overly large batch can increase memory usage or hit driver/database limits.

Factors to measure:

- Number of pending commands and SQL groups.
- Size of each parameter object.
- Network cost and driver batch optimization capability.
- Execution duration and transaction hold time.
- Lock contention and rollback cost.

Chunked flushing keeps pending state bounded, but if the caller already holds a million objects in a `List`, that list's memory remains. Design the input data source as well, not just a batch size number.

Do not share the same raw BATCH session across multiple threads to speed things up. Each session has accumulated state, command ordering, and a transaction that require clear single ownership.

## 11. BATCH Differs from Multi-Row SQL and Set-Based Updates

These three approaches are not identical:

| Approach | Shape |
| --- | --- |
| JDBC batch | Multiple bind/add calls on a batched statement |
| Multi-row insert | Single `INSERT` statement with multiple value tuples |
| Set-based update | Single SQL statement affecting many rows by condition or joined data |

If the goal can be expressed accurately as a single set-based update, it can cut mapper calls dramatically. BATCH is useful for sequences of similar commands, not an excuse to skip proper SQL design.

A driver may rewrite certain batches into a more efficient form. That is an implementation-level execution capability and does not merge the Java-layer API contracts into one.

## 12. Usage in MyBatis-Spring

In Spring, you can configure a `SqlSessionTemplate` with `ExecutorType.BATCH` and have the relevant mappers use that template. A transaction boundary must wrap the sequence of mapper calls to be accumulated.

Without an appropriate transaction/session scope, if the session ends after each mapper call, the application may fail to group multiple calls as intended. Do not assume the system runs large batches just by seeing a BATCH configuration.

Do not arbitrarily mix SIMPLE and BATCH templates within the same active transaction if the integration layer forbids switching executors that way. Choose a consistent configuration for the unit of work.

You can declare a mapper method annotated with `@Flush` to retrieve flush results via the mapper:

```java
@org.apache.ibatis.annotations.Flush
java.util.List<org.apache.ibatis.executor.BatchResult> flush();
```

This is a clean option when using managed mappers instead of manually opening a separate raw session just to flush. Flushing still does not replace the service's transaction obligations.

## 13. Testing Batching with Real Data

Cases to include:

| Scenario | What to verify |
| --- | --- |
| Multiple updates with same template | Accumulated and executed at intended flushes |
| Dynamic SQL changing shape | Batch groups and results are still handled properly |
| Command count matches chunk size | No skipped or duplicated executions |
| Remainder at end | Remainder is flushed before commit |
| One command matches wrong row count | Row-count policy is enforced after flush |
| Error after flushing a few chunks | Rollback undoes uncommitted work across the entire transaction |
| Driver returns `SUCCESS_NO_INFO` | Not misinterpreted as an invalid row count |
| Interleaved SELECT | Impact on flush timing is observed |

Compare performance against SIMPLE on a representative workload with the same commit policy. Comparing one large transaction against a per-row commit version conflates two different changes: executor and transaction boundary.

Tests must verify final database state, not merely measure elapsed time or count mapper calls. Mocking a mapper cannot prove the driver batched commands or that the system rolls back properly after a partial batch failure.

## 14. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| Mapper returning means the update ran | The command may only have been added to the batch |
| Immediate `int` return is the row count | BATCH uses a sentinel; inspect results after flush |
| Flush means commit | Flush executes; commit confirms the transaction |
| All SQL on the same table enters one group | Still depends on mapped statement, SQL string, and contiguous order |
| Larger batch size is always faster | Must balance memory, driver, locks, and transaction duration |
| Batch error means no commands ran | The driver may have executed part of the batch |
| BATCH guarantees atomicity on its own | Requires transaction boundaries and transactional resources |

Use BATCH as a controlled accumulation strategy: keep SQL stable enough to group, flush at deliberate points, read results per JDBC batch rules, and commit according to the business unit of work. When those boundaries are clear, execution optimization does not sacrifice data correctness verification.