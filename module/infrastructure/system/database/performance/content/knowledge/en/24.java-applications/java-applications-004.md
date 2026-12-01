# JDBC Batching: Batch Size, Transaction Boundaries, and Verifying Round Trips

When a Java application writes thousands or millions of rows, sending each statement individually can create a large number of round trips between the application and the database. Every round trip can incur network transmission overhead, protocol processing, statement parsing or execution, constraint checking, and logging. JDBC batching allows grouping multiple operations sharing the same template into a batch so the driver can send and process them in a manner suited to the DBMS. However, a single `executeBatch()` call does not guarantee that every driver turns the entire batch into a single SQL statement or exactly one network round trip.

Within the **Java Applications** chapter of the **DATABASE_PERFORMANCE** module, this lesson covers using JDBC batching, choosing batch sizes, defining transaction boundaries, and verifying actual round trips. The **DATABASE_PERFORMANCE** module builds a methodology for database performance optimization grounded in workload measurement, execution plans, statistics, and data access mechanics; topics include index design, SQL tuning, identifying transaction contention, I/O bottlenecks, memory, and post-change verification. Therefore, batch tuning must evaluate the application, JDBC driver, wire protocol, database, and concurrent workload together while maintaining data integrity requirements.

## 1. Which Costs Does JDBC Batching Address?

If an application sends one INSERT per row, the flow normally repeats:

1. The application binds parameters for the statement.
2. The driver serializes the statement and parameters into protocol messages.
3. The database receives and executes the statement.
4. The database returns status or affected row count.
5. The application proceeds to the next record.

At scale, the fixed overhead per submission can take up a substantial share of total time. Batching lets the application prepare multiple parameter sets for the same statement and call executeBatch so the driver processes them as a group.

Potential benefits include:

- Reducing how often the application invokes individual execution APIs.
- Giving the driver an opportunity to send multiple operations in a single exchange or optimize the protocol.
- Reusing PreparedStatements and execution plans.
- Reducing repeated parse/prepare overhead where supported by the driver and database.
- Increasing throughput when writing many records with the same structure.

Batching does not eliminate per-row processing costs in the database. Every row still requires data type checks, constraints, index updates, triggers, foreign keys, transaction logging, and business rules. If the bottleneck is index maintenance, lock contention, log I/O, or expensive triggers, batching statements may yield only partial gains.

## 2. Distinguishing Batch API, Network Round Trips, and Transactions

Three concepts are frequently confused:

- **Batch API:** the application collects multiple commands or parameter sets and calls executeBatch.
- **Network round trip:** an actual client-server exchange over the wire protocol. One API call can generate one or multiple network round trips depending on the driver and protocol.
- **Transaction:** a unit of commit or rollback bounded by ACID guarantees. A batch may reside within one transaction, or span multiple transactions.

For example, a batch of 500 parameter sets may be transmitted by the driver in one message or across multiple packets; the server may execute each statement individually, or the driver may rewrite them into a multi-row INSERT if supported and enabled. Calling executeBatch once does not prove there was only a single round trip.

Likewise, executeBatch does not automatically mean the entire batch commits atomically. If autoCommit is enabled, you must understand per-statement commit semantics and how the driver implements batching. When an atomic unit of work that can be rolled back is needed, the application should manage transactions explicitly.

## 3. Using PreparedStatement to Build Batches

PreparedStatement is well suited when many rows share the same SQL template and differ only in parameter values.

Example:

~~~java
String sql = """
    INSERT INTO order_items
        (order_id, product_id, quantity, unit_price)
    VALUES (?, ?, ?, ?)
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    for (OrderItem item : items) {
        ps.setLong(1, item.orderId());
        ps.setLong(2, item.productId());
        ps.setInt(3, item.quantity());
        ps.setBigDecimal(4, item.unitPrice());
        ps.addBatch();
    }

    int[] updateCounts = ps.executeBatch();
}
~~~

Each addBatch call appends the current parameter set to the PreparedStatement's batch. executeBatch instructs the driver to execute the queued items.

Advantages of PreparedStatement:

- Fixed statement structure with typed parameter binding.
- Reduced SQL injection risk compared to string concatenation.
- Potential reuse of statement preparation.
- Avoids reparsing full SQL text for every row when the driver/database supports reuse.

Do not create a new PreparedStatement per row when batching is the goal. Create one statement for the batch group, add parameter sets, execute in batches, and close the statement properly.

## 4. Multi-Row Batch Inserts

A typical insert flow prepares the statement, adds each parameter set, executes the batch, and verifies results.

~~~java
connection.setAutoCommit(false);

String sql = """
    INSERT INTO events (event_id, event_type, occurred_at)
    VALUES (?, ?, ?)
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    for (Event event : events) {
        ps.setLong(1, event.id());
        ps.setString(2, event.type());
        ps.setObject(3, event.occurredAt());
        ps.addBatch();
    }

    int[] counts = ps.executeBatch();
    verifyBatchCounts(counts, events.size());

    connection.commit();
} catch (SQLException ex) {
    try {
        connection.rollback();
    } catch (SQLException rollbackError) {
        ex.addSuppressed(rollbackError);
    }
    throw ex;
} finally {
    connection.setAutoCommit(true);
}
~~~

This is an illustrative pattern. In real applications, connections usually come from a connection pool; you must manage returning the connection, autoCommit state, and errors when resetting state. Never return a connection to the pool with an open transaction or unexpected session configuration.

If a loop can add millions of items, do not hold them all in a single batch. Split into chunks to bound memory usage and keep transactions controlled.

## 5. Batch Updates and Deletes

Batching also applies to updates or deletes sharing the same statement template:

~~~java
String sql = """
    UPDATE inventory
    SET available_quantity = available_quantity - ?
    WHERE product_id = ?
      AND available_quantity >= ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    for (Reservation reservation : reservations) {
        ps.setInt(1, reservation.quantity());
        ps.setLong(2, reservation.productId());
        ps.setInt(3, reservation.quantity());
        ps.addBatch();
    }

    int[] counts = ps.executeBatch();
}
~~~

You must interpret affected row counts carefully. For conditional UPDATEs, a count of 0 could mean the record does not exist, inventory is insufficient, or the condition was not met. Never automatically assume every item in the batch succeeded just because executeBatch did not throw an exception.

If business logic needs to distinguish causes, you may need an extra query, a statement design returning clearer status, or a database-specific mechanism. Avoid adding a per-row SELECT if doing so reintroduces the round-trip cost batching was meant to eliminate.

## 6. Choosing Batch Size

Batch size is the number of operations or parameter sets sent in one executeBatch call. No single optimal value fits every system.

Batches that are too small increase executeBatch calls and round trips. Batches that are too large can:

- Hold many parameter sets in application or driver heap memory.
- Inflate network message sizes.
- Create long transactions that hold locks for extended periods.
- Increase database memory and processing work.
- Cause sudden spikes in transaction logs or undo/redo generation.
- Increase rollback time on failure.
- Give a single batch failure a large blast radius.
- Increase latency for other requests due to CPU, I/O, or connection contention.

Determine batch size empirically. You can start testing with levels such as 100, 250, 500, or 1,000 rows depending on row width and driver, then measure. These are only test points, not fixed recommendations.

### 6.1. Factors Affecting Batch Size

- Average size of each row and parameter count.
- Total bytes sent in one batch.
- Packet/message limits of the driver, proxy, and database.
- Execution time per statement.
- Number of indexes, triggers, and constraints to update.
- Degree of lock contention.
- Database log write and I/O capacity.
- JVM and driver heap memory.
- Number of concurrent batches running.
- Atomicity requirements and acceptable rollback duration.

A batch of 1,000 rows may be tiny when rows hold a few integers, yet huge if each row carries large JSON or BLOB payloads. Consider bounding by both row count and byte size, not just count alone.

### 6.2. Selecting Batch Size by Measurement

Test incrementally across representative data. Record:

- Total duration of the entire job.
- Duration of each executeBatch call.
- Number of batches and rows per batch.
- Throughput in rows/second.
- p50, p95, and p99 of batch duration.
- Heap usage and garbage collection.
- Database CPU, I/O, and transaction log volume.
- Lock waits, deadlocks, and timeouts.
- Number of network round trips if observable.

Throughput typically rises as batch size increases until reaching saturation. Beyond that point, larger batches can degrade p99, lock duration, or memory pressure without meaningful throughput gains. Choose a balanced point that satisfies SLOs and concurrent load.

## 7. Chunking and Flushing Batches

For large datasets, applications typically append items and execute the batch whenever a threshold is reached:

~~~java
int batchSize = 500;
int pending = 0;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    for (Event event : events) {
        bindEvent(ps, event);
        ps.addBatch();
        pending++;

        if (pending == batchSize) {
            int[] counts = ps.executeBatch();
            verifyBatchCounts(counts, pending);
            ps.clearBatch();
            pending = 0;
        }
    }

    if (pending > 0) {
        int[] counts = ps.executeBatch();
        verifyBatchCounts(counts, pending);
        ps.clearBatch();
    }
}
~~~

executeBatch normally consumes the current batch, but clearBatch explicitly communicates the intent to clear pending commands and avoids retaining unnecessary state. Verify driver behavior if vendor extensions are active.

Tracking the pending item count handles the trailing remainder at the end. If you forget the remainder, the final rows fewer than batchSize will never execute.

When a batch runs inside a transaction, deciding whether to commit per chunk or after the entire dataset is a separate decision. Flushing a batch does not equal committing.

## 8. Transaction Boundaries: Commit per Chunk or Commit All at Once?

Two common strategies exist:

**One transaction for the entire job:** every chunk is executeBatch'd within the same transaction and committed only when everything succeeds. On error, roll back everything.

Advantages:

- Job-wide atomicity.
- Leaves no partially committed chunks behind.
- Simpler when business rules demand all-or-nothing.

Limitations:

- Transactions can become very long.
- Locks and row versions can be held for extended periods.
- Transaction logs/undo space can grow large.
- Rollbacks can consume substantial time and resources.
- Higher risk of deadlocks or interference with other workloads.

**One transaction per chunk:** after a chunk succeeds, commit that chunk and move on to the next.

Advantages:

- Bounds the amount of rollback work.
- Releases locks sooner.
- Shrinks transaction size and log retention per unit of work.
- Easier to resume from checkpoints if the workflow is designed for it.

Limitations:

- The overall job is no longer atomic.
- Failures in later chunks do not automatically roll back already-committed chunks.
- Requires checkpoints, replayability, and duplicate handling.
- Reports may observe partially loaded data.

Choose transaction boundaries according to the business contract. If importing a file must succeed or fail as a whole, you may need one large transaction or a staging-then-atomic-publish pattern. If batch ingestion is resumable, per-chunk commits with checkpoints may fit better.

## 9. Example of Committing per Chunk

~~~java
int batchSize = 500;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    connection.setAutoCommit(false);

    int pending = 0;

    for (Event event : events) {
        bindEvent(ps, event);
        ps.addBatch();
        pending++;

        if (pending == batchSize) {
            int[] counts = ps.executeBatch();
            verifyBatchCounts(counts, pending);
            connection.commit();
            ps.clearBatch();
            pending = 0;
        }
    }

    if (pending > 0) {
        int[] counts = ps.executeBatch();
        verifyBatchCounts(counts, pending);
        connection.commit();
        ps.clearBatch();
    }
} catch (SQLException ex) {
    try {
        connection.rollback();
    } catch (SQLException rollbackError) {
        ex.addSuppressed(rollbackError);
    }
    throw ex;
}
~~~

This pattern illustrates per-chunk commit boundaries. Once a chunk is committed, a rollback in a later chunk cannot undo earlier chunks. In pooled applications, keep autoCommit and cleanup inside a safe connection management structure, including on exceptions.

Also avoid holding a connection open while reading files, making HTTP calls, or performing non-database work. Prepare data outside the transaction where possible, then open the transaction only for the required writes.

## 10. Checking Update Counts

executeBatch returns an array of update counts, with each element corresponding to a statement in the batch per JDBC and driver rules. Common values include:

- Non-negative integer: number of affected rows or count reported by the driver/database.
- Statement.SUCCESS_NO_INFO: the command succeeded, but the driver does not know the exact row count.
- Statement.EXECUTE_FAILED: the command failed in a batch where the driver continues processing elements after an error.

Not all drivers report the same level of detail. When a batch is rewritten into a multi-row statement, the length and mapping of update counts can vary by driver.

Verification example:

~~~java
static void verifyBatchCounts(int[] counts, int expected) throws SQLException {
    if (counts.length != expected) {
        throw new SQLException(
            "Unexpected batch result count: " + counts.length
        );
    }

    for (int i = 0; i < counts.length; i++) {
        int count = counts[i];

        if (count == Statement.EXECUTE_FAILED) {
            throw new SQLException("Batch item failed at index " + i);
        }

        if (count == Statement.SUCCESS_NO_INFO) {
            continue;
        }

        if (count < 0) {
            throw new SQLException("Unknown update count at index " + i);
        }
    }
}
~~~

Do not assume every INSERT always returns 1 or every UPDATE always returns 1. Some drivers return SUCCESS_NO_INFO; some operations affect 0 rows or multiple rows. Define success criteria based on business semantics and driver capabilities.

If you need to confirm exact rows created, reconcile via business keys or an aggregate query by batch ID. Avoid relying solely on update counts if the driver does not guarantee exact numbers.

## 11. Handling BatchUpdateException and Partial Failures

When an item in a batch fails, JDBC can throw BatchUpdateException. This exception exposes update counts for the commands processed according to driver behavior.

Two behaviors are common:

- The driver stops at the failing command and returns results up to that point.
- The driver continues executing remaining commands and marks errors accordingly.

Exact behavior depends on the driver and database. Inspect getUpdateCounts or getLargeUpdateCounts, the SQLException chain, and underlying error details.

Example:

~~~java
try {
    int[] counts = ps.executeBatch();
    verifyBatchCounts(counts, expected);
} catch (BatchUpdateException ex) {
    int[] counts = ex.getUpdateCounts();

    logBatchFailure(counts, ex.getSQLState(), ex.getErrorCode());

    try {
        connection.rollback();
    } catch (SQLException rollbackError) {
        ex.addSuppressed(rollbackError);
    }

    throw ex;
}
~~~

If the whole batch is inside an uncommitted transaction, rollback can restore the transaction to its pre-batch state as supported by the database. If autoCommit or the driver committed some operations, or if earlier chunks already committed, the current rollback cannot undo what was already committed.

Do not blindly retry the entire batch without knowing which items succeeded. Retries can create duplicate records or deduct inventory twice. Design idempotency using business keys, unique constraints, import batch IDs, or checkpoint tables.

## 12. Savepoints and Partial Handling

If business rules allow one chunk to fail while keeping earlier operations in the same transaction, you can consider a Savepoint. However, rolling back to a savepoint, continuing the transaction, and driver batch handling must be tested against your exact database.

Conceptual example:

~~~java
Savepoint beforeChunk = connection.setSavepoint();

try {
    int[] counts = ps.executeBatch();
    verifyBatchCounts(counts, expected);
} catch (BatchUpdateException ex) {
    connection.rollback(beforeChunk);
    recordRejectedChunk(ex);
}
~~~

After rolling back to a savepoint, whether the transaction can continue depends on the DBMS. Not every error permits continuing; some databases mark the transaction as failed until a full rollback or rollback to a valid savepoint occurs.

If you need to isolate individual bad records, large batches may not be suitable. You can shrink chunks, load into a staging table then validate, or reprocess bad records individually after identifying a failed group. Balance diagnostic granularity against round-trip cost.

## 13. How Can Drivers Rewrite Batches?

JDBC defines the batch API, while specific wire protocol optimizations are the responsibility of the driver and DBMS.

Several possibilities exist:

- Sending multiple execution requests in a single exchange.
- Using protocol pipelining or a dedicated batch protocol.
- Rewriting multiple identical-template INSERTs into a single multi-row INSERT.
- Using prepared statements and transmitting multiple parameter sets.
- Executing statements sequentially while still reducing some client-side overhead.
- Splitting large batches into smaller sub-batches due to protocol limits.

For example, some drivers offer configuration options to rewrite batched INSERTs. MySQL Connector/J has `rewriteBatchedStatements`; PostgreSQL JDBC has `reWriteBatchedInserts`. Option names, defaults, eligibility conditions, and side effects vary by driver version. Never enable an option simply because its name sounds faster.

Verify:

- Does the driver actually rewrite the statement?
- Are there limits on row count or statement size?
- Are generated keys properly supported when rewriting is active?
- Do update counts change semantics?
- Does the driver split the batch internally?
- How many requests appear in server logs or network traces?
- Does the statement have triggers, RETURNING clauses, or traits that disable rewriting?

## 14. Verifying Actual Round Trips

To confirm whether batching actually reduces round trips, observe across multiple layers.

**In the application:**

- Number of executeBatch calls.
- Number of items per batch.
- Time spent binding, calling executeBatch, and committing.
- Active connections in use.
- Connection pool acquisition wait time.

**In the driver and protocol:**

- Appropriate driver tracing or logging.
- Protocol request/response counts if tooling supports it.
- Transmitted message sizes.
- Internal batch splitting counts.
- Rewrite or pipelining behavior.

**In the database:**

- Statement execution counts.
- Parse/prepare counts if statistics are available.
- Rows inserted/updated.
- CPU and elapsed time.
- Log bytes, I/O, and lock waits.
- Client/network-related wait events.

Do not equate executeBatch call count with network round trips. Nor should you equate statements appearing in SQL logs with network packets. One transmission can carry multiple statements; one batch can be split by the driver into multiple round trips.

Without network tracing, combine driver diagnostics, database statement statistics, and application timings. Be explicit in conclusions about whether a metric reflects API calls, server-executed statements, or observed network round trips.

## 15. Batch Size and Tail Latency

Large batches often improve throughput up to a point, yet can lengthen the completion time of each chunk. That affects p95/p99 and other requests competing for the same connections or database resources.

If a batch runs synchronously inside a user request, large batches cause the request to hold connections longer. If run in the background, oversized batches can force other transactions to wait on locks or I/O.

Measure separately:

- Single executeBatch duration.
- Commit duration.
- Total import duration.
- Interactive request latency while imports run.
- p95/p99 of other queries.
- Lock waits and deadlocks.
- Connection pool wait times.

Do not optimize import throughput at the expense of severely degrading interactive workload latency. You may need rate limiting, off-peak scheduling, queues, or dedicated connection pools with strict caps.

## 16. Bulk Loading May Fit Better Than JDBC Batching

JDBC batching fits many application workflows needing transactions and bound parameters. However, when loading tens of millions of rows, dedicated bulk-loading mechanisms can be much more efficient.

Examples by DBMS:

- PostgreSQL COPY.
- SQL Server BULK INSERT or bcp.
- Oracle SQL*Loader or direct-path insert.
- MySQL LOAD DATA.

Bulk loading can minimize protocol overhead and optimize write paths. In exchange, it may have different semantics for constraints, triggers, logging, transactions, and error handling compared to regular INSERTs. Do not switch to bulk loading without checking integrity rules, privileges, rollback behavior, and bad-record handling.

Benchmark JDBC batching against bulk loading on the same data, indexes/constraints, and transaction requirements. Compare total time, throughput, log generation, I/O, and recoverability.

## 17. Generated Keys and Mapping Order

Some batch inserts need auto-generated keys from the database. JDBC supports requesting generated keys via prepareStatement with RETURN_GENERATED_KEYS or equivalent APIs, yet batch support and mapping order depend on the driver.

Do not assume:

- That every driver returns generated keys for batches.
- That the number of returned keys always equals the number of submitted items.
- That key order always matches addBatch order.
- That rewriting into multi-row INSERTs preserves the same generated-key behavior.

If deterministic mapping is required, use application-generated keys prior to insert, an import correlation ID, or a tested DBMS-specific RETURNING/OUTPUT mechanism. If you must read generated keys, verify your exact driver and version support the batch scenario in use.

## 18. Data Types, NULLs, and Parameters in Batches

Every parameter set must be bound with the right type. A type error on one element can fail the batch or trigger unwanted driver conversions.

Example:

~~~java
ps.setBigDecimal(1, item.amount());

if (item.note() == null) {
    ps.setNull(2, Types.VARCHAR);
} else {
    ps.setString(2, item.note());
}
~~~

Never leave a previous row's parameter value intact when the new row's field is NULL. If you skip setNull, the driver may reuse the value previously bound at that parameter index depending on how binding code is written.

Check:

- Numeric types and precision/scale.
- Timestamps and time zones.
- Strings and column length limits.
- NULLs and corresponding SQL types.
- Binary/LOB values.
- Character encoding.
- Values exceeding column bounds or constraints.

Batching sends larger volumes of data at once, so a single bad value can fail a large portion of the batch. Application-side validation reduces obvious errors, while database constraints remain the final integrity guardrail.

## 19. Connection Pools and Transaction State Management

Batches normally run longer than single statements. Keep the connection stable across the entire unit of work, especially when temporary tables, transactions, or session settings are used.

Principles:

- Acquire one connection per batch/transaction unit.
- Do not return the connection to the pool before commit or rollback completes.
- Restore autoCommit and any modified session settings.
- Close PreparedStatement and ResultSet with try-with-resources.
- Never span steps of the same transaction across multiple connections.
- Limit concurrent writers to avoid pool exhaustion.
- Handle exceptions during commit, rollback, or connection reset.

If a connection drops during commit, the application may not know whether the transaction committed. This is an indeterminate outcome. Safe retries require idempotency keys or database state reconciliation, not merely resending the batch.

## 20. Complete Example: Checkpointed Chunked Event Ingestion

Suppose an ingestion job reads events from an external source. Each event has a unique event_id. The job writes 500 rows per chunk and persists a checkpoint after each successful commit.

Table schema:

~~~sql
CREATE TABLE imported_events (
    event_id BIGINT PRIMARY KEY,
    import_job_id VARCHAR(64) NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    occurred_at TIMESTAMP NOT NULL
);
~~~

Checkpoint table:

~~~sql
CREATE TABLE import_checkpoint (
    import_job_id VARCHAR(64) PRIMARY KEY,
    last_event_id BIGINT NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
~~~

For each chunk, the application executes within the same transaction:

1. Insert events using PreparedStatement.addBatch.
2. Call executeBatch.
3. Verify update counts or handle SUCCESS_NO_INFO.
4. Update the checkpoint in the same transaction.
5. Commit.
6. Only after commit, mark the chunk completed in orchestration state.

If event_id already exists, the unique constraint detects the duplicate. The job must define the rule: skip existing records, update them, or treat as an error. You can use a DBMS-appropriate upsert statement or controlled error handling. Never swallow all duplicate exceptions, as that can mask genuine data conflicts.

The checkpoint must be updated in the same transaction as the chunk data. If you update the checkpoint after committing data in a separate transaction, a failure between the two steps can cause the job to read the stale checkpoint and resend the chunk. Idempotency is still required to guard retries.

## 21. JDBC Batch Benchmarking Workflow

To pick batch sizes and verify gains, run controlled experiments:

1. **Establish a baseline:** measure row-by-row inserts with identical data, indexes, constraints, and transaction semantics.
2. **Hold the environment steady:** use the same JVM, JDBC driver, database, network, and dataset.
3. **Test multiple batch sizes:** step up by row count and byte size.
4. **Test transaction boundaries:** whole-job transaction vs. per-chunk commits if business rules permit.
5. **Check driver options:** toggle rewrite or batching options per documentation.
6. **Measure round trips:** combine application metrics, driver traces, and database statistics.
7. **Measure performance:** throughput, p50/p95/p99, CPU, I/O, log bytes, lock waits, and pool waits.
8. **Measure memory:** heap, allocation rate, garbage collection, and batch buffer sizes in the driver.
9. **Test failure modes:** duplicate keys, timeouts, deadlocks, network disconnects, and mid-chunk failures.
10. **Reconcile data:** row counts, keys, checksums, or totals by batch ID.
11. **Test concurrency:** multiple concurrent writers alongside interactive read/write workloads.
12. **Choose the balance point:** favor settings meeting SLOs, integrity, and recoverability.

Measure batch assembly, parameter binding, executeBatch, and commit together. Measuring only executeBatch can hide source parsing, type conversion, or commit overhead.

## 22. Common Mistakes

- **Assuming one executeBatch equals one round trip.** The driver may split or execute across multiple requests.
- **Assuming a batch automatically forms an atomic transaction.** Transactions depend on autoCommit and actual commit boundaries.
- **Choosing the largest possible batch size.** Oversized batches raise memory, lock duration, logs, and rollback scope.
- **Holding millions of parameter sets in one batch.** Can cause heap pressure and GC pauses.
- **Committing every row.** Increases commit and round-trip overhead; only appropriate when business rules require it.
- **Committing chunks without checkpoints/idempotency.** Retries can create duplicates or double-apply work.
- **Ignoring update counts.** executeBatch returning without an exception does not mean every row affected the expected count.
- **Retrying everything after BatchUpdateException.** Part of the batch may already have executed or committed.
- **Trusting generated keys are always in order.** Behavior depends on the driver and rewriting mode.
- **Enabling driver rewriting in production without testing.** Update counts, generated keys, and statement limits can change.
- **Measuring API calls instead of round trips.** The two metrics are not equivalent.
- **Optimizing imports while ignoring interactive workloads.** Batches can monopolize connections, CPU, logs, and I/O.
- **Not checking connection state after errors.** An unrolled-back or unreset connection can break subsequent requests.

## 23. JDBC Batch Design Checklist

- [ ] Verified operations share a SQL template and are suitable for batching.
- [ ] Used PreparedStatement and bound parameters with exact types.
- [ ] Sized batches by both row count and byte size.
- [ ] Flushed the trailing remainder at the end of chunks.
- [ ] Distinguished executeBatch from commit and network round trips.
- [ ] Checked whether the driver rewrites, pipelines, or splits batches internally.
- [ ] Selected transaction boundaries matching atomicity requirements.
- [ ] Defined error handling, update count verification, and BatchUpdateException handling.
- [ ] Designed idempotency/checkpoints for retryable chunks.
- [ ] Verified generated keys behavior if needed by business logic.
- [ ] Managed connection pool, autoCommit, rollback, and cleanup properly.
- [ ] Checked NULLs, precision/scale, timestamps, and out-of-range values.
- [ ] Measured round trips with evidence from driver/protocol/database.
- [ ] Measured throughput, p95/p99, CPU, I/O, logs, locks, and heap.
- [ ] Verified impact on other queries under concurrency.
- [ ] Reconciled row counts and data after ingestion.

## 24. Key Takeaways

JDBC batching groups multiple parameter sets or operations sharing a template so the driver has the opportunity to cut submission and processing overhead. Effectiveness depends on the driver, protocol, database, row size, indexes, constraints, transactions, and concurrent load. Calling executeBatch once guarantees neither a single network round trip nor an atomic transaction.

Choose batch sizes through benchmarks, manage transactions according to atomicity needs, check update counts, and handle BatchUpdateException accounting for partially executed items. For chunked commits, pair checkpoints with idempotency for safe retries. Finally, verify round trips using metrics across the application, driver or protocol, and database layers, measuring the full pipeline alongside its impact on p95/p99, memory, logs, locks, and I/O.
