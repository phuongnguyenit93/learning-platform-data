# Reading Update Counts and Special Status Values

> **Chapter:** Batch Processing  
> **Context:** A Java application using **JDBC** via `DataSource`, `PreparedStatement`, and `Connection` to send multiple SQL commands using `addBatch()`/`executeBatch()`, manage transactions, and handle errors.

An application updates prices for 500 products using `PreparedStatement.executeBatch()`. The driver returns `[1, 1, 0, -2, ...]`. Does that mean all 500 statements ran successfully? Is `0` an error? Does `-2` mean minus two rows were updated? If the 200th statement fails and `executeBatch()` throws `BatchUpdateException`, have the preceding statements been committed or not?

JDBC uses **update counts** to report the number of affected rows *when the driver can determine it*, and **special status codes** when a specific row count cannot be reported or a statement fails. Reading these values accurately enables the application to interpret SQL outcomes, make business decisions, detect batch failures, and roll back transactions within the proper scope.

In this lesson, you will:

- Read the order of `int[]` returned by `executeBatch()` correctly and map each element back to its added command.
- Distinguish a `0` row count, `Statement.SUCCESS_NO_INFO`, and `Statement.EXECUTE_FAILED`.
- Handle both cases where the driver **stops** or **continues** after a failing statement via `BatchUpdateException.getUpdateCounts()`.
- Distinguish **executed commands**, **commands reported as successful**, and **committed transactions**.
- Know when to use `executeLargeBatch()`/`getLargeUpdateCounts()`, test drivers, and design safe rollback/retry strategies.

The SQL examples use PostgreSQL for illustration, while the APIs and constants discussed belong to JDBC. Actual behavior on batch failure, row counting, and API support must be verified against your exact driver, DBMS, and version in deployment.

## 1. What Does `executeBatch()` Return?

With `PreparedStatement`, the application binds a parameter set, calls `addBatch()` to queue the command, repeats as needed, and calls `executeBatch()`:

```java
String sql = "UPDATE product_prices SET price = ? WHERE product_id = ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(sql)) {

    ps.setBigDecimal(1, new BigDecimal("15.00"));
    ps.setLong(2, 101L);
    ps.addBatch(); // Command at index 0.

    ps.setBigDecimal(1, new BigDecimal("20.00"));
    ps.setLong(2, 102L);
    ps.addBatch(); // Command at index 1.

    ps.setBigDecimal(1, new BigDecimal("35.00"));
    ps.setLong(2, 103L);
    ps.addBatch(); // Command at index 2.

    int[] counts = ps.executeBatch();
    System.out.println(Arrays.toString(counts));
}
```

Required imports for this example are `java.sql.Connection`, `java.sql.PreparedStatement`, `java.math.BigDecimal`, and `java.util.Arrays`; `dataSource` is assumed to be configured.

If all three commands execute successfully and the driver can report row counts per command, `counts.length == 3`. **`counts[i]` corresponds to the command at index `i` in `addBatch()` order.** Do not reorder the input list after building the batch, as doing so breaks the mapping from results back to records.

Each element represents the number of rows **the database/driver reports as affected by that command**, not:

- The number of rows validated in Java before submission.
- The number of commands committed on the database.
- The number of records successfully inserted across the entire batch.
- The number of rows expected by a user's business rule.

### `Statement` and `PreparedStatement`

Both support batching:

```java
// PreparedStatement: one SQL template, many parameter value sets.
ps.setLong(1, 101L);
ps.addBatch();
ps.setLong(1, 102L);
ps.addBatch();
int[] counts = ps.executeBatch();
```

```java
// Statement: multiple complete SQL strings (for trusted SQL).
try (Statement statement = connection.createStatement()) {
    statement.addBatch(
        "UPDATE product_prices SET price = 15.00 WHERE product_id = 101"
    );
    statement.addBatch(
        "UPDATE product_prices SET price = 20.00 WHERE product_id = 102"
    );
    int[] counts = statement.executeBatch();
}
```

In applications receiving client data, prefer **`PreparedStatement` and parameter binding** to avoid concatenating untrusted values into SQL. Regardless of statement type, the result array must be interpreted using the same standard status values.

## 2. Three Valid Value Categories to Distinguish

JDBC defines two constants on `java.sql.Statement`:

```java
Statement.SUCCESS_NO_INFO   // -2
Statement.EXECUTE_FAILED    // -3
```

Interpretation table:

| `counts[i]` | Meaning at the JDBC level | What can be inferred? |
|---|---|---|
| `0` | Command executed, and the affected row count is reported as **0** | Do not automatically treat as an SQL error; the `WHERE` clause may have matched nothing |
| Positive number, e.g., `1`, `3` | Driver reports **affected row count** | Concrete count available for the corresponding command |
| `Statement.SUCCESS_NO_INFO` (`-2`) | Driver reports command **succeeded**, but **did not provide affected row count** | Unknown whether 0, 1, or more rows; do not add `-2` to totals |
| `Statement.EXECUTE_FAILED` (`-3`) | Driver reports command **failed**, when continuing batch processing after an error | Used to index the failed command in batch info |
| Other negative value | Not among the standard batch result values in this table | Investigate driver/API; do not arbitrarily classify as success or failure |

**`Statement.SUCCESS_NO_INFO` indicates success, not an error.** If an application naively treats any negative value as a failure, it will misclassify commands that JDBC reported as successful without row counts.

**`Statement.EXECUTE_FAILED` does not mean "minus three rows."** It is a batch status code. It is commonly seen in `BatchUpdateException.getUpdateCounts()` when the driver continues executing remaining commands after an error.

In particular, **`Statement.getUpdateCount() == -1` belongs to a different context**: that API is used after single executions or when iterating multiple results, where `-1` indicates there is no current update count or no more corresponding results. Do not apply `getUpdateCount()` semantics to elements of the `executeBatch()` array.

### Why Is `0` Different From `EXECUTE_FAILED`?

Consider this SQL:

```sql
UPDATE product_prices
SET price = ?
WHERE product_id = ?;
```

If `product_id` does not exist, the SQL can execute validly and report `0` affected rows. This is usually a **business condition** (missing record, wrong update ID, or stale data); it does not necessarily cause JDBC to throw an exception.

Additionally, some DBMSs/drivers differ in whether they report **matched** rows versus **actually modified** rows, especially for an `UPDATE` setting the same value or under specific driver settings. Deciding whether `0` maps to `404 Not Found` or `409 Conflict` must be grounded in the SQL, DBMS, and business contract—not the count alone.

## 3. Reading Batch Results on Test Data

Create the PostgreSQL table:

```sql
CREATE TABLE product_prices (
    product_id BIGINT PRIMARY KEY,
    price NUMERIC(12, 2) NOT NULL CHECK (price >= 0)
);

INSERT INTO product_prices (product_id, price) VALUES
    (101, 10.00),
    (103, 30.00);
```

Submit three update commands, where `product_id = 102` is **absent** from the table:

```java
record PriceChange(long productId, BigDecimal newPrice) {}

List<PriceChange> changes = List.of(
    new PriceChange(101L, new BigDecimal("15.00")),
    new PriceChange(102L, new BigDecimal("20.00")),
    new PriceChange(103L, new BigDecimal("35.00"))
);

String sql = "UPDATE product_prices SET price = ? WHERE product_id = ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(sql)) {

    for (PriceChange change : changes) {
        ps.setBigDecimal(1, change.newPrice());
        ps.setLong(2, change.productId());
        ps.addBatch();
    }

    int[] counts = ps.executeBatch();
    for (int i = 0; i < counts.length; i++) {
        System.out.printf(
            "input[%d]: productId=%d, updateCount=%d%n",
            i, changes.get(i).productId(), counts[i]
        );
    }
}
```

Assuming the PostgreSQL driver reports concrete row counts per command in this test, an **illustrative** output is:

```text
input[0]: productId=101, updateCount=1
input[1]: productId=102, updateCount=0
input[2]: productId=103, updateCount=1
```

Read it as follows:

- `input[0]`: the update for `101` affected one row.
- `input[1]`: the SQL for `102` executed, matching no rows.
- `input[2]`: the update for `103` affected one row.

Do not conclude that two statements "succeeded" and one "had a JDBC error" merely because one element is `0`. If business logic requires **every product to exist and exactly one row to be updated**, the service itself must treat `0` as a business violation and **roll back the entire transaction**. If business rules allow "skipping non-existent products," a `0` result may be acceptable.

**Note:** the Java snippet in this section does not yet open a manual transaction. Under `autoCommit=true`, you must never use the update counts array to infer that the whole batch acted as an atomic unit. Section 6 builds the proper transaction structure.

## 4. Handling `SUCCESS_NO_INFO` and Affected Row Totals

Suppose a driver returns:

```text
counts = [1, -2, 0, 3]
```

Interpretation: the first command reported one row; the second **succeeded with unknown row count**; the third reported zero affected rows; the fourth reported three rows. We only know **4 explicitly reported rows** from the three positions with known counts (`1 + 0 + 3`). **The exact total affected rows for the whole batch cannot be computed** from this array.

Do not write:

```java
// WRONG: SUCCESS_NO_INFO = -2 is not a negative row count.
long total = Arrays.stream(counts).sum();
```

Instead, produce a summary that tracks known rows separately from commands with unknown counts:

```java
import java.sql.SQLException;
import java.sql.Statement;

record BatchCountSummary(
    int submitted,
    long knownAffectedRows,
    int succeededWithoutCount
) {}

static BatchCountSummary summarizeSuccessfulBatch(
        int[] counts,
        int submitted
) throws SQLException {
    if (counts.length != submitted) {
        throw new SQLException(
            "Successful batch returned " + counts.length
            + " counts for " + submitted + " commands"
        );
    }

    long knownAffected = 0;
    int succeededWithoutCount = 0;

    for (int i = 0; i < counts.length; i++) {
        int value = counts[i];

        if (value == Statement.SUCCESS_NO_INFO) {
            succeededWithoutCount++;
        } else if (value == Statement.EXECUTE_FAILED) {
            throw new SQLException(
                "Batch reported failed command at index " + i
            );
        } else if (value >= 0) {
            knownAffected += value;
        } else {
            throw new SQLException(
                "Unexpected batch update count " + value
                + " at index " + i
            );
        }
    }

    return new BatchCountSummary(
        submitted, knownAffected, succeededWithoutCount
    );
}
```

For `[1, -2, 0, 3]`, the result is:

```text
submitted = 4
knownAffectedRows = 4
succeededWithoutCount = 1
```

The name `knownAffectedRows` is intentional: **it is only the sum of known counts**, and does not automatically become the "total updated rows." In operational reporting, include `succeededWithoutCount` or an `exactTotalKnown=false` flag; otherwise readers will mistake `4` for the exact total.

### When Business Logic Demands Exactly One Row per Command

Suppose an API receives 50 updates by ID, and **every ID must exist**. For `counts[i] == 1`, the condition is directly confirmed; for `counts[i] == 0`, it fails. For `SUCCESS_NO_INFO`, JDBC only confirms command success and **does not prove exactly one row matched**.

The application can adopt one of two clearly defined policies:

1. **Strict:** do not commit unless every command can be verified to have affected exactly one row; roll back and report insufficient verification info. Under this policy, `SUCCESS_NO_INFO` is *not a JDBC error*, yet it fails the business verification requirement.
2. **Additional verification:** query by the IDs and expected versions/values **within the same transaction**, or design SQL returning appropriate DBMS info. Consider concurrency, locking, and measurement overhead.

Never replace `SUCCESS_NO_INFO` with `1` just to make a report look clean. A single statement can affect multiple rows; status `-2` carries no quantity information.

## 5. When `executeBatch()` Throws `BatchUpdateException`

An SQL statement in a batch can fail due to `UNIQUE`/`FOREIGN KEY` violations, invalid data, deadlocks, timeouts, or dropped connections. When batch execution fails, the API can throw **`java.sql.BatchUpdateException`**, a subclass of `SQLException`.

`BatchUpdateException` provides `getUpdateCounts()` to inspect what **was reported by the driver** before/at the point of failure. Crucially, JDBC permits drivers either to stop immediately at the error or continue with remaining commands; you must interpret the array according to the actual behavior.

### 5.1. When the Driver Stops at the First Error

Suppose five `addBatch()` commands are submitted. The driver executes commands 0 and 1 successfully, then command 2 triggers a constraint violation and the driver stops. The array from `failure.getUpdateCounts()` might look like:

```text
submitted input indexes:   0   1   2   3   4
getUpdateCounts():        [1,  1]
                           └──┘
                           commands before the first error
```

When a driver follows **stop-at-first-error** behavior, the array length reflects commands that completed before the error; the command at `index = counts.length` is the first failing position. Subsequent commands were typically **not executed** in this batch.

Be careful: during connection errors or specialized batch rewriting, do not treat the returned array as sufficient proof of server-side state or commit status. Missing elements **do not guarantee those operations were rolled back**.

### 5.2. When the Driver Continues After an Error

Another driver may attempt to run the remaining commands and return an array equal in length to all submitted commands, marking failing entries with `Statement.EXECUTE_FAILED`:

```text
submitted input indexes:    0    1    2    3
getUpdateCounts():         [1,  -3,   0,   1]
                                 │
                                 └── Statement.EXECUTE_FAILED
```

In this illustration:

- `0`: one row reported affected.
- `1`: command reported failed.
- `2`: command executed with 0 affected rows.
- `3`: one row reported affected.

This array is a **structural example**, not a claim that PostgreSQL or any specific driver continues executing after every kind of error. PostgreSQL can place a transaction into an error/aborted state after a failed SQL statement; the outcome of subsequent commands depends on how the driver and transaction are handled. **Test on your exact DBMS/driver** before relying on continue-on-error behavior.

### 5.3. Reading Errors and Mapping Back to Original Input

The following helper can be used to generate a diagnostic report from `BatchUpdateException`:

```java
import java.sql.BatchUpdateException;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.List;

static void inspectBatchFailure(
        BatchUpdateException failure,
        List<Long> submittedIds
) {
    int[] counts = failure.getUpdateCounts();

    System.err.printf(
        "Batch failed: submitted=%d, reported=%d, SQLState=%s%n",
        submittedIds.size(),
        counts.length,
        failure.getSQLState()
    );

    for (int i = 0; i < counts.length && i < submittedIds.size(); i++) {
        int count = counts[i];
        String status;

        if (count == Statement.SUCCESS_NO_INFO) {
            status = "SUCCESS_NO_INFO";
        } else if (count == Statement.EXECUTE_FAILED) {
            status = "EXECUTE_FAILED";
        } else if (count >= 0) {
            status = "affected=" + count;
        } else {
            status = "UNKNOWN_CODE=" + count;
        }

        System.err.printf(
            "batch[%d] id=%d: %s%n", i, submittedIds.get(i), status
        );
    }

    if (counts.length < submittedIds.size()) {
        System.err.println(
            "Driver reported a partial prefix; check failing command "
            + "and commands without reported results"
        );
    }

    for (SQLException next = failure.getNextException();
         next != null;
         next = next.getNextException()) {

        System.err.printf(
            "next SQL error: state=%s, code=%d, message=%s%n",
            next.getSQLState(),
            next.getErrorCode(),
            next.getMessage()
        );
    }
}
```

For accurate mapping, `submittedIds` must be built in **exact `addBatch()` order**. If the application writes batches in multiple chunks, store both **chunk index and global index**, e.g., `globalIndex = chunkStart + localIndex`, to avoid mistaking an error in the third chunk for the first record of the overall job.

In production, logs must be size-bounded and avoid writing sensitive SQL parameter values. `getNextException()` can carry more specific details than the top-level SQL error; also preserve `getCause()` and `getSuppressed()` as errors propagate across layers. If writing a custom logger that traverses the exception chain, bound the iteration count to prevent infinite loops from buggy drivers.

**Key takeaway:** `getUpdateCounts()` helps isolate which statements the driver reported status for. It **does not prove** those changes committed, nor is it a whitelist of records safe to retry individually.

## 6. Coordinating Update Counts With JDBC Transactions

A batch does not automatically become an atomic business transaction. When the application requires "all updates succeed or none are saved," use **one `Connection`, `setAutoCommit(false)`, check all results, and only then `commit()`**.

Avoid doing this:

```java
// Risk: the batch is not wrapped in an application-managed transaction.
try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(updateSql)) {
    // addBatch() for changes...
    int[] counts = ps.executeBatch();
    // Immediately returns success without checking business rules or commit state.
}
```

With `autoCommit=true`, the driver/database may already have confirmed several statements before the batch fails; there is no general **all-or-nothing** guarantee across the batch as a use case. Even when `executeBatch()` returns a full array, that does not replace checking business invariants.

### 6.1. Complete Example: Batch Price Update Requiring Every ID to Match Exactly One Row

Suppose the business requirement is: **all products already exist**, every input element updates **one** row, and all changes commit together. The `product_prices` table was created in Section 3.

Note: the code below intentionally **rejects `SUCCESS_NO_INFO`** because the "exactly one row" requirement cannot be verified from the update count alone. That is a policy of this example, not treating `-2` as a JDBC failure.

```java
import java.math.BigDecimal;
import java.sql.BatchUpdateException;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.List;
import java.util.Objects;
import javax.sql.DataSource;

record PriceChange(long productId, BigDecimal newPrice) {}

public final class PriceBatchService {
    private final DataSource dataSource;

    public PriceBatchService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void updateAll(List<PriceChange> changes) throws SQLException {
        Objects.requireNonNull(changes, "changes");

        for (PriceChange change : changes) {
            Objects.requireNonNull(change, "change");
            BigDecimal price = Objects.requireNonNull(
                change.newPrice(), "newPrice"
            );
            if (price.signum() < 0 || price.scale() > 2) {
                throw new IllegalArgumentException(
                    "Price must be nonnegative with at most 2 decimals"
                );
            }
        }

        String sql = """
            UPDATE product_prices
            SET price = ?
            WHERE product_id = ?
            """;

        try (Connection connection = dataSource.getConnection()) {
            if (!connection.getAutoCommit()) {
                throw new SQLException(
                    "Expected a fresh auto-commit connection"
                );
            }

            connection.setAutoCommit(false);
            boolean transactionEnded = false;
            Throwable failure = null;

            try {
                int[] counts;

                try (PreparedStatement ps =
                         connection.prepareStatement(sql)) {

                    for (PriceChange change : changes) {
                        ps.setBigDecimal(1, change.newPrice());
                        ps.setLong(2, change.productId());
                        ps.addBatch();
                    }

                    try {
                        counts = ps.executeBatch();
                    } catch (BatchUpdateException batchFailure) {
                        System.err.printf(
                            "Batch SQL failure: SQLState=%s, "
                            + "reportedCounts=%d%n",
                            batchFailure.getSQLState(),
                            batchFailure.getUpdateCounts().length
                        );
                        throw batchFailure;
                    }
                }

                // Inspect counts only after closing the statement.
                if (counts.length != changes.size()) {
                    throw new SQLException(
                        "Unexpected batch count length: " + counts.length
                    );
                }

                for (int i = 0; i < counts.length; i++) {
                    int count = counts[i];

                    if (count == Statement.SUCCESS_NO_INFO) {
                        throw new SQLException(
                            "Could not verify exactly one row for product "
                            + changes.get(i).productId()
                        );
                    }
                    if (count == Statement.EXECUTE_FAILED) {
                        throw new SQLException(
                            "Batch failed at index " + i
                        );
                    }
                    if (count != 1) {
                        throw new SQLException(
                            "Expected one row for product "
                            + changes.get(i).productId()
                            + ", actual count=" + count
                        );
                    }
                }

                connection.commit();
                transactionEnded = true;

            } catch (SQLException | RuntimeException ex) {
                failure = ex;

                try {
                    connection.rollback();
                    transactionEnded = true;
                } catch (SQLException rollbackFailure) {
                    ex.addSuppressed(rollbackFailure);
                }

                throw ex;

            } finally {
                // Only reset state if the transaction is known to have ended.
                if (transactionEnded) {
                    try {
                        connection.setAutoCommit(true);
                    } catch (SQLException resetFailure) {
                        if (failure != null) {
                            failure.addSuppressed(resetFailure);
                        } else {
                            throw resetFailure;
                        }
                    }
                }
            }
            // try-with-resources closes/returns the connection to the pool.
        }
    }
}
```

Using the service above:

```java
PriceBatchService service = new PriceBatchService(dataSource);

List<PriceChange> changes = List.of(
    new PriceChange(101L, new BigDecimal("15.00")),
    new PriceChange(103L, new BigDecimal("35.00"))
);

service.updateAll(changes); // Returns only after commit completes.
```

The expected result on the sample data is that prices for products `101` and `103` are updated together. If an element with `productId = 102` is inserted in between, the `UPDATE` for `102` may return `0`; the service throws an exception and rolls back the updates already executed in the same transaction.

**Note on cleanup policy:** this example assumes connections handed out by `DataSource` start with `autoCommit=true` and the service owns the transaction. If `rollback()` fails, the service avoids calling `setAutoCommit(true)` while the transaction state is unknown; the pool proxy's `close()` must be verified in your implementation to evict or reset broken connections. If `commit()` hits a network error, commit state may be unknown from the client side, so retries require idempotency and reconciliation.

### 6.2. Successful `executeBatch()` Is Not `commit()`

Distinguish three states:

| What is known | What can be concluded | What cannot yet be concluded |
|---|---|---|
| `executeBatch()` returns a valid array | Driver reported completing batch execution | Transaction committed, business invariants satisfied |
| Every count `== 1` per example policy | Driver reported exactly one affected row per command | Those changes are committed if `commit()` has not been called |
| `connection.commit()` returns normally | Transaction was confirmed per JDBC response | External side effects (email, HTTP) completed |

Even when all SQL commands have run, a failure on a post-batch verification query can still cause the transaction owner to roll back. Conversely, an error during `Connection.close()` after `commit()` succeeded does not mean the batch failed to commit.

## 7. `executeLargeBatch()` and `long[]` Counts

Because `executeBatch()` returns `int[]`, very large update counts risk overflowing `int`. JDBC 4.2 adds APIs targeting large counts:

```java
// JDBC 4.2+, subject to driver support.
long[] counts = preparedStatement.executeLargeBatch();
```

On batch failure, read as `long[]`:

```java
try {
    long[] counts = preparedStatement.executeLargeBatch();

    for (long value : counts) {
        if (value == Statement.SUCCESS_NO_INFO) {
            // Succeeded, row count unknown.
        } else if (value == Statement.EXECUTE_FAILED) {
            // Failure code for a command.
        } else if (value >= 0) {
            // Affected row count may exceed Integer.MAX_VALUE.
        } else {
            throw new SQLException("Unexpected count: " + value);
        }
    }
} catch (BatchUpdateException failure) {
    long[] partial = failure.getLargeUpdateCounts();
    System.err.println("Reported large counts: " + partial.length);
    throw failure;
}
```

The meanings of `SUCCESS_NO_INFO` and `EXECUTE_FAILED` **do not change** when switching to `long[]`. Using `long[]` addresses **count range limits**; it does not magically enable a driver to know row counts it previously could not report.

`BatchUpdateException.getUpdateCounts()` remains usable for legacy code, but when an application chooses `executeLargeBatch()`, it should consistently use `getLargeUpdateCounts()`. Verify actual driver support for the newer methods, as some older drivers may not fully implement them.

## 8. Do Not Confuse Update Counts With Generated Keys

The two results answer two different questions:

- **Update count:** How many rows did the statement affect, or was the driver unable to report a count?
- **Generated key:** Which primary/generated key value did the database produce for the newly inserted row?

Example:

```java
PreparedStatement ps = connection.prepareStatement(
    "INSERT INTO customers (name) VALUES (?)",
    Statement.RETURN_GENERATED_KEYS
);
```

For single-row `INSERT`s, you can read `ps.getGeneratedKeys()` after execution when supported by the DBMS/driver. **Never infer an ID from an update count**: `counts[i] == 1` describes the affected row count, not the generated key value.

When batching multiple `INSERT` statements and needing generated keys, support, key ordering, and correspondence between keys and inputs **depend on the driver/DBMS and how the batch executes**. Do not assume `getGeneratedKeys()` returns one row per `addBatch()` in exact order without verifying. If exact key mapping is required, test against the target driver or use `RETURNING`/SQL dialect features and application-generated keys appropriately.

## 9. Splitting Batches Into Chunks: Accurate Counting, Rollback, and Retries

A job of 100,000 changes does not have to be sent via **one** `executeBatch()`. Applications typically divide work into chunks bounded by a size suited to the driver, statement size, memory capacity, transaction timeout, and database load.

Example:

```text
Full input:            0 ... 999
Chunk 0:               0 ... 199
Chunk 1:             200 ... 399
Chunk 2:             400 ... 599
...
Chunk 2 local index 7 -> global index 407
```

For each chunk, maintain the list of parameters/IDs in exact `addBatch()` order; call `executeBatch()`, inspect results, and then prepare the next chunk. Distinguish **two transaction policies**:

1. **One transaction spanning multiple chunks:** call `commit()` only after all chunks finish and satisfy business rules. An error in the final chunk can roll back all prior changes, though a long-running transaction can hold locks and resources longer.
2. **One transaction per chunk:** commit each chunk individually; an error in a later chunk does not roll back earlier chunks. This is **intentional partial success**, requiring checkpoints, idempotency, a resume plan, and reconciliation capability.

There is no universal optimal chunk size for all workloads; measure throughput, latency, memory, lock duration, and error rates in a representative environment. **`clearBatch()`** can clear pending commands on a statement, but **does not roll back** already executed SQL changes. After `BatchUpdateException`, the safe choice is usually to roll back the transaction per the business contract and then build a new batch/statement if retrying—never assume the old batch remains intact for rerun.

### Retrying After `BatchUpdateException`

Before retrying, ask:

- Has the transaction containing the failed batch rolled back successfully?
- Did the driver stop or continue after the error? Could any statements have been processed by the database before a connection loss?
- Is the error transient (deadlock, serialization failure) or invalid data (duplicate key, `CHECK` violation)?
- Does the job have a stable idempotency key, unique key, or checkpoint?
- If commit failed with an unknown outcome, can you run a reconciliation query to avoid double processing?

**Do not retry individual rows whose count differs from `1`** without understanding the transaction contract. After a clean rollback of an atomic transaction, **the entire transaction** should be considered for retry using a stable request identifier. If chunks committed separately, retry from checkpoints while preventing duplicate inserts or updates.

## 10. Common Interpretation Mistakes

| Mistake | Why is it wrong? | Fix |
|---|---|---|
| `if (count < 0) throw ...` | `SUCCESS_NO_INFO = -2` represents success | Compare against `Statement.SUCCESS_NO_INFO` and `EXECUTE_FAILED` constants first |
| `Arrays.stream(counts).sum()` equals total rows | `-2`/`-3` are status codes, not row counts | Sum only non-negative counts; report the total as incomplete if `-2` appears |
| `count == 0` means SQL failed | An `UPDATE` can succeed while matching zero rows | Handle according to each command's business rules |
| `executeBatch()` returned so it committed | Batch execution and transaction commit are separate steps when `autoCommit=false` | Commit after validation and roll back when needed |
| `getUpdateCounts().length < input.size()` means remaining inputs never ran | The array reflects driver-reported state, which is especially insufficient on network errors | Check driver behavior; roll back and reconcile if state is unknown |
| `-3` is an ignorable error so the rest can commit | `EXECUTE_FAILED` flags a failed command | Apply your designed all-or-nothing or partial-success policy |
| Count `1` means generated key `1` | An update count is not a primary key | Use `getGeneratedKeys()` or appropriate API/SQL |
| Relying on `getGeneratedKeys()` row order without testing | Drivers/DBMSs may rewrite batches and alter key reporting | Verify compatibility or use application-generated keys |
| `clearBatch()` is rollback | It only affects the statement's pending batch queue | Use `Connection.rollback()` for transactions |
| Retrying every command on timeout | Some changes may have committed when state is unknown | Use stable IDs, checkpoints, and reconciliation |

## 11. Testing Against a Real Driver and Database

Mocking `PreparedStatement` can verify logic that classifies `-2` and `-3`, but **cannot verify** how the real driver actually returns counts on constraint failures or concurrent database execution. Maintain integration tests against your exact DBMS and driver version.

| Scenario | Setup | What to assert |
|---|---|---|
| All updates match one row | 3 existing IDs | 3 counts in exact order, each interpreted per driver |
| Non-existent ID included | Mid-batch command uses missing ID | `0` is handled as a business result, not an SQL exception |
| Statement violates constraint | Batch contains `INSERT` duplicating `PRIMARY KEY` | Catch `BatchUpdateException`; capture `getUpdateCounts()` and `SQLState` |
| Driver stops vs. continues | Valid commands follow a failing command | Verify array length and `EXECUTE_FAILED` codes per driver |
| Atomicity required | Later command fails after earlier updates succeeded | After rollback, no changes from the transaction persist |
| Driver returns `SUCCESS_NO_INFO` | Use a driver/mode reporting unknown counts | Do not add `-2` to totals; do not treat as failure |
| Multiple chunks | Split input across chunks | Local/global index mapping and checkpoints are accurate |
| Rollback/close failure | Simulate using a test wrapper/fault injection | Primary exception is preserved; cleanup errors appear in `suppressed` |
| Large counts | Driver supporting `executeLargeBatch()` | Preserves `long[]` and special status codes |

### Hands-On Exercises

1. Create the `product_prices` table from Section 3 and run a batch of three updates for IDs `101`, `102`, `103`. Explain why an illustrative result of `[1,0,1]` does not mean "the second statement threw an SQL error."
2. Write a function taking `int[]` that returns **known count sum**, **`SUCCESS_NO_INFO` count**, and a list of indices with `EXECUTE_FAILED`. Test with `[2,-2,0,1]` and `[1,-3,1]`.
3. Create an `INSERT` batch containing two commands with the same `PRIMARY KEY`. Catch `BatchUpdateException`, print `getUpdateCounts()`, `getSQLState()`, and `getNextException()`, and note whether your driver stops or continues after an error.
4. Enable manual transactions, execute a failing batch, then call `rollback()`. Re-read the table to verify earlier updates before the failure were not saved.
5. Test `executeLargeBatch()` and `getLargeUpdateCounts()` on your current driver, comparing `-2`/`-3` semantics with the `int[]` version.
6. Split a list into three chunks. Given an error at local index `7` of a chunk starting at global index `400`, identify the corresponding input record and design a checkpoint/retry strategy matching your transaction policy.
7. Discuss the business rule "every `UPDATE` must match exactly one row": when the driver returns `SUCCESS_NO_INFO`, choose between rollback and supplemental verification, and explain the trade-offs of each choice.

**Completion criteria:** learners accurately explain the meaning of non-negative update counts, `Statement.SUCCESS_NO_INFO`, and `Statement.EXECUTE_FAILED`; read `BatchUpdateException.getUpdateCounts()` under both stop and continue driver behaviors; map each result back to its input command; manage transactions to prevent unintended partial commits; and design tests, row-count reporting, chunked batching, and safe retries.
