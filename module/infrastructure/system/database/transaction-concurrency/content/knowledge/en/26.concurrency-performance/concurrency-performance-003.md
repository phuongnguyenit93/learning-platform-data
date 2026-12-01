# Batch Size, COMMIT Frequency, and Resource Hold Duration

When processing many records, concurrency performance depends significantly on how many operations are sent in a single batch, how many operations sit inside one transaction, and when the transaction ends. Grouping too few operations increases round trips and commit overhead. Grouping too many lengthens transactions, holds locks longer, ties up connections, swells log volume, and makes rollbacks or recovery expensive.

Good design separates three concepts:

- **Batch size:** the number of statements or records sent/executed together in one round.
- **Transaction size:** the number of operations protected by the same BEGIN/COMMIT boundary.
- **Commit frequency:** how often commits occur for a given amount of work, usually expressed as records or time between commits.

These three values are related but need not be equal. An application might send batches of 200 records each, run five batches inside one transaction, and then commit 1,000 records. Understanding this distinction helps balance throughput, latency, contention, and recoverability.

## 1. Batch Size and Transaction Size Solve Two Different Problems

Suppose a job needs to import 10,000 rows of data.

You could send each row individually:

~~~text
INSERT row 1
INSERT row 2
INSERT row 3
...
INSERT row 10000
~~~

This creates many database calls, protocol exchanges, and potentially many round trips. JDBC batching lets you group multiple similar statements before sending or executing them:

~~~java
for (ImportRow row : rows) {
    statement.setLong(1, row.id());
    statement.setString(2, row.name());
    statement.addBatch();
}
statement.executeBatch();
~~~

executeBatch() does not automatically mean COMMIT. If the connection is in manual transaction mode, the batched statements remain part of the current transaction until commit or rollback.

For example, a single transaction could run:

~~~text
BEGIN
  executeBatch 200 rows
  executeBatch 200 rows
  executeBatch 200 rows
  executeBatch 200 rows
  executeBatch 200 rows
COMMIT
~~~

In this example:

- Batch size is 200.
- Transaction size is 1,000 rows.
- Commit frequency is once per 1,000 rows.

If you change batch size to 100 while still committing every 1,000 rows, the transaction stays the same size but executes executeBatch() more times. If you keep batch size at 200 while committing every 400 rows, each transaction contains two batches.

Do not refer to every form of grouping as a "batch transaction." State explicitly the rows per send, rows per transaction, and commit frequency.

## 2. Why Too-Small Batches Hurt Throughput

Every statement submission can incur fixed overhead:

- Sending the request and receiving the response over the network.
- Parsing or preparing the statement, depending on the driver and prepared statements.
- Converting parameters and allocating objects in the application.
- Statement dispatch and checking constraints, indexes, and triggers.
- Transaction/commit overhead if the application commits after every statement.

If you send each record individually and commit every time, the system may spend more time on protocol and commit work than on processing data.

Batching reduces call counts and leverages prepared statements. Some drivers also support rewriting a batch into a single multi-value INSERT or optimizing protocol framing. This behavior depends on the driver, configuration, and DBMS; addBatch() does not guarantee every driver collapses statements into a single network round trip.

Example:

~~~sql
INSERT INTO event_log (event_id, event_type)
VALUES
    (101, 'CREATED'),
    (102, 'UPDATED'),
    (103, 'CANCELLED');
~~~

A multi-row INSERT can reduce overhead compared to three separate INSERTs. However, oversized statements also hit limits on parameter counts, packet sizes, memory, and execution time. Pick a size suited to the driver and database.

## 3. Why Overly Large Batches or Transactions Increase Contention

When a transaction updates many rows, it may hold many locks until it finishes. Other transactions needing those rows or related ranges must wait.

Example:

~~~sql
BEGIN;

UPDATE account
SET status = 'REVIEW'
WHERE customer_id = 77;

-- Process thousands more records and compute results.
-- Transaction has not committed yet.

COMMIT;
~~~

If the UPDATE affects thousands of accounts, the transaction can hold many write locks throughout the rest of its work. Another small transaction wanting to update just one account in that set may still have to wait.

Long transactions can cause:

- Longer lock waits and fewer transactions able to make concurrent progress.
- Higher deadlock probability when multiple transactions hold large overlapping lock sets.
- Greater risk of lock escalation in DBMSs that escalate locks.
- Holding pooled connections for long periods, starving other requests of connections.
- Larger amounts of data to roll back on error.
- Longer retention of old row versions or undo needed in MVCC engines.
- High log volume, making crash recovery or replication catch-up heavier.

Not every lock lasts until COMMIT. Some read locks or internal locks exist only for the duration of a statement; however, write locks and many transaction-protecting locks are typically held until the transaction ends. Check the specific lock types and engine.

Furthermore, a long transaction does not mean every CPU resource or latch is held the entire time. Latches typically protect in-memory structures briefly. Distinguish transaction locks, latches, connections, row versions, and logs when analyzing resource contention.

## 4. COMMIT Frequency Introduces a Trade-Off

Committing typically requires the database to complete durability work per its configuration. In log-based databases, commit may wait for log records to flush according to the durability policy. Some systems use group commit so multiple transactions share a single flush; thus you should not assume every COMMIT triggers an independent physical disk write.

### 4.1. Committing Too Frequently

If you commit after every row:

- Increases commit count and coordination overhead.
- May increase waits for log flushes or commit acknowledgments.
- Each row becomes an independent atomic unit, so a job can leave partial results.
- If a later row fails, previously committed rows do not roll back automatically.

The upside is short transactions, early lock release, and minimal rollback work per transaction. This can be the right choice when each row is an independent business unit and partial progress is acceptable.

### 4.2. Committing Too Infrequently

If you commit after hundreds of thousands or millions of rows:

- The transaction holds resources for a long time.
- Retained logs/undo or row versions can grow substantially.
- Rolling back a failure near the end can require undoing huge amounts of work.
- A failed transaction can waste all prior processing time.
- It can lengthen recovery time and impact other concurrent transactions.

The upside is fewer commits per record and preserving atomicity across a large block of work. Use this only when the business boundary truly requires all-or-nothing semantics and the system has sufficient resources.

### 4.3. Committing by Chunk

A balanced approach divides the job into independent chunks:

~~~text
Chunk 1: 1,000 rows -> COMMIT
Chunk 2: 1,000 rows -> COMMIT
Chunk 3: 1,000 rows -> COMMIT
...
~~~

This bounds lock hold duration and rollback scope. If chunk 4 fails, the three committed chunks remain persisted. Consequently, the application needs checkpoints and safe restart capability.

Never switch from a single overall transaction to chunked commits if the business requires all 10,000 rows to appear atomically. Splitting transactions alters consistency semantics and intermediate visibility.

## 5. Comparing Three Strategies by Example

Suppose a job imports 10,000 rows:

| Strategy | Batch size | Transaction size | Commits | Characteristics |
|---|---:|---:|---:|---|
| Row-by-row | 1 | 1 | 10,000 | Simple, very short transactions, high commit overhead |
| One large transaction | 500 | 10,000 | 1 | Few commits, but long resource hold and huge rollback |
| Chunked commits | 250 | 1,000 | 10 | Bounds transaction size, uses checkpoints and partial-progress handling |

These numbers are starting examples, not optimal values for every database. A batch of 250 may be too small for one driver and too large for another. A 1,000-row transaction may fit an append-only table yet cause severe contention on a table with hot rows and triggers.

Measure on a production-like workload instead of guessing a number.

## 6. JDBC Pattern: Send Small Batches, Commit in Larger Chunks

The following example imports data in 1,000-row chunks, with each executeBatch() sending at most 200 rows. All five batches sit inside the same transaction.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.List;

public final class BatchImporter {
    private static final int BATCH_SIZE = 200;
    private static final int CHUNK_SIZE = 1_000;

    public void importRows(Connection connection, List<ImportRow> rows)
            throws SQLException {

        connection.setAutoCommit(false);

        String sql = """
            INSERT INTO event_log (event_id, event_type)
            VALUES (?, ?)
            """;

        try (PreparedStatement statement =
                 connection.prepareStatement(sql)) {

            int inChunk = 0;

            for (ImportRow row : rows) {
                statement.setLong(1, row.id());
                statement.setString(2, row.type());
                statement.addBatch();

                inChunk++;

                if (inChunk % BATCH_SIZE == 0) {
                    statement.executeBatch();
                }

                if (inChunk == CHUNK_SIZE) {
                    if (inChunk % BATCH_SIZE != 0) {
                        statement.executeBatch();
                    }

                    connection.commit();
                    inChunk = 0;
                }
            }

            if (inChunk > 0) {
                if (inChunk % BATCH_SIZE != 0) {
                    statement.executeBatch();
                }
                connection.commit();
            }
        } catch (SQLException error) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                error.addSuppressed(rollbackError);
            }
            throw error;
        }
    }
}
~~~

This is an illustrative example. In real applications, define who owns the connection and transaction, reset autoCommit before returning the connection to the pool, and properly handle exceptions from both executeBatch() and commit().

Key points to note:

- executeBatch() sends/executes queued statements without committing the transaction.
- Each chunk ends with commit().
- The final chunk may be smaller than CHUNK_SIZE.
- If a batch inside a chunk fails, roll back the entire current chunk under all-or-nothing chunk policy.
- Previously committed chunks remain persisted.

If you need a single transaction for the entire list, move commit() outside the loop. Then transaction size equals the full row count, even though executeBatch() is still called multiple times.

## 7. Handling Batch Errors and Partial Update Results

JDBC may throw BatchUpdateException when a batch fails. getUpdateCounts() provides information about statements the driver reports as executed or unknown status per driver convention.

Do not assume every driver stops a batch at the same point or returns the same update count conventions. Some drivers continue processing remaining statements; others stop on the first error. Read your driver's documentation and verify actual behavior.

If chunks must be atomic:

1. Catch the error from executeBatch().
2. Roll back the entire current chunk transaction.
3. Log the chunk and failure cause.
4. Do not mark the chunk checkpoint as complete.
5. Retry only if the error is classified as transient and the operation is safe to repeat.

If each row is an independent business item and partial success is allowed, you can use savepoints or split smaller groups into separate transactions. In that case, persist per-record success/failure outcomes and define how dependent rows are handled.

Do not treat getUpdateCounts() as proof that data has been committed. Batch execution and transaction commit are two distinct events.

## 8. Checkpoints for Resuming Jobs After Chunked Commits

Chunked commits improve job recoverability, provided you know which chunks finished. A checkpoint can store the job ID and the last processed key:

~~~sql
CREATE TABLE import_progress (
    job_id       BIGINT PRIMARY KEY,
    last_item_id BIGINT NOT NULL,
    updated_at   TIMESTAMP NOT NULL
);
~~~

Inside the same transaction as the chunk:

1. Write the chunk's records.
2. Update last_item_id to the last processed key.
3. Commit both the data and the checkpoint.

If data commits without the checkpoint, the job may rerun the chunk and create duplicate data. If the checkpoint commits before the data, the job may skip unpersisted records. Both changes must therefore live in the same database transaction.

Example flow:

~~~sql
BEGIN;

-- Write the current chunk's data.
INSERT INTO event_log (event_id, event_type)
VALUES
    (1001, 'CREATED'),
    (1002, 'UPDATED');

-- Checkpoint must be written in the same transaction.
UPDATE import_progress
SET last_item_id = 1002,
    updated_at = CURRENT_TIMESTAMP
WHERE job_id = 55;

COMMIT;
~~~

When resuming, fetch records with keys greater than last_item_id in a deterministic order. Keyset pagination is usually better than large OFFSETs because data may be inserted or deleted while the job runs.

If the source dataset can change during import, define a source snapshot or watermark. Storing only the last key is insufficient to guarantee you do not miss late-arriving records with smaller keys.

## 9. Using Idempotency Keys for Safe Chunk Retries

Checkpoints tell you where to resume, while idempotency protects against a chunk being re-submitted. You can use a unique key per source record or on the combination of job ID and source ID.

Example:

~~~sql
CREATE UNIQUE INDEX uq_import_job_source
ON imported_event (job_id, source_event_id);
~~~

On chunk retry, the database can reject previously imported records or apply an appropriate upsert. Clearly define what a duplicate means:

- A record already processed successfully earlier.
- A duplicate record in the source data itself.
- A data conflict requiring investigation.

Do not blindly use ON CONFLICT DO NOTHING or INSERT IGNORE if doing so could mask a different payload for the same source ID. You can store a fingerprint to verify that the retried content matches what was previously written.

If a chunk writes multiple related data types, all changes and the checkpoint belong in the same transaction. A single unique key alone does not protect related tables from half-finished states.

## 10. Resource Hold Time Depends on More Than Row Count

Two transactions each updating 1,000 rows can still have vastly different resource hold times.

Contributing factors:

- **Indexes:** missing suitable indexes can cause UPDATEs to scan and lock wider ranges.
- **Hot rows:** multiple transactions updating a single summary row must wait on each other.
- **Triggers:** each row can fire additional SELECT/INSERT/UPDATEs, expanding the read/write set.
- **Foreign keys and constraints:** validating references or rules may require extra accesses.
- **Update ordering:** two transactions locking tables or rows in opposite orders can deadlock.
- **Network and application work:** calling external services, processing files, or computing while a transaction is open extends resource hold duration.
- **Log throughput:** write-heavy transactions may wait on log flushes or hit I/O limits.
- **Connection pool:** long transactions pin connections, forcing other requests to wait for a connection.
- **MVCC cleanup:** long-running read transactions pin old snapshots, preventing old row versions from being reclaimed.

Measure both total time from transaction begin to commit and actual lock hold duration. They are related, though not identical. For example, a transaction may open before reading data, while write locks are only acquired midway through.

## 11. MVCC, Undo, and Logs When Transactions Run Long

In MVCC engines, a transaction reading an old snapshot may need prior row versions to maintain a consistent view.

Long-running transactions can force the system to retain old versions longer:

- PostgreSQL cannot vacuum tuple versions still needed by an old snapshot.
- InnoDB may have to retain undo history to serve consistent reads for active transactions.
- SQL Server row versioning uses the version store; long read transactions extend row version retention.
- Oracle uses undo to reconstruct consistent reads; long read workloads increase pressure on undo retention and undo space.

Exact mechanisms and symptoms vary by product. Still, the general rule holds: the longer transactions and snapshots stay open, the longer the engine may need to retain historical data.

A long read-only job can also create MVCC pressure even if it holds few write locks. Therefore, do not inspect only UPDATE counts or lock counts; also watch vacuum/undo/version store metrics and transaction age.

## 12. Impact on Replication and Recovery

Large transactions typically generate large log volumes. Depending on the system, this may be WAL, redo log, or transaction log. Replicas must receive and apply these changes according to the replication mechanism.

Large transactions can:

- Produce large log bursts.
- Increase the time a replica takes to apply a single large transaction.
- Increase replication lag.
- Increase rollback or recovery time if the transaction aborts or the database crashes.
- Put pressure on I/O and log storage capacity.

Committing more frequently allows log segments to be acknowledged and replicas to advance in smaller increments, at the cost of higher commit overhead. Real impact depends on replication mode, group commit, log flush policy, and the engine's parallel apply capabilities.

Do not split transactions solely to cut replication lag if doing so breaks business atomicity. Measure log bytes, commit latency, replica lag, and apply time before changing transaction boundaries.

## 13. Does Chunking Change Business Correctness?

Yes. This must be decided before optimizing.

Suppose an import updates 10,000 accounts. If you commit every 1,000 accounts, other transactions can observe the first 1,000 accounts updated while the remaining 9,000 are not.

If the business requires all accounts to transition together, chunked commits do not satisfy that requirement.

Several options exist:

- **One large transaction:** appropriate when all changes must be atomic and the workload fits within resource limits.
- **Independent chunks:** appropriate when each chunk is an independently committable business unit.
- **Stage then publish:** load and validate data into staging tables in chunks, then switch state/publish with a small atomic operation if schema and architecture support it.
- **Job status:** publish explicit progress and mark the job complete only after all chunks succeed.
- **Compensation:** if business permits separate chunk commits yet requires whole-job business undo on failure, design idempotent compensating actions with auditing.

Do not claim "smaller batches are always safer." Smaller batches can raise commit counts and introduce intermediate states prohibited by business rules.

## 14. Consistent Lock Ordering When Processing Multiple Rows

When a transaction updates multiple accounts or SKUs, process them in a consistent order, such as ascending primary key.

For instance, T1 updates account 10 then 20, while T2 updates account 20 then 10. Both transactions can form a wait cycle.

~~~text
T1: lock account 10 -> wait for account 20
T2: lock account 20 -> wait for account 10
~~~

Sorting the key list before running a batch lowers the risk of deadlocks from reversed ordering. When multiple tables are involved, standardize table order first and then key order within each table.

This does not eliminate all deadlocks. Triggers, foreign keys, indexes, and other write paths may acquire additional locks. Applications must still detect deadlocks and retry the full transaction in a new transaction when business rules permit.

## 15. How to Choose Batch Size and Commit Frequency

There is no single universal number for every system. Start with a modest setting, measure, and scale up under observation.

A practical workflow:

1. Pick a modest initial batch size, such as 100 or 200 rows.
2. Pick a transaction chunk larger than batch size, such as 500 or 1,000 rows, if business permits chunked commits.
3. Run with production-like data distribution and expected concurrency.
4. Increase batch size while watching throughput, CPU, memory, network, and executeBatch() duration.
5. Tune transaction size independently while watching lock waits, deadlocks, transaction duration, and log/undo/version pressure.
6. Scale down when p95/p99 latency, lock wait, replication lag, or rollback cost rises sharply.
7. Test failures and recovery between chunks—do not benchmark only the happy path.
8. Record the final configuration alongside database version, driver, schema, and workload.

Metrics to monitor:

| Metric | What It Shows |
|---|---|
| Rows/sec | Processing throughput |
| Batch execution latency | Cost per batch send/execution |
| Commit latency | Time waiting for commit completion |
| Transaction duration p50/p95/p99 | How long transactions stay open |
| Lock wait duration | Time spent waiting on locks |
| Deadlock count | Lock conflict frequency |
| Connection pool wait/usage | Connection holding pressure |
| WAL/redo/transaction log bytes | Log volume generated |
| Undo/version store or vacuum pressure | Old-version retention pressure |
| Replication lag | Delay applying changes on replicas |
| Rollback duration | Cost when a chunk fails |

Do not optimize rows/sec while ignoring tail latency. A large batch may raise average throughput while starving interactive requests. Pick the balance point according to SLAs and expected contention.

## 16. Adapting Batch Size to Operation Type

Different operations have different costs and lock footprints:

| Workload Type | Starting Guidance |
|---|---|
| Append-only INSERT, few indexes and triggers | Can try larger batches because contention on existing rows is low |
| Hot-row UPDATE | Smaller batches and short transactions to minimize lock hold time |
| Large-range DELETE | Chunk by key/index; monitor logs and lock escalation |
| INSERT with many foreign keys/unique indexes | Moderate batches; check constraint and duplicate overhead |
| Multi-table related updates | Chunk by business unit; enforce consistent lock ordering |
| Rerunnable data import | Combine chunked commits, checkpoints, and unique/idempotency keys |
| Payment or funds transfer | Keep business-atomic boundaries; do not split commits arbitrarily |

Batch size can also be constrained by payload size and memory. If each record contains large JSON or binary data, 200 records may outweigh 10,000 small records. Consider both row count and byte count.

## 17. Common Anti-Patterns

**Committing after every row even when rows belong to one business unit.** Creates partial states and high commit overhead.

**Letting one transaction span external tasks outside the database.** For example, calling HTTP, waiting for users, or processing files while holding locks. Complete preparation outside the transaction when safe, then open a short transaction for database operations.

**Treating executeBatch() as auto-commit.** Batch execution does not replace transaction boundaries.

**Increasing batch size endlessly to maximize throughput.** Drivers, packets, parameter limits, memory, and lock durations all have limits.

**Chunking without checkpoints.** After a crash, the job does not know which chunks committed and may duplicate or skip rows.

**Updating the checkpoint in a separate transaction.** Can mark progress before data actually commits or vice versa.

**Retrying an entire chunk when operations are not idempotent.** Can produce duplicates or deduct quantities twice. Use unique keys and atomic checkpoints.

**Holding connections while doing no database work.** Exhausts the pool even though the database is idle on statements.

**Measuring only average throughput.** Misses lock waits, commit latency, and p99 impact on interactive requests.

## 18. Implementation Checklist

- [ ] Distinguished batch size, transaction size, and commit frequency?
- [ ] Understood executeBatch() as batch execution, not auto-commit?
- [ ] Batch size fits driver, packet, parameter, and memory limits?
- [ ] Transaction size matches the business atomicity unit?
- [ ] Commit frequency balances commit cost and resource hold time?
- [ ] Non-database work moved before or after the transaction where appropriate?
- [ ] Additional tables, triggers, and constraints accounted for in the read/write set?
- [ ] Multiple rows processed in a consistent lock order?
- [ ] Chunked commits update checkpoints inside the same transaction?
- [ ] Chunk retries protected by idempotency or unique keys?
- [ ] Policy defined for partial success and BatchUpdateException errors?
- [ ] Unknown COMMIT outcomes on connection loss handled?
- [ ] Measured transaction duration, lock waits, commit latency, and replication lag?
- [ ] Tested under production-like concurrency?
- [ ] Documented business rationale if choosing one large transaction or chunked commits?

Batch size governs how statements are grouped to cut submission and execution overhead; transaction size governs atomic scope and how many resources may be held; commit frequency governs when locks are released and changes become durable per configuration. Larger batches can boost throughput, whereas larger transactions can increase resource hold time and rollback costs. Tune each dimension independently, preserve required business boundaries, and measure lock waits, commit latency, log pressure, and recoverability before finalizing deployment settings.
