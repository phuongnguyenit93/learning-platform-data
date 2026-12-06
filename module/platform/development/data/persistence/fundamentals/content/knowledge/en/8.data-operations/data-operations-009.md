# Bulk Operations and Batch Size Limits

A sync job imports 200,000 products. The simplest approach is looping over the list and issuing an `INSERT` per row. It works, yet takes several minutes, holds connections open for a long time, and generates excessive round trips between the application and database. Batching 5,000 statements at once spikes memory; a single bad record makes it hard to tell what was persisted. Putting the whole file in one transaction extends locks and WAL, and rolling back can take a very long time.

**Bulk/batch operations are not just about stuffing more SQL statements into a single call.** You must choose batch sizes, transaction boundaries, resource limits, error-handling strategies, and safe resume mechanics after retries that match the data and business contract.

This lesson belongs to the **Data Operations** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module teaches durable persistence in Java applications: choosing data models, schemas, queries, and indexes; transactions, isolation, concurrency control; persistence boundaries, connection-error handling, schema evolution, security, backups, and performance tuning. This lesson focuses on **writing, reading, and deleting many records efficiently while preserving correctness, recoverability, and bounded resources**.

After this lesson, you can:

- Distinguish **batch size**, **transaction chunk size**, and **total job size**.
- Use JDBC batching and understand execution outcomes, batch errors, update counts, and rollbacks.
- Configure Hibernate/JPA batching, flush/clear, and recognize write paths that do not actually batch.
- Account for parameter limits, payload sizes, memory, locks, WAL, replication, and timeouts.
- Choose dedicated bulk loaders, staging tables, or chunked processing for large datasets.
- Design retry/idempotency, checkpoints, quarantine, and telemetry so jobs can resume safely.

## 1. Why batch, and what are the real costs?

When writing row by row, an application typically executes:

```text
Java: bind row 1 -> execute -> wait
Java: bind row 2 -> execute -> wait
Java: bind row 3 -> execute -> wait
...
Database: parse/execute/ack per statement
```

Every call incurs fixed overhead: network round trip, protocol framing, parse/plan, transaction log sync, statement management, and data conversion. When batching statements:

```text
Java: bind row 1 -> addBatch
Java: bind row 2 -> addBatch
Java: bind row 3 -> addBatch
Java: executeBatch -> receive update counts
```

The application reduces round trips and leverages driver/database optimizations. However, batching does not eliminate these costs:

- The database still checks constraints, indexes, triggers, permissions, and transactions.
- Data still must be serialized, sent across the network, and written to logs/storage.
- Overly large batches inflate Java/driver memory, per-call execution time, and blast radius on failure.
- Overly long transactions hold locks too long, increase bloat/WAL, and impact replicas and other workloads.
- Statements with too many parameters can exceed engine/driver limits.
- Grouping statements does not automatically make operations idempotent or atomic across the entire job.

Batching fits repetitive operations that can execute in groups. When every record requires distinct logic, multi-source queries, or external side effects, you may need a pipeline with classification and orchestration rather than a single giant SQL batch.

## 2. Three sizes to keep separate

A common design mistake is calling every number "batch size."

| Concept | Meaning | Example |
| --- | --- | --- |
| **Batch size** | Number of statements/rows grouped into one batch submission | 200 rows per execute call |
| **Transaction chunk size** | Number of records committed/rolled back together in one transaction | 1,000 rows per transaction |
| **Job size** | Total number of records in the entire file or sync run | 200,000 rows |

For example, a 200,000-row job might use:

```text
Job size             = 200,000 rows
Transaction chunk   = 1,000 rows
JDBC batch size      = 200 rows

Each transaction:
  executeBatch 200 rows
  executeBatch 200 rows
  executeBatch 200 rows
  executeBatch 200 rows
  executeBatch 200 rows
  COMMIT 1,000 rows
```

Here, batch size is 200 while a transaction holds 1,000 rows. Five batches run inside one transaction. If the fourth batch fails and the transaction rolls back, all 1,000 rows of the current chunk roll back under the transaction contract; previously committed chunks remain intact.

### When does transaction size equal batch size?

- Setting them equal simplifies logic and limits the blast radius of a failure.
- Separating them reduces round trips while committing in larger groups.
- For sensitive data, keep transaction chunks small to bound lock and rollback durations.
- For jobs requiring all-or-nothing across an entire file, one large transaction is possible only if you accept its cost and limits, or prefer staging/swapping.

No single number fits all systems. Suitable values depend on driver, engine, schema/indexes, row width, network, concurrent workload, and recovery requirements.

## 3. Choose atomicity boundaries before choosing sizes

Identify **which business unit must succeed together**:

- One independent input row?
- One customer together with its addresses and external ID mappings?
- One invoice together with all its line items?
- A group of inventory and reservation updates?
- An entire import file published as a single snapshot version?

If rows are independent, commit in small chunks and continue after errors. If an invoice header must never diverge from its lines, commit them in the same transaction per invoice; never split chunks mid-aggregate if doing so leaves invalid state. If users must only see the whole file once validated, use **staging then publish** or an appropriate version/swap mechanism.

```mermaid
flowchart TD
    A["Receive job and assign jobId"] --> B["Read data as a stream"]
    B --> C["Validate + normalize each chunk"]
    C --> D["Write staging or transaction chunk"]
    D --> E{"Chunk valid and committed?"}
    E -->|No| F["Roll back chunk / quarantine / log error"]
    E -->|Yes| G["Save checkpoint and metrics"]
    G --> H{"More data?"}
    H -->|Yes| B
    H -->|No| I["Reconcile entire job"]
    I --> J{"Publish criteria met?"}
    J -->|No| K["Keep in staging, report error"]
    J -->|Yes| L["Publish data version"]
```

**Chunk commit** and **job publish** are distinct milestones. A chunk committed to staging is not necessarily visible to end users yet.

## 4. JDBC batching: grouping repeated statements

JDBC supports batching via `PreparedStatement.addBatch()` and `executeBatch()`. Prepared statements reuse SQL structure and bind typed parameters, avoiding SQL string concatenation.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.List;
import javax.sql.DataSource;

record ProductRow(String sku, String name, int quantity) {}

final class ProductBatchWriter {
    private final DataSource dataSource;

    ProductBatchWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    void insertBatch(List<ProductRow> rows) throws SQLException {
        String sql = """
                INSERT INTO product (sku, name, quantity)
                VALUES (?, ?, ?)
                """;

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try (PreparedStatement ps = connection.prepareStatement(sql)) {
                for (ProductRow row : rows) {
                    ps.setString(1, row.sku());
                    ps.setString(2, row.name());
                    ps.setInt(3, row.quantity());
                    ps.addBatch();
                }

                ps.executeBatch();
                connection.commit();
            } catch (SQLException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
```

This is a minimal example: the entire list becomes one batch and one transaction, so it does not fit unbounded lists. For large jobs, stream reads and writes in bounded chunks, capping byte and record counts without holding the entire file in RAM.

Important points:

- `addBatch()` queues one parameter set; it does not send or commit data yet.
- `executeBatch()` executes queued statements and returns an array of update counts per driver contract.
- `commit()` confirms the transaction; `executeBatch()` succeeding does not mean committed when auto-commit is off.
- `clearBatch()` clears queued commands after execution to prevent unintended accumulation.
- Re-bind **every parameter** for every row, especially nullable values; avoid accidentally carrying over the previous row's parameters.
- Use a single connection/transaction for statements that must be atomic together; never share one `Connection` concurrently across threads.

### Reading update counts

Elements of the returned update-count array mean:

| Value | Meaning |
| --- | --- |
| Non-negative integer | Number of rows affected by that statement, per driver |
| `Statement.SUCCESS_NO_INFO` (−2) | Command succeeded, affected row count unknown |
| `Statement.EXECUTE_FAILED` (−3) | Command failed within the batch when driver reports this code |

Never assume every driver reports exact `1` per command or supports batching for every SQL/parameter type. Read your driver documentation and test the exact version used.

## 5. Batch errors and BatchUpdateException

If a statement in a batch fails, the driver may throw `BatchUpdateException`. The update-counts array can reflect statements that ran before the failure, or include failure markers, depending on the driver and continuation behavior.

```java
import java.sql.BatchUpdateException;
import java.sql.SQLException;
import java.sql.Statement;

static void inspectBatchFailure(BatchUpdateException error) {
    int[] counts = error.getUpdateCounts();

    for (int i = 0; i < counts.length; i++) {
        int count = counts[i];
        if (count == Statement.EXECUTE_FAILED) {
            System.out.println("Command " + i + " failed");
        } else if (count == Statement.SUCCESS_NO_INFO) {
            System.out.println("Command " + i + " succeeded; count unknown");
        } else {
            System.out.println("Command " + i + " affected " + count);
        }
    }

    for (SQLException next = error.getNextException();
         next != null;
         next = next.getNextException()) {
        System.out.println("Batch detail: " + next.getSQLState());
    }
}
```

**Never treat update counts as proof those rows committed.** Inside an explicit transaction, if a chunk must be all-or-nothing and a batch fails, you normally roll back the entire transaction chunk. Some drivers stop at the failing statement while others continue remaining items; exact behavior depends on driver and database.

| Policy | Behavior | Suitable when |
| --- | --- | --- |
| **Atomic chunk** | One bad row rolls back the chunk transaction | Rows are related or require group consistency |
| **Per-row quarantine** | Record bad rows, proceed with valid independent rows | Import files allow skipping invalid rows per contract |
| **Atomic job** | Whole job succeeds or publishes no changes | Snapshot/catalog replacements requiring total consistency |
| **Staging + publish** | Write per chunk, publish only after full reconciliation | Large files needing retries without exposing partial state |

To skip one failing row while keeping other rows in the same transaction, consider savepoints or smaller batches. Not all engines/drivers handle batch + savepoints identically; test against your real target.

Never catch all failures as "skip row." Unique errors may be business conflicts; FK errors may mean missing parent data; connection or disk-full errors are infrastructure failures requiring stopping or retrying the job. Classify via SQLSTATE/constraint/error codes and record failure causes.

## 6. JDBC: independent batch size and transaction chunk size

The following code demonstrates a bounded chunk. Each transaction commits up to the caller-supplied chunk size; inside the transaction, `executeBatch` is called every `batchSize`.

```java
import java.sql.BatchUpdateException;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.List;
import javax.sql.DataSource;

final class ChunkedProductImporter {
    private final DataSource dataSource;

    ChunkedProductImporter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    void importChunk(List<ProductRow> chunk, int batchSize)
            throws SQLException {
        if (batchSize <= 0) {
            throw new IllegalArgumentException("batchSize must be positive");
        }
        if (chunk.isEmpty()) {
            return;
        }

        String sql = """
                INSERT INTO product (sku, name, quantity)
                VALUES (?, ?, ?)
                """;

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try (PreparedStatement ps = connection.prepareStatement(sql)) {
                int pending = 0;

                for (ProductRow row : chunk) {
                    ps.setString(1, row.sku());
                    ps.setString(2, row.name());
                    ps.setInt(3, row.quantity());
                    ps.addBatch();
                    pending++;

                    if (pending == batchSize) {
                        ps.executeBatch();
                        ps.clearBatch();
                        pending = 0;
                    }
                }

                if (pending > 0) {
                    ps.executeBatch();
                    ps.clearBatch();
                }

                connection.commit();
            } catch (BatchUpdateException batchFailure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    batchFailure.addSuppressed(rollbackFailure);
                }
                throw batchFailure;
            } catch (SQLException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
```

Here, `chunk` is the transaction chunk; `batchSize` only controls how many commands are sent per execute. The caller must stream the file, split into bounded chunks, and save a checkpoint after each successful commit.

If chunk 8 fails, chunks 1–7 may already be committed. The job needs a **job ID, stable data source, and resume/idempotency rules** so restarting does not create duplicates. The snippet above omits checkpointing and deduplication; it illustrates only the single-chunk transaction.

### Unknown commit outcome

If the connection drops while sending `COMMIT`, the server may have committed while the response never reached Java. The result is an **unknown commit outcome**. Never blindly retry a chunk unless the operation is idempotent. Query status in the authoritative database by source key or batch ID before deciding how to proceed.

## 7. Batch size limits: not just row counts

A batch can fail even with modest row counts if rows carry large payloads or statements have many parameters.

### Parameter and statement-size limits

If each row binds `c` columns and a multi-row statement has `n` rows, it requires around `n × c` parameters. For instance, 400 rows × 12 columns = 4,800 parameters.

Each engine/driver has its own limits on:

- Bound parameters per statement or protocol message.
- SQL text length and packet size.
- Request/response, frame, or message size.
- Elements inside `IN (...)`.
- Single row width, LOB column size, and total payload.
- Statements queued client-side in a batch.

There is no universal threshold across all databases. Limits vary by engine, version, driver, and configuration. Check your target documentation and verify with integration tests.

### JDBC batching and multi-row INSERT are not the same

JDBC batching submits multiple executions of one prepared statement. A multi-row insert builds one SQL statement with multiple `VALUES` tuples:

```sql
INSERT INTO product (sku, name, quantity)
VALUES
    (?, ?, ?),
    (?, ?, ?),
    (?, ?, ?);
```

They differ in overhead, parameter limits, and generated-key behavior. Some drivers rewrite JDBC batches into multi-row inserts or protocol pipelines, depending on driver settings.

### Byte-based limits

Suppose each row has a few short columns, an 8 KiB description, and a 32 KiB JSON document. A 500-row batch produces tens of MiB before protocol, driver, and Java object overhead. Limiting by **row count** alone is not enough; enforce byte limits, field length limits, and record count limits together.

| Limit | Purpose |
| --- | --- |
| Max bytes per file | Keep input payloads within budget |
| Max bytes per record | Block single oversized rows |
| Max records per chunk | Bound object counts and work per unit |
| Max bytes per chunk | Bound memory and actual wire payload |
| Max bind parameters per statement | Stay under driver/engine parameter caps |
| Max duration per transaction | Reduce locks, timeouts, and slow rollbacks |
| Max concurrent chunks/jobs | Apply backpressure for database and connection pool |

## 8. Streamed reading and backpressure

Never load a 5 GB file into `List<ProductRow>` before writing. A sound pipeline:

1. Reads one record at a time from the file/stream.
2. Validates format, byte size, encoding, and schema.
3. Normalizes and maps to a domain row.
4. Buffers until reaching either the record limit or byte limit.
5. Submits the chunk and awaits commit/acknowledgment.
6. Writes a checkpoint before reading more records.

```mermaid
flowchart LR
    A["File / Stream"] --> B["Byte-bounded parser"]
    B --> C["Validation + mapping"]
    C --> D["Bounded buffer"]
    D --> E["Batch writer"]
    E --> F[("Database")]
    E --> G["Checkpoint / metrics"]
    G --> B
```

**Backpressure** means reading/parsing cannot outrun the database's ability to write and commit over time. If using a queue between producer and consumer, bound the queue; an unbounded queue simply moves overload from the database onto the JVM heap.

When the buffer fills, the producer must block, slow down, or apply a stop policy. With parallel writers, cap total concurrent chunks to avoid exhausting connection pools, spiking lock contention, or creating WAL bursts.

### Byte size under text encoding

`String.length()` is not the UTF-8 byte count. When bounding wire payloads by bytes, measure under the actual encoding or count bytes directly while streaming. Also account for JSON/CSV serialization, escaping, headers, and metadata; Java objects in heap consume even more memory than raw bytes on disk.

## 9. Hibernate/JPA: batching does not happen automatically just from calling saveAll

An ORM uses a persistence context to track entities and dirty state. Loading hundreds of thousands of entities without flushing/clearing keeps huge numbers of objects, snapshots, and metadata on the heap.

### Configuring JDBC batching

Example Hibernate configuration:

```properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
hibernate.order_updates=true
hibernate.jdbc.batch_versioned_data=true
```

- `hibernate.jdbc.batch_size`: maximum DML statements grouped per batch, depending on Hibernate version/driver.
- `hibernate.order_inserts`: groups inserts to improve statement batching opportunities.
- `hibernate.order_updates`: orders updates; can alter lock ordering/deadlock risk, so benchmark carefully.
- `hibernate.jdbc.batch_versioned_data`: controls batching versioned DML; verify driver update-count reporting.

These properties are illustrative; verify exact property names, defaults, and behavior for your Hibernate version.

**`@BatchSize` is not JDBC DML batching.** That annotation normally tunes batch fetching of lazy associations/proxies, not insert/update batching. Spring Data's `saveAll()` typically iterates entities and calls persist/merge; actual SQL batching depends on provider, ID generator, configuration, and transactions. Check SQL logs/metrics instead of guessing from method names.

### flush() and clear() to bound the persistence context

```java
import jakarta.persistence.EntityManager;
import java.util.List;

final class JpaProductImporter {
    private static final int FLUSH_INTERVAL = 50;

    void persistProducts(EntityManager entityManager, List<Product> products) {
        int count = 0;
        for (Product product : products) {
            entityManager.persist(product);
            count++;

            if (count % FLUSH_INTERVAL == 0) {
                entityManager.flush();
                entityManager.clear();
            }
        }

        entityManager.flush();
        entityManager.clear();
    }
}
```

`flush()` pushes pending changes from the persistence context to the database within the active transaction; it **does not commit**. `clear()` detaches entities from the persistence context, freeing memory while detaching in-memory references. Watch out for lazy loading, unflushed associations, cascades, and code that expects entities to remain managed after `clear()`.

This example assumes the caller opened a transaction and passed a bounded list. For very large inputs, stream the source in chunks rather than materializing a whole list.

### IDENTITY can inhibit batching

Some ID strategies require fetching the key immediately after each insert. In Hibernate, `GenerationType.IDENTITY` commonly disables insert batching in many versions/configurations because the provider must execute each insert immediately to obtain the generated key. Sequence-based generators or application-assigned IDs enable far better batching. Check your provider/version and inspect SQL logs.

### Bulk JPQL updates differ from entity-by-entity updates

A bulk update:

```sql
UPDATE Product p
SET p.active = false
WHERE p.lastSeenAt < :cutoff
```

updates many rows directly in the database without loading entities. However, bulk JPQL/SQL usually **bypasses** dirty checking, entity lifecycle callbacks, and may skip automatic version increments. Entities already in the persistence context become stale; clear/refresh them and manage optimistic locking/audits explicitly.

Bulk operations run faster, which does not mean they share identical semantics with mutating entities one by one.

## 10. Dedicated bulk loaders and staging tables

When loading hundreds of thousands or millions of rows, JDBC batching may not be the fastest option. Databases often provide specialized bulk-loading tools:

| DBMS | Common mechanism | Notes |
| --- | --- | --- |
| PostgreSQL | `COPY FROM STDIN` / binary COPY | Use appropriate driver API; check encoding, formatting, transactions, and privileges |
| MySQL | `LOAD DATA [LOCAL] INFILE` | Watch file permissions, local-infile settings, delimiters/escaping, and security |
| SQL Server | `BULK INSERT`, `bcp`, bulk copy API | Check recovery model, constraints/triggers, batching, and privileges |
| Oracle | SQL*Loader / direct path load | Configure direct path, indexes/constraints, and recovery per docs |

These are engine-specific mechanisms, not portable APIs. Verify whether triggers, constraints, generated values, WAL logging, and transaction semantics match your needs.

### Staging decouples ingestion from publication

A common workflow:

1. Load file into a staging table tagged with `job_id` and `source_row_number`.
2. Validate schema, duplicates, foreign keys, business invariants, and totals.
3. Write bad rows to a quarantine/error report table.
4. Move valid rows to target tables via set-based SQL.
5. Reconcile row counts, sums, keys, and manifest.
6. Publish the version or mark the job completed.

Staging table example:

```sql
CREATE TABLE product_import_stage (
    job_id UUID NOT NULL,
    source_row_number BIGINT NOT NULL,
    sku TEXT NOT NULL,
    name TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    row_status TEXT NOT NULL DEFAULT 'PENDING',
    error_code TEXT,
    PRIMARY KEY (job_id, source_row_number)
);
```

The composite key `(job_id, source_row_number)` ensures retrying the same file does not create duplicate staging entries per row if loading is idempotent. `job_id` must stay fixed across retries of the same import; generating a fresh `job_id` on each retry disables deduplication across attempts.

### Decoupling publish from chunk commits

When readers must see only complete datasets, store a `dataset_version` or `job_id` and swap an active-version pointer only after the full job passes validation. Readers query the active version; committed staging chunks stay invisible before publication.

Account for indexes, storage for two versions, retention of older versions, and how to roll back a publish.

## 11. Retries, idempotency, and checkpoints

Long jobs can stop partway due to deploys, timeouts, network blips, or database errors. Safe resuming requires knowing **how far processing got** and **whether retries create duplicates**.

Commonly needed components:

- `job_id`: identifies one logical import run.
- `source_id` or unique source-row key: identifies which rows were processed.
- `source_version` / checksum / manifest: proves a retry reads the same source data.
- `chunk_number` or checkpoint: tracks the committed position, not merely read position.
- Unique constraints / upserts: prevent duplicate writes at the store.
- Job states: `RECEIVED`, `PROCESSING`, `FAILED`, `READY_TO_PUBLISH`, `PUBLISHED`.
- Per-row/chunk outcomes: succeeded, retryable error, or data error needing correction.

**Write the checkpoint after the chunk commits**, or inside the same transaction if hosted in the same database so atomicity covers both. Recording a checkpoint before data commits risks skipping uncommitted data; committing data before saving the checkpoint risks replaying that chunk on restart, which idempotency must make safe.

Never use file line numbers as a universal unique key if the source can reorder rows. If a retry uses a byte-different file, line 100 could be a completely different record. Prefer stable source keys, batch manifests/checksums, and versions. When a source lacks stable keys, define whether retries require the exact byte-identical file or business-content deduplication.

### Ambiguous commit outcomes

If connectivity drops during `COMMIT`, never conclude from the exception that the chunk did not persist. Before retrying:

1. Query `job_id` + `chunk_id`/source keys in the authoritative database.
2. Reconcile row counts or chunk status.
3. If already committed, advance the checkpoint/reconcile.
4. If not committed, re-run the chunk per policy.
5. If indeterminate, hold the job for reconciliation rather than duplicating data.

For operations that add/subtract balances or stock, additive upserts are not naturally idempotent. Use command identifiers or versions.

## 12. Preserving relationships and ordering inside batches

Many datasets require ordered writes:

- Parent tables before child tables to satisfy foreign keys.
- Invoice lines together with their header in one transaction chunk.
- Deleting children before parents when constraints require it.
- Preventing two workers from modifying the same aggregate uncontrollably.
- Ordering updates on shared resources consistently to reduce deadlocks.

When batching across multiple aggregates, sort consistently if helpful for lock ordering, while never scrambling meaningful business event or line ordering. Hibernate's `order_updates` improves statement grouping but can alter SQL order; check lock and trigger implications.

When running parallel workers, partition work by a **stable key** (e.g., `tenant_id` or `customer_id`) so writes for the same aggregate go to one worker, or use DB locks/versions. Sharding randomly by row index lets multiple workers contend on the same entity.

## 13. Transaction chunks and operational impact

Overly large transaction chunks can:

- Hold row/table locks too long and block interactive requests.
- Spike WAL/redo/undo, disk I/O, and replication lag.
- Cause slow rollbacks on failure.
- Hold snapshots open long, hindering MVCC/vacuum cleanup depending on engine.
- Hit transaction timeouts or connection limits.
- Make pinpointing bad rows and recovering jobs harder.

Overly small chunks can:

- Multiply commit counts and round trips.
- Create heavy transaction/log flush overhead.
- Lower throughput from repeated fixed per-commit costs.
- Generate excessive checkpoint/metadata writes.

**The goal is balancing throughput against rollback blast radius, latency, locking, and resumability.** Never choose chunk sizes from single-user benchmarks alone when production runs concurrent interactive workloads.

### Starting points for benchmarking

| Parameter | Illustrative range | What to watch |
| --- | --- | --- |
| JDBC batch size | 100–250 commands | `executeBatch` duration, wire payload, driver memory |
| Transaction chunk | 500–2,000 rows | Commit latency, lock duration, rollback time |
| Reader buffer | Byte cap or a few small chunks | Heap, GC, parse throughput |
| Concurrent writers | 1–4 workers initially | Pool wait, lock wait, deadlocks, DB CPU |
| Max job duration | Per real SLA | Timeouts, checkpoint age, retry counts |

These are only starting points for benchmarking. Large LOB rows may require batches of 5–20 rows; narrow tables with tuned drivers may take more. Adjust from measurements under production-like concurrency.

## 14. Benchmarking and choosing batch sizes empirically

Measure at least:

- Records/second and bytes/second.
- Parse/validate, bind, `executeBatch`, commit, and total chunk times.
- P50/P95/P99 commit/chunk latency.
- Batch counts, chunk counts, average/max sizes, and error counts.
- Heap usage, allocation rate, GC pauses, and queue depth.
- Connection pool wait, active connections, lock waits, and deadlocks.
- DB CPU, I/O, WAL/redo rate, replication lag, and index growth.
- Retry counts, checkpoint age, and end-to-end job completion time.

A helpful experiment compares configurations under identical conditions:

```text
Run A: batch 50,  tx chunk 500
Run B: batch 100, tx chunk 500
Run C: batch 200, tx chunk 1,000
Run D: batch 500, tx chunk 1,000

For each run:
  same dataset and schema
  same concurrent workload
  measure throughput + tail latency
  measure memory + lock + WAL
  verify row counts and business invariants
```

If throughput rises while interactive API P99 degrades badly, replication lag breaches SLAs, or rollbacks take minutes, that configuration is unsuitable. Benchmarks must verify **correctness** alongside speed; a faster job that drops or duplicates rows is a failure.

## 15. Bulk reads also require bounds

Batching is not only for writes. Reading every record at once can exhaust heap or hold cursors/transactions open too long.

Common techniques:

- **Keyset pagination:** fetch rows with keys after the last seen marker, `ORDER BY` a stable key; works well under concurrent changes and avoids deep offsets.
- **JDBC fetch size / cursors:** drivers can stream rows incrementally; configuration and transaction rules depend on driver/engine.
- **DTO projections:** select only needed columns, avoiding heavy entities/LOBs.
- **Key or time partitioning:** split scans along stable boundaries.
- **Concurrency limits:** never open numerous long cursors/transactions without bounding resources.

Keyset pagination example:

```sql
SELECT customer_id, display_name
FROM customer
WHERE tenant_id = :tenant_id
  AND customer_id > :last_seen_id
ORDER BY customer_id
LIMIT :page_size;
```

`customer_id` must provide a stable total order suitable for paging. If rows can be inserted or deleted during the run, define snapshot/watermark semantics and how newly arriving records are handled. Deep offsets force scanning/skipping many rows and risk skipping or duplicating rows under unstable ordering.

**Fetch size is not transaction chunk size.** Fetch size controls how the driver pulls rows from the server (when supported), whereas transactions define commit/rollback scope.

## 16. Common pitfalls in bulk operations

| Pitfall | Consequence | Control |
| --- | --- | --- |
| Overly large batches | High heap, timeouts, oversized payloads | Cap by records and bytes; benchmark |
| Single transaction for the whole job | Long locks, huge rollbacks, hard to resume | Chunk or use staging/publish |
| Confusing `executeBatch` with `commit` | Reports success before transaction confirms | Checkpoint/publish only after commit |
| Mishandling `BatchUpdateException` | Partial data, unclear failing row | Inspect update counts, roll back or quarantine |
| Non-idempotent chunk retries | Duplicates or double-counted deltas | Stable keys, unique constraints, reconciliation |
| Assuming `saveAll` batches | May still emit N separate statements | Inspect SQL logs/metrics and provider config |
| Omitting `flush`/`clear` in ORM | Unbounded persistence context growth | Flush/clear at intervals; bound transaction chunks |
| Bulk JPQL skipping entity lifecycle | Stale cache/entities, missed audits/versions | Clear/refresh; handle audits/versions explicitly |
| Generated keys blocking batching | Provider falls back to row-by-row inserts | Check generator/driver; use sequences or app IDs if suited |
| Splitting chunks mid-aggregate | Header/detail or parent/child mismatch | Align chunks to aggregates/business keys |
| Unbounded worker concurrency | Pool exhaustion, lock contention, DB overload | Bounded workers and backpressure |
| Writing checkpoint out of order | Skipped rows or duplicate work | Tie checkpoints to commits and idempotency |
| Oversized `IN` clauses | Exceeds bind/SQL limits | Chunk lists, use arrays/temp tables/staging |
| Uncontrolled bulk deletes | Cascading/trigger/WAL spikes, long locks | Delete in chunks, archive/partition, dry run |

## 17. Testing batches and acceptance criteria

Batch writers must be tested for **counts, contents, atomicity, and resumability**, not just that a method exits without throwing.

| Test case | Setup | Expected outcome |
| --- | --- | --- |
| Small valid batch | Insert 1–10 rows | Exact row counts and values |
| Multiple batches in one chunk | Chunk larger than batch size | Total matches, trailing batch flushed |
| Partial final batch | Row count not divisible by batch size | Remainder still executes and commits |
| Mid-batch error | One row violates unique/FK | Matches policy: chunk rolls back or row quarantined |
| Failure after several chunks | Chunk 3 fails after chunks 1–2 commit | Resume does not duplicate committed chunks |
| Timeout at commit | Drop connection during COMMIT | No blind retry; reconciles via job/chunk ID |
| Byte limit | Huge single row or oversized chunk | Rejected/split before OOM |
| Parameter limit | Batch/multi-row with many bind params | Split cleanly within engine/driver limits |
| FK / ordering dependency | Child arrives before parent | Ordering or staging handles properly |
| Concurrent jobs | Two jobs upsert same source key | Unique/version guards prevent lost updates |
| ORM memory | Large import with flush/clear | Stable heap, accurate DB state |
| Bulk JPQL | Bulk update with managed entities present | Persistence context cleared/refreshed |
| Staging publish | Job fails before publish | End users never observe half-loaded data |
| Data reconciliation | Verify counts, sums, keys, manifest | Matches source accurately |

### Measuring both correctness and recoverability

Suppose a manifest has 50,000 source rows: 49,970 valid and 30 quarantined per policy. Acceptance must prove:

- All 49,970 valid rows were persisted/published exactly once.
- All 30 bad rows have traceable source line numbers and error codes.
- Total input = succeeded + quarantined + unprocessed.
- Totals for amounts, quantities, and foreign keys obey business rules.
- Retrying the same job does not duplicate results.
- Checkpoints reflect committed work only, never merely buffered/uncommitted work.
- Stopping and resuming never exposes invalid partial state.

## 18. Applied exercises

**Exercise 1 — distinguishing sizes.** A job has 120,000 rows, JDBC batch size 200, and transaction chunk 1,000. How many `executeBatch` calls and how many transactions occur if every chunk has 1,000 rows?

*Hint:* 5 `executeBatch` calls per transaction; 120 transactions, 600 `executeBatch` calls total.

**Exercise 2 — mid-batch failure.** `executeBatch` throws `BatchUpdateException` after several commands ran. Why are update counts not proof those rows committed? If chunks must be all-or-nothing, how do you handle it?

*Hint:* Update counts reflect driver execution, not commit. Roll back the chunk transaction and advance checkpoints only after commit.

**Exercise 3 — parameter limits.** A multi-row insert binds 16 columns per row. If an engine's assumed limit is 4,000 parameters per statement, what is the row limit from parameters alone? Why must byte size still be checked?

*Hint:* 250 rows by parameter count; payload size and overhead can hit wire/memory limits sooner.

**Exercise 4 — retries.** A job committed chunks 1–4 and lost connectivity committing chunk 5. Why can't you just read the local checkpoint and re-run chunk 5? What metadata is needed to reconcile?

*Hint:* Commit outcome is uncertain; you need job ID, chunk/source keys, committed DB state, and unique/idempotency rules to verify.

**Exercise 5 — Hibernate.** An importer uses `saveAll` on 100,000 entities and heap grows continuously. Which settings/mechanisms should you inspect?

*Hint:* Actual JDBC batching, `hibernate.jdbc.batch_size`, ID generator, `flush`/`clear`, transaction chunking, and whether the full list/entities stay referenced.

**Exercise 6 — staging.** How can data be committed chunk by chunk without yet being visible to end users? Describe using `job_id` or `dataset_version` for atomic publication.

*Hint:* Chunks commit to staging; only flip the active version/pointer after full job reconciliation passes.

**Controlled lab:** Create a product table in test PostgreSQL. Write a JDBC importer streaming CSV with both byte and record caps, using transaction chunks of 1,000 and JDBC batches of 200. Intentionally place a duplicate SKU in a middle chunk, kill the job near a commit boundary, and rerun with the same `job_id`. Reconcile succeeded rows, errors/quarantine, checkpoints, duplicates, commit durations, heap usage, and retry counts. Then compare against Hibernate batching with `flush`/`clear`.

Your report must state **batch size, transaction size, job size, atomicity boundaries, byte/parameter caps, error policy, idempotency, performance measurements, and reconciliation evidence**.

## Takeaways

**Batch size controls commands per submission; transaction chunk size defines commit/rollback scope; job size is total work.** They relate yet do not substitute for one another. JDBC batching, Hibernate batching, and native bulk loaders have different limits and semantics; `executeBatch` or `flush` is not `commit`. Sound designs stream input, cap records/bytes/parameters/concurrency, align chunks to aggregates and atomicity rules, handle `BatchUpdateException`, enforce retries/idempotency/checkpoints, and publish only after reconciliation. Pick sizes by measuring real throughput, latency, memory, locks, and WAL, and prove stop/restart never drops or duplicates data.
