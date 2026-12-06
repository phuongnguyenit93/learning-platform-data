# Limits on Interpreting Return Values Before a Batch Is Flushed

In `ExecutorType.BATCH`, a call to `insert`, `update`, or `delete` may merely queue the operation. The immediate return value from that call is not the number of rows the database has successfully processed for that operation.

This directly affects checks like `rows == 1`, mappers returning boolean, and reading generated keys right after an INSERT. To draw conclusions about batch execution, wait until the batch executes and read the corresponding results. To conclude that changes are persisted, also distinguish transaction commit separately.

## 1. Three Conclusions with Different Timings

| Conclusion | When it can be evaluated |
| --- | --- |
| Operation accepted by MyBatis for batching | After the mapper call succeeds under the batch mechanism |
| Statement executed with JDBC results | When the corresponding batch is flushed or executed at a related point |
| Changes completed under the transaction | After the appropriate commit boundary, accounting for the active mechanism's error handling |

```mermaid
flowchart LR
    A[Mapper call] --> B[Queued in batch]
    B --> C[Flush or related execution point]
    C --> D[JDBC result]
    D --> E[Contract check]
    E --> F[Commit or rollback]
```

Do not use a value appearing at an early stage to assert status at the final stage.

## 2. Immediate int Return Is Not the Final Update Count

Mapper:

```java
public interface AccountMapper {
    @Insert("INSERT INTO app_account (email) VALUES (#{email})")
    int insert(NewAccount account);
}
```

Under SIMPLE or REUSE, `int` typically represents the affected row count of that DML execution. Under BATCH, MyBatis may return an internal batch executor value when the operation is queued.

```java
int value = mapper.insert(account);
```

Do not infer:

```java
if (value == 1) {
    // The record was definitely inserted successfully.
}
```

and also do not infer:

```java
if (value < 0) {
    // The DB definitely rejected the record.
}
```

An implementation-specific special value is not a business contract for counting successes. Do not write code comparing against a specific sentinel number and use it in place of post-flush update counts.

Even if earlier statements were flushed, a new call now must still be interpreted according to its batch mode. The state of an earlier chunk does not turn the immediate return value of a later chunk into a DB row count.

## 3. Return Types boolean, long, or void Do Not Remove the Limitation

MyBatis can convert the DML result to the method's return type following its conversion rules. When the current result source is an internal batch value, changing the return type does not make the DB execute any sooner.

| Mapper return type | Interpretation to avoid in BATCH |
| --- | --- |
| `int` / `Integer` | Treating as final row count immediately at mapper call |
| `long` / `Long` | Treating as generated ID or DB-confirmed row count |
| `boolean` / `Boolean` | Treating true/false as the final business outcome of the statement |
| `void` | Treating lack of exception at the call as proof the DB accepted the operation |

A boolean can be computed from the immediate returned count per MyBatis rules, rather than from `executeBatch` results that have not happened yet. Hence, `false` does not necessarily mean the DB executed and affected 0 rows.

`void` can be an appropriate signature to avoid encouraging callers to read an unavailable count, yet the application still must inspect errors and results at the required execution boundary.

## 4. Familiar Checks Can Become Wrong

| Check immediately after mapper call | Why it cannot conclude batch success |
| --- | --- |
| `rows == 1` | Final update count is not available yet |
| `rows > 0` | Interpreting internal value as row count |
| `rows != 0` | Non-zero value still does not prove the statement ran |
| `rows < 0` | Not every negative value at this point is a JDBC failure |
| `insertedId = mapper.insert(...)` | DML returns a count per contract, not automatically an ID |
| No exception | Constraint errors may remain undetected until flush |

These checks may be completely valid with an immediate-execution executor under the right contract. The mistake is switching to BATCH while keeping the old interpretation timing.

## 5. Impact on Conditional Business UPDATEs

Suppose a stock-reservation statement:

```sql
UPDATE inventory
SET available_quantity = available_quantity - #{quantity}
WHERE product_id = #{productId}
  AND available_quantity >= #{quantity}
```

The application needs to know whether exactly one row was decremented before announcing a successful stock reservation.

With BATCH, the following logic cannot keep its original assumption:

```java
int rows = mapper.reserveStock(productId, quantity);
if (rows != 1) {
    throw new IllegalStateException("Stock was not reserved");
}
```

An unexecuted operation cannot report whether "sufficient stock remains" that way. Conversely, treating `rows != 0` as success can let code proceed before knowing whether the DB will update any row at all.

Valid approaches to consider:

- Use SIMPLE or REUSE when immediate results are needed for branching.
- Design a flush boundary and inspect results before the next step.
- Redesign business handling so per-row immediate counts are not needed for decisions, if the contract allows.

Do not choose the third option merely to preserve speed at the expense of invariants. A fast batch that reports wrong outcomes does not satisfy data access requirements.

## 6. Reading BatchResult After Execution

Explicit API:

```java
List<BatchResult> results = session.flushStatements();
```

Each `BatchResult` provides information on a processed statement group, including:

```java
result.getMappedStatement();
result.getSql();
result.getParameterObjects();
result.getUpdateCounts();
```

`BatchResult` belongs to `org.apache.ibatis.executor`; `List` belongs to `java.util`.

One group can hold many parameter objects. Do not assume one `BatchResult` equals one mapper call or one row. Dynamic SQL and statement ordering can produce multiple groups in a single flush.

When reporting outcomes per input row, maintain the link among parameter objects, execution groups, and update counts. If the mapper uses multiple `@Param` annotations, the parameter object retained by MyBatis may be a map wrapper rather than the DTO directly.

## 7. Update Counts Need an Explicit Handling Policy

JDBC defines these outcomes:

| Value | How to interpret |
| --- | --- |
| Non-negative number | Row count reported by the driver for that operation |
| `Statement.SUCCESS_NO_INFO` | Executed successfully without an exact row count |
| `Statement.EXECUTE_FAILED` | Failure code in that batch context |

`Statement` belongs to `java.sql`. Do not sum all elements like ordinary row counts, since negative codes represent statuses rather than negative quantities.

### Two Different Contracts

If business rules only require that INSERT commands executed successfully and tolerate unspecified counts, a policy accepting `SUCCESS_NO_INFO` can be used.

If business rules strictly require confirming exactly one row per operation, `SUCCESS_NO_INFO` does not prove that. You may need a driver/configuration providing exact counts, a reliable verification step, or an immediate-execution executor matching the required contract.

Example of an intentionally strict helper:

```java
private static void requireExactSingleRowCounts(List<BatchResult> results) {
    for (BatchResult result : results) {
        for (int count : result.getUpdateCounts()) {
            if (count != 1) {
                throw new IllegalStateException(
                        "Expected an exact update count of one, got " + count);
            }
        }
    }
}
```

This helper rejects `SUCCESS_NO_INFO` as well. It represents a contract choice, not a universal validator to apply blindly to every batch or driver.

## 8. Example Placing Verification at the Flush Boundary

A command can hold a DB-received ID and input data:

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

Mapper using `void` so callers do not read an immediate count:

```java
public interface AccountBatchMapper {
    @Insert("INSERT INTO app_account (email) VALUES (#{email})")
    @Options(useGeneratedKeys = true, keyProperty = "id", keyColumn = "id")
    void insert(NewAccount account);
}
```

Annotations belong to `org.apache.ibatis.annotations`. The table is configured for key generation and `email` has appropriate constraints.

Plain MyBatis flow with a non-auto-commit JDBC transaction:

```java
try (SqlSession session = sqlSessionFactory.openSession(
        ExecutorType.BATCH, false)) {
    try {
        AccountBatchMapper mapper = session.getMapper(AccountBatchMapper.class);
        for (NewAccount account : accounts) {
            mapper.insert(account);
        }

        List<BatchResult> results = session.flushStatements();
        requireExactSingleRowCounts(results);

        session.commit();
    } catch (RuntimeException failure) {
        session.rollback();
        throw failure;
    }
}
```

This example only uses the strict helper when the driver and application contract actually support that count requirement. For large datasets, add intermediate flush boundaries to bound the queue; doing so does not require committing per chunk.

After flush, results only reflect JDBC execution. Before commit, they are still not proof that changes are saved in a completed transaction.

## 9. A Generated Key Is Not a Universal Success Signal

With JDBC generated keys, the ID may not be populated on the object until the batch executes. Avoid:

```java
mapper.insert(account);
Long id = account.getId();
// Do not assume id is ready or the record is durably persisted.
```

Yet the converse must also be understood: having an ID does not always prove the INSERT ran. The application might pre-assign IDs, or a strategy fetching a key before INSERT may have determined the ID before batch DML runs.

Even an ID received after flush can belong to a transaction that later rolls back. Java objects typically retain that ID after rollback.

Hence, separate three questions:

1. Has the identifier value been assigned?
2. Has the record-creating statement executed?
3. Has the transaction containing the statement committed?

Do not use a single ID field to answer all three.

## 10. Flushes Can Occur Outside an Explicit Flush Call

Commit can execute remaining pending batches before completing the transaction. A query sent to JDBC by the batch executor can also trigger a flush before reading per its execution rules.

Therefore, errors can surface at:

- `session.flushStatements()`.
- A related SELECT that actually goes through the DB execution path.
- `session.commit()`.
- The framework's transaction boundary when completing work.

Do not assume every SELECT is a reliable flush point, because caches or other paths can determine whether it executes JDBC. Use the explicit flush API when you need to inspect `BatchResult`.

If you let commit flush automatically, `commit()` returns no update counts list. Calling `flushStatements()` after commit and getting an empty list will not recover prior processed results. To inspect results, place the flush point before completing the transaction.

## 11. When a Batch Fails, Results Can Be Partial

The driver may stop at the failing operation or follow rules to continue executing other items depending on its capabilities and settings. The batch exception may carry update counts for already-processed items.

MyBatis can also report groups that executed before the failing group. Those groups are "executed", not "committed".

Do not deduce:

```text
first group has successful update counts
=> first group is saved and cannot roll back
```

In a valid non-auto-commit transaction, previously flushed changes remain eligible for rollback until commit.

Also do not retry only the rows the caller guesses failed based on an incomplete result array. First determine transaction state, roll back the entire unit of work if that is the contract, and then apply appropriate retry and idempotency policies.

If commit has an indeterminate outcome due to a connection failure, reconcile data or request keys rather than treating earlier update counts as final proof.

## 12. Correlating Results with Input Rows

For imports requiring per-row error reporting, keep a source identifier on the command—such as `sourceRowNumber`—even if that field is not inserted into the DB.

When reading `BatchResult`:

- Identify the mapped statement or operation group being inspected.
- Align parameter objects with update counts per the received JDBC contract.
- Do not assume all objects share the same type if a flush spans multiple mapper methods.
- Do not assign missing results to remaining inputs as if they succeeded.
- Record clearly whether a result reflects execution only or confirmed commit.

Keeping input position is more reliable than logging only an index within a batch group, because reordering to improve statement grouping can make that index differ from the original input row.

Do not report "all rows succeeded" externally before the transaction boundary if a subsequent error could still roll back the entire batch.

## 13. The MyBatis-Spring Path Shares the Same Timing Constraints

With a BATCH-configured template or mapper, `@Transactional` does not turn immediate return values into real update counts. It coordinates the transaction; it does not change whether statements wait in a batch.

You can use a supported flush point, such as a mapper method:

```java
@Flush
List<BatchResult> flush();
```

`@Flush` belongs to `org.apache.ibatis.annotations`. Callers must still interpret `BatchResult` and let the transaction manager complete commit/rollback; do not call commit manually on `SqlSessionTemplate`.

A service method can finish its entire loop without hitting a DB error, only for the error to surface when the transaction ends through Spring infrastructure. Result reporting and exception handling must account for that timing.

If a step needs immediate row counts for business decisions, consider another executor or an explicit execution boundary rather than expecting Spring to erase this timing difference.

## 14. Testing Without Accidentally Shifting Flush Timing

A common testing mistake is queuing INSERTs and then calling SELECT to "check if the DB received them yet". That SELECT itself can trigger the batch flush, causing the measurement to alter the state under observation.

To inspect pending queues, use JDBC-layer instrumentation to observe batch execution calls. To inspect data after flush or commit, use appropriate query scopes and isolation while noting when execution actually occurred.

| Test case | What to verify |
| --- | --- |
| Mapper call before flush | Do not treat immediate return as final row count |
| Mapper returning boolean | Do not treat boolean as final DB result in batch |
| Unique constraint error | May not surface at mapper call, but is handled at execution point |
| Successful flush then rollback | Rows are not retained after transaction per contract |
| Generated key | Assignment timing and object state after rollback are understood properly |
| `SUCCESS_NO_INFO` | Acceptance or rejection policy is tested explicitly |
| Multiple `BatchResult` groups | Input correlation does not mix across groups |
| Commit triggering flush | Error path at commit is not missed |

Another connection not seeing uncommitted data does not prove statements have not executed yet: they may have flushed while isolation hides them externally. Distinguish observing JDBC execution from observing committed data.

## 15. Rules for Choosing Method Contracts

| Caller need | Organization to consider |
| --- | --- |
| Branching on immediate row counts | SIMPLE/REUSE with an appropriate DML contract |
| Writing many rows without per-call results | Mapper signature that avoids misleading counts; inspect at flush |
| Requiring exact per-row counts | Verify driver and count policy; never turn `SUCCESS_NO_INFO` into 1 |
| Needing generated keys before next step | Design execution phases or choose an executor with suitable timing |
| Reporting final import status | Publish only according to the designed commit boundary |

## 16. Key Takeaways

In BATCH, immediate mapper return values reflect the implementation's queuing step, not final DB outcomes. Switching to boolean, long, or void does not change execution timing.

Inspect `BatchResult` after execution, interpret JDBC codes accurately, and separate statement success from commit success. When business logic needs immediate row counts, pick an appropriate executor or flush boundary rather than keeping SIMPLE-style checks on an unexecuted batch.