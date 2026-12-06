# Importing Batch Data with Batching, Flush, Clear, and Restartability

An import job may have to write hundreds of thousands or millions of records into a database. If each entity is persisted and committed individually, the application generates excessive round-trips, transaction overhead, and pressure on the connection pool. If all entities are held in one persistence context until the end of the job, heap usage can climb continuously and Hibernate must track huge amounts of managed state.

To handle this workload, four mechanisms must work together properly:

- **JDBC batching** groups compatible INSERT/UPDATE/DELETE statements into a batch to reduce statement round-trips to the database.
- **Chunking** splits the input into finite groups, such as 500 or 1,000 records per chunk.
- **`flush()`** tells Hibernate to synchronize pending changes in the persistence context to JDBC.
- **`clear()`** detaches entities from the persistence context to reduce memory and dirty-checking overhead.

A resilient job also needs **transaction boundaries, checkpoints, idempotency, and a retry policy**. Batching speeds up writes; it does not by itself guarantee the job can safely restart when a process dies mid-run.

This lesson belongs to the **Integrated Practice** chapter of Data Persistence Relational Access ORM Hibernate. We will design an operational import pipeline: reading data, validating, writing in chunks, flushing/clearing, committing, saving progress, handling errors, and resuming from a checkpoint.

---

## 1. Four concepts to keep distinct

| Mechanism | Solves | Does not automatically solve |
| --- | --- | --- |
| JDBC batching | Reduces round-trips when statements can be grouped | Does not reduce entities to hydrate; does not split transactions |
| Chunking | Bounds the number of records processed per unit of work | Does not automatically enable JDBC batching |
| `flush()` | Sends pending ORM changes down to JDBC/database in the current transaction | Does not commit the transaction; does not free the persistence context |
| `clear()` | Detaches all managed entities from the persistence context | Does not commit, delete DB data, or close the transaction |
| Checkpoint | Records completed progress for restart | Does not automatically make a chunk idempotent |
| Idempotency | Allows reprocessing the same input without corrupting data | Does not determine the restart point by itself |

Example:

~~~java
for (int i = 0; i < records.size(); i++) {
    entityManager.persist(map(records.get(i)));

    if ((i + 1) % 500 == 0) {
        entityManager.flush();
        entityManager.clear();
    }
}
~~~

The snippet above bounds the number of managed entities kept in the persistence context. However, without Hibernate/JDBC batching configured, 500 `persist` calls can still emit 500 individual INSERT executions. If the method only commits at the end, all records still sit inside one long transaction.

A complete pipeline must decide separately:

1. JDBC batch size.
2. Chunk size for memory and transactions.
3. When to flush/clear.
4. Transaction commit boundaries.
5. Where checkpoints are updated.
6. On error, whether a chunk rolls back or writes partially.
7. On restart, how already-processed records are identified.

## 2. Distinguishing JDBC batch size and chunk size

These two numbers are often set identically in simple examples, yet they carry different meanings.

### 2.1. JDBC batch size

JDBC batch size is the number of parameter sets/statements grouped before the driver sends a batch execution. For example, Hibernate batch size 50 means Hibernate can group up to roughly 50 compatible statements before executing the batch; exact behavior depends on SQL shape, driver, and flush operations.

### 2.2. Chunk size

Chunk size is the number of input records processed within a single transaction/chunk. For example, chunk size 1,000 means the job reads, validates, writes, and commits up to 1,000 records per unit of work.

One chunk of 1,000 records can be sent across 20 JDBC batches if the batch size is 50.

\[
\text{Batches per chunk} \approx
\left\lceil\frac{\text{Chunk size}}{\text{JDBC batch size}}\right\rceil
\]

This formula is an approximation. If entities produce different SQL shapes, Hibernate may split them into multiple batch groups; interleaving inserts across entity types also affects the actual batch count.

### 2.3. Example

| Parameter | Value |
| --- | ---: |
| Total input | 100,000 records |
| Chunk size | 1,000 records |
| JDBC batch size | 50 statements |
| Expected chunks | 100 |
| Approximate batches per chunk for one SQL shape | 20 |
| Approximate total JDBC batch executions | 2,000 |

There is no single optimal pair of numbers for every system. Large batch sizes can cut round-trips while increasing driver memory, lock hold time, and hitting parameter limits. Large chunk sizes reduce commit count while increasing transaction duration, rollback cost, and memory.

## 3. Architecture of a restartable import pipeline

A typical pipeline:

~~~mermaid
flowchart TD
    A["Input source"] --> B["Read next chunk"]
    B --> C["Validate + normalize"]
    C --> D["Map to entities"]
    D --> E["Persist / update"]
    E --> F["flush()"]
    F --> G["Commit chunk transaction"]
    G --> H["Save committed checkpoint"]
    H --> I{"More input?"}
    I -->|Yes| B
    I -->|No| J["Mark job completed"]
    C -->|Invalid record| X["Reject/quarantine policy"]
    E -->|Transient failure| R["Rollback chunk + retry"]
    R --> B
~~~

Each step needs clear semantics:

- Input must have a stable order or record-identifying key.
- A chunk must have a well-defined transaction boundary.
- Checkpoints must reflect only committed work.
- Retries must handle the case where commit succeeded but the worker died before saving the checkpoint.
- Invalid records need a policy: fail the whole chunk, reject individual records, or quarantine.
- Jobs need distinct `RUNNING`, `COMPLETED`, `FAILED`, and `RESTARTABLE` states.

## 4. Configuring Hibernate JDBC batching

With Hibernate, a common configuration is:

~~~properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
hibernate.order_updates=true
hibernate.jdbc.batch_versioned_data=true
~~~

In Spring Boot, settings are usually placed under the Hibernate prefix:

~~~properties
spring.jpa.properties.hibernate.jdbc.batch_size=50
spring.jpa.properties.hibernate.order_inserts=true
spring.jpa.properties.hibernate.order_updates=true
spring.jpa.properties.hibernate.jdbc.batch_versioned_data=true
~~~

Meaning:

| Property | Effect |
| --- | --- |
| `jdbc.batch_size` | Target batch size for JDBC statements |
| `order_inserts` | Sorts INSERTs by entity type/SQL shape to improve batch grouping |
| `order_updates` | Sorts UPDATEs for batching and can reduce deadlocks in some workloads |
| `jdbc.batch_versioned_data` | Allows batching versioned statements when driver row-count semantics are compatible |

Property names and behavior must be verified against the Hibernate version in use. The Spring Boot BOM manages the Hibernate version; do not copy settings from old blog posts without checking your current provider.

### 4.1. Start with a moderate batch size

Values such as 25, 50, or 100 are common starting benchmark points, not universal optimal defaults. Test on your real database, driver, and network.

Too large a batch size can increase driver memory, prolong statement execution, extend lock duration, exceed parameter/packet limits, make batch failures harder to pinpoint to a specific record, and fail to improve throughput if the DB is already saturated.

### 4.2. Ordering has trade-offs

`hibernate.order_inserts=true` and `hibernate.order_updates=true` increase the chance statements of the same type get grouped into batches. Hibernate has to sort action queues before execution, adding slight CPU/memory overhead and altering SQL order.

Do not rely on accidental INSERT/UPDATE order to enforce business ordering or trigger behavior. If order has meaning, express it via data, constraints, or transaction semantics.

### 4.3. Batching versioned data

Entities with `@Version` usually require checking affected row counts to detect optimistic locking conflicts. Some JDBC drivers can return row counts incompatible with batched optimistic locking expectations. Enable `hibernate.jdbc.batch_versioned_data` based on driver behavior/version and integration tests, not blindly.

## 5. Identifier generation can disable batching

One of the most common reasons INSERT batching fails to engage is the ID generation strategy.

### 5.1. IDENTITY

~~~java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
~~~

With IDENTITY, the database generates the ID at INSERT time. Hibernate typically has to execute the INSERT immediately to retrieve the generated key, so standard INSERT batching may be disabled or restricted depending on provider/version/driver.

If bulk imports require high throughput, evaluate sequence-based identifiers when the database supports them.

### 5.2. SEQUENCE

~~~java
@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "order_seq"
)
@SequenceGenerator(
    name = "order_seq",
    sequenceName = "purchase_order_seq",
    allocationSize = 50
)
private Long id;
~~~

Sequences allow retrieving identifiers before INSERT. Hibernate can then group subsequent INSERTs into JDBC batches.

Ensure the sequence exists with proper permissions, the mapping's allocation size matches the database sequence, schema migrations align, dialect support is verified, and ID gaps on rollback/restart are acceptable.

ID gaps are normal with sequence allocation; do not treat sequential IDs as a gapless business sequence if the domain forbids gaps.

### 5.3. UUID

UUIDs can be generated application-side before INSERT, avoiding round-trips to fetch generated IDs. However, random UUIDs can yield worse index locality than sequential key strategies; UUID storage type/ordering depends on the database. Benchmark both insert throughput and index size.

### 5.4. Decision table

| ID strategy | Can batch INSERTs? | Notes |
| --- | --- | --- |
| IDENTITY | Often restricted/disabled for Hibernate insert batching | Needs generated key immediately |
| SEQUENCE | Usually suitable | Sequence allocation and preallocation |
| Application-assigned ID | Suitable | Ensure uniqueness and retry stability |
| UUID generated in application | Suitable | Index/storage trade-off |
| TABLE generator | Can incur lock contention overhead | Generator table can become a bottleneck |

If batching is ineffective despite configuration, check the identifier strategy before increasing batch size.

## 6. Entity mapping for import

Example product data imported from a partner file:

~~~java
@Entity
@Table(
    name = "catalog_items",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_catalog_source_key",
        columnNames = {"source_system", "source_key"}
    )
)
public class CatalogItem {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "catalog_item_seq"
    )
    @SequenceGenerator(
        name = "catalog_item_seq",
        sequenceName = "catalog_item_seq",
        allocationSize = 50
    )
    private Long id;

    @Column(name = "source_system", nullable = false, length = 40)
    private String sourceSystem;

    @Column(name = "source_key", nullable = false, length = 120)
    private String sourceKey;

    @Column(nullable = false, length = 240)
    private String name;

    @Column(nullable = false, precision = 19, scale = 4)
    private BigDecimal price;

    @Version
    private long version;

    protected CatalogItem() {}

    public CatalogItem(
            String sourceSystem,
            String sourceKey,
            String name,
            BigDecimal price) {
        this.sourceSystem = sourceSystem;
        this.sourceKey = sourceKey;
        this.name = name;
        this.price = price;
    }
}
~~~

A source-scoped unique key is the foundation for idempotency: the same partner record must not create multiple catalog items when the job reruns.

### 6.1. Creating stable business keys

Do not use line numbers in a file as unique keys if files can be reordered. Prefer source system, external record ID, version or event ID when the source sends updates, and an import batch ID when business rules require tracking each import run.

Business keys must maintain stable semantics across restarts and redeliveries.

### 6.2. Validate before persisting

Do not wait for the database to throw errors on every bad input. Validate formats, required fields, lengths, decimal scale, enum values, and business rules before constructing entities. Database constraints are still required to protect integrity against concurrent writers.

## 7. Flushing and clearing in batches

Basic example:

~~~java
@Transactional
public void persistChunk(List<CatalogRow> rows) {
    int flushInterval = 50;

    for (int i = 0; i < rows.size(); i++) {
        entityManager.persist(toEntity(rows.get(i)));

        if ((i + 1) % flushInterval == 0) {
            entityManager.flush();
            entityManager.clear();
        }
    }

    entityManager.flush();
    entityManager.clear();
}
~~~

Here the method receives a chunk and flushes/clears every 50 entities. If the chunk has 1,000 records, the persistence context never holds all 1,000 managed entities simultaneously.

### 7.1. What does flush() do?

`entityManager.flush()` tells the persistence provider to synchronize pending changes in the persistence context to the database via JDBC. With batching, compatible statements can be grouped and executed as batches.

Flush can emit INSERTs for new entities, UPDATEs for dirty managed entities, DELETEs for removed entities, collection/join table updates, and SQL driven by cascades/mappings.

Flush is not commit. SQL may have run, yet the transaction can still roll back.

### 7.2. What does clear() do?

`entityManager.clear()` detaches all managed entities in the persistence context. Hibernate no longer tracks them as managed state for the current context.

After clear:

- Java entity references still exist if code holds them.
- Those entities become detached.
- Unloaded lazy associations may become inaccessible outside a Session.
- Subsequent mutations on detached objects are not automatically dirty-checked.
- To continue managing them, reload or merge per the use case.

### 7.3. Always flush before clear

If you clear before flushing, pending changes can be detached from the persistence context and never synchronized. Safe order:

~~~java
entityManager.flush();
entityManager.clear();
~~~

### 7.4. Do not clear while managed references are still needed

~~~java
CatalogItem item = entityManager.find(CatalogItem.class, id);
entityManager.clear();

item.rename("New name");
// item is detached; mutation is not automatically persisted.
~~~

After clear, you need a fresh transaction/persistence context or an intentional merge. In bulk imports, it is best to finish processing a batch of entities, flush, clear, and avoid holding old references for further edits.

### 7.5. flush/clear does not change transaction boundaries

You can flush/clear many times inside one long transaction. That lowers persistence-context memory, yet does not release database locks or end the transaction. If the transaction lasts an hour, locks/snapshots/connections can still be held for an hour.

## 8. How should a chunk map to a transaction?

Two common models exist.

### Model A: one transaction for the entire job

~~~java
@Transactional
public void importEverything(List<CatalogRow> rows) {
    for (CatalogRow row : rows) {
        entityManager.persist(toEntity(row));
        // May flush/clear periodically.
    }
}
~~~

Advantages:

- Whole-job atomicity: either everything commits or everything rolls back.
- Simple checkpointing.
- No partial-import state if rollback covers all writes.

Disadvantages:

- Very long transaction.
- Holds connections for a long time.
- Long-lived locks and MVCC snapshots.
- Rollback after hours can be expensive.
- Cannot restart from processed chunks because nothing committed.
- If the process dies, the whole job may have to rerun.

Flush/clear does not make this transaction shorter.

### Model B: separate transaction per chunk

~~~text
Chunk 1: BEGIN -> write -> flush -> COMMIT
Chunk 2: BEGIN -> write -> flush -> COMMIT
Chunk 3: BEGIN -> write -> flush -> COMMIT
...
~~~

Advantages: short, bounded transactions; each chunk commits independently; can checkpoint after each commit; retries need only uncommitted chunks; smaller lock durations and rollback costs.

Disadvantages: job can finish partially; requires restart/checkpoint/idempotency; chunks are no longer mutually atomic; business rules spanning the whole job must be redesigned or handled in a finalize step.

For large imports, transaction-per-chunk is usually more practical if the domain allows partial progress.

### 8.1. Spring proxies and transaction boundaries

Do not call a `@Transactional` method via self-invocation expecting each call to start a new transaction. Spring proxy-based transactions normally do not intercept internal calls on the same instance.

A clean design places the chunk writer in a separate bean:

~~~java
@Service
public class CatalogChunkWriter {

    @Transactional
    public void writeChunk(List<CatalogRow> rows) {
        // persist + flush + clear
    }
}
~~~

The job coordinator calls this bean once per chunk. Each call passes through the Spring proxy and creates/commits a transaction according to propagation settings.

### 8.2. Do not abuse REQUIRES_NEW without understanding outer transactions

`Propagation.REQUIRES_NEW` creates an independent transaction and suspends the outer transaction. If the outer transaction still holds a connection/locks while the inner transaction requests another connection, a small pool can exhaust or deadlock at the application layer. Prefer designing the coordinator without an outer transaction spanning the entire job.

## 9. Designing a chunk writer with Spring

Example writer:

~~~java
@Service
public class CatalogChunkWriter {

    private static final int FLUSH_INTERVAL = 50;

    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public void writeChunk(List<CatalogRow> rows) {
        int count = 0;

        for (CatalogRow row : rows) {
            entityManager.persist(toEntity(row));
            count++;

            if (count % FLUSH_INTERVAL == 0) {
                entityManager.flush();
                entityManager.clear();
            }
        }

        entityManager.flush();
        entityManager.clear();
    }

    private CatalogItem toEntity(CatalogRow row) {
        return new CatalogItem(
            row.sourceSystem(),
            row.sourceKey(),
            row.name(),
            row.price()
        );
    }
}
~~~

Chunk coordinator:

~~~java
@Service
public class CatalogImportJob {

    private final CatalogChunkWriter writer;
    private final CatalogSource source;

    public CatalogImportJob(
            CatalogChunkWriter writer,
            CatalogSource source) {
        this.writer = writer;
        this.source = source;
    }

    public void runImport(String jobId) {
        while (true) {
            List<CatalogRow> chunk = source.nextChunk(jobId, 1000);

            if (chunk.isEmpty()) {
                break;
            }

            writer.writeChunk(chunk);
            // Checkpoint must be written atomically with chunk data;
            // the next section shows how.
        }
    }
}
~~~

This is a skeleton illustrating boundaries. In production, checkpoints should not be updated by `source` without atomicity against the DB commit; use a transactional/resource design as shown next.

## 10. Checkpoints must align with committed chunks

Suppose a job has 100 chunks. Chunks 1–40 committed. When chunk 41 commits, the process crashes before the checkpoint records 41. On restart, the coordinator still thinks it finished up to 40 and reruns chunk 41.

This is **at-least-once processing**: a chunk may be redelivered. To rerun safely, writes must be idempotent.

### 10.1. Checkpointing by source offset

A checkpoint table can store:

~~~sql
CREATE TABLE import_job (
    job_id              VARCHAR(80) PRIMARY KEY,
    source_name         VARCHAR(120) NOT NULL,
    status              VARCHAR(20) NOT NULL,
    last_committed_key  VARCHAR(200),
    committed_chunks    BIGINT NOT NULL DEFAULT 0,
    processed_records   BIGINT NOT NULL DEFAULT 0,
    updated_at          TIMESTAMP NOT NULL
);
~~~

`last_committed_key` should reflect a stable input position: event sequence, source ID, or composite key. File byte offsets are only stable when files are immutable and encoding/record framing are well defined.

### 10.2. Writing checkpoints in the same transaction as data

If the target table and checkpoint live in the same database, it is best to write both target rows and checkpoint in **the same transaction**:

~~~text
BEGIN
  INSERT/UPDATE target records
  UPDATE import_job checkpoint
COMMIT
~~~

When the transaction commits, both data and checkpoint take effect together. When it rolls back, both roll back together.

If checkpoints are stored in files/object storage or another database, there is no native atomicity. In that case, accept at-least-once semantics and design idempotency/deduplication; or use a transactional outbox/appropriate coordinator.

### 10.3. Never write the checkpoint before data commits

Wrong order:

~~~text
save checkpoint = chunk 41
write target rows
process crashes
~~~

Restarting will skip chunk 41 even though target data never committed. Checkpoints must commit alongside data or after commit confirmation, with idempotency covering the crash window.

### 10.4. Job locking and ownership

Two workers should not run the same `jobId` concurrently without partitioning/leasing. Store status, owner/worker ID, lease expiry, heartbeat, attempt number, and last committed source key.

Use optimistic locking/atomic claiming to prevent two coordinators from taking the same chunk.

## 11. Idempotency: foundation of safe restarts

An import may reprocess the same record due to process crash after commit before checkpointing, queue redelivery, duplicate scheduler triggers, operator manual restart, network timeout hiding commit success, or chunk retry after a deadlock/serialization failure.

If every run simply INSERTs anew, duplicate rows will appear.

### 11.1. Unique business keys

Example:

~~~sql
ALTER TABLE catalog_items
ADD CONSTRAINT uk_catalog_source_key
UNIQUE (source_system, source_key);
~~~

The same source key cannot create two rows. However, a unique constraint only prevents duplicates; it does not decide whether to update the existing row or ignore the record.

### 11.2. Choosing semantics when a record already exists

| Policy | Behavior | Fit |
| --- | --- | --- |
| Insert-only | Duplicate key is an error | Input must be unique; duplicates indicate data corruption |
| Ignore duplicate | Keep existing row | Immutable events; replay only needs deduplication |
| Upsert | Update by business key | Source sends current snapshot |
| Version-aware upsert | Accept only newer source versions | Events carry ordering/versions |
| Append-only | Each event has its own event ID | Event history/audit |

The domain must define this policy. Do not call generic save/merge expecting the provider to guess business upsert rules.

### 11.3. Database-level upsert

PostgreSQL example:

~~~sql
INSERT INTO catalog_items (
    source_system, source_key, name, price
)
VALUES (
    :source_system, :source_key, :name, :price
)
ON CONFLICT (source_system, source_key)
DO UPDATE SET
    name = EXCLUDED.name,
    price = EXCLUDED.price
WHERE catalog_items.source_version < :source_version;
~~~

Upsert syntax and semantics vary across databases. Native upserts can outperform SELECT-then-INSERT, yet bypass some Hibernate lifecycle callbacks, cascades, automatic version handling, and persistence-context synchronization. After native DML, clear/refresh affected entities or use a fresh persistence context.

### 11.4. Version-aware processing

If the source sends versions/sequences:

~~~text
source_key = ITEM-42
source_version = 18
payload = ...
~~~

Apply only if the incoming version is newer than the stored version. This prevents an older redelivered message from overwriting newer data.

## 12. Upsert via JPA/Hibernate: SELECT then persist/merge

A straightforward approach:

~~~java
CatalogItem existing = repository
    .findBySourceSystemAndSourceKey(
        row.sourceSystem(),
        row.sourceKey()
    )
    .orElse(null);

if (existing == null) {
    entityManager.persist(toEntity(row));
} else {
    existing.updateFrom(row);
}
~~~

This integrates easily with domain methods, though it can issue one SELECT per record and has a race condition:

1. Worker A SELECTs and sees nothing.
2. Worker B SELECTs and also sees nothing.
3. Both INSERT.
4. One worker violates the unique constraint.

You still need a database unique constraint and conflict handling. For large datasets, preload existing keys per chunk or use database upserts.

### 12.1. persist() and merge() are not upserts

- `persist()` registers a new transient entity for insertion.
- `merge()` copies state from a detached object into a managed instance and returns the managed instance.
- `merge()` is not a native atomic upsert by unique business key.
- Spring Data JPA's `save()` chooses persist or merge based on entity new-state detection; it does not automatically guarantee idempotency by external key.

Do not run `merge` on millions of detached entities without measuring SELECT/merge cost and persistence-context behavior.

## 13. Handling errors inside a chunk

Suppose a 1,000-record chunk contains one record violating a unique constraint.

If all writes share one transaction and the constraint is checked at INSERT/flush, the transaction may be marked rollback-only or aborted. Continuing writes in the same transaction is usually unsafe.

### 13.1. Fail-fast the whole chunk

- Roll back the chunk.
- Log the error, chunk key, and attempt.
- Fix the input or handle per retry policy.
- Restart the chunk from the beginning.
- Idempotency prevents duplicates if commit outcome was uncertain.

This fits when chunks must be atomic.

### 13.2. Rejecting individual records

If valid records must be kept while bad records are isolated, do not simply catch exceptions around each `persist` and continue in the same transaction. The database transaction may already be aborted.

You can validate before writing, write rejected records to a separate quarantine table, isolate bad records and retry the valid subset in a new transaction, use savepoints/JDBC strategies when supported by DB/driver/transaction manager, or use Spring Batch skip/retry policies with well-understood transaction semantics.

### 13.3. Never swallow exceptions and commit

Wrong:

~~~java
try {
    entityManager.flush();
} catch (Exception ex) {
    log.warn("Import failed", ex);
}
// Continue and return success.
~~~

A flush failure can render the transaction unusable. Never report job success when the transaction rolled back or commit state is uncertain.

## 14. Retry only appropriate failures

| Error group | Examples | Policy |
| --- | --- | --- |
| Transient database | Deadlock, serialization failure, temporary connection issue | Roll back and retry chunk with cap |
| Constraint/data error | Not-null, FK, unique violation from bad input | Do not retry as-is; reject/fix/dedupe |
| Mapping/programming | Invalid enum conversion, wrong column mapping | Fail job and fix code |
| Optimistic conflict | Version mismatch | Reread/reconcile per domain |
| Unknown commit outcome | Connection lost during/near commit | Replay idempotently and verify DB state |
| Source failure | File unavailable, API timeout | Retry read per source policy |
| Resource exhaustion | DB pool exhausted, heap pressure | Backoff, reduce concurrency/chunk size, or stop |

### 14.1. Exponential backoff and jitter

Example increasing wait times:

~~~text
attempt 1: 200 ms
attempt 2: 400 ms
attempt 3: 800 ms
attempt 4: 1600 ms
~~~

Add jitter so multiple workers do not retry in lockstep. Cap both the number of attempts and total retry duration.

### 14.2. Retry in a new transaction

After a deadlock/serialization failure, roll back the failed transaction and open a new transaction. Do not attempt to keep using an `EntityManager`/`Session` from a failed transaction.

### 14.3. Do not retry permanent failures

If a record has a null required field, retrying 10 times will not fix the data. Classify exceptions using SQLState/vendor codes and domain validation.

## 15. Restarting with a keyset checkpoint

For database/source inputs with a monotonic key, you can read:

~~~sql
SELECT source_id, source_key, name, price, source_version
FROM incoming_catalog
WHERE source_id > :last_source_id
ORDER BY source_id
LIMIT :chunk_size;
~~~

The checkpoint stores `last_source_id`.

### 15.1. Keyset is better than offset for long jobs

Offset pagination:

~~~sql
SELECT ...
FROM incoming_catalog
ORDER BY source_id
LIMIT 1000 OFFSET 900000;
~~~

may have to scan/skip many rows at high offsets and easily shifts when the source changes. Keyset uses `source_id > last_id`, fitting stable ordering and index usage.

### 15.2. The source must be stable

If new records arrive while the import runs, decide whether the job should include them. You can fix a high-water mark at startup:

~~~sql
SELECT MAX(source_id) FROM incoming_catalog;
~~~

Then each chunk reads within:

~~~sql
WHERE source_id > :last_id
  AND source_id <= :high_water_mark
ORDER BY source_id
LIMIT :chunk_size;
~~~

If source records can be updated/deleted while the job runs, use snapshots, immutable staging tables, or version/change tracking.

### 15.3. Composite key checkpoints

If ordering by `(created_at, source_id)`:

~~~sql
WHERE created_at > :last_created_at
   OR (
       created_at = :last_created_at
       AND source_id > :last_source_id
   )
ORDER BY created_at, source_id
LIMIT :chunk_size;
~~~

The checkpoint must store both components of the sort key.

## 16. Transactional checkpoints in the same database

Checkpoints can be stored per job:

~~~sql
CREATE TABLE import_job (
    job_id VARCHAR(80) PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    last_source_id BIGINT NOT NULL DEFAULT 0,
    high_water_mark BIGINT NOT NULL,
    processed_count BIGINT NOT NULL DEFAULT 0,
    rejected_count BIGINT NOT NULL DEFAULT 0,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    version BIGINT NOT NULL DEFAULT 0,
    updated_at TIMESTAMP NOT NULL
);
~~~

The chunk writer updates both data and checkpoint in the same transaction:

~~~java
@Transactional
public void writeChunkAndCheckpoint(
        String jobId,
        List<IncomingRow> rows,
        long nextSourceId) {

    for (IncomingRow row : rows) {
        entityManager.persist(toEntity(row));
    }

    entityManager.flush();
    entityManager.clear();

    ImportJob job = entityManager.find(ImportJob.class, jobId);
    job.advanceTo(nextSourceId, rows.size());
}
~~~

Note on the example above: after `clear()`, any previously loaded entities are detached. Here `job` is loaded *after* `clear` to update the checkpoint. Before the transaction commits, Hibernate flushes the checkpoint update automatically or via an explicit flush.

### 16.1. Checkpoints must advance in processed order

If a chunk covers source IDs 101–200, the checkpoint can advance to 200 only once all records in that range are handled per policy. If invalid records are skipped, the checkpoint may still advance past them provided the reject record was durably persisted in the same transaction.

### 16.2. Do not checkpoint only by count

`processed_count=5000` does not identify which records were processed if input changes or has gaps. Store a meaningful source key/offset alongside counts for observability.

### 16.3. Optimistic locking for checkpoints

If multiple workers might update the same job, use versioning/conditional updates or row locks. Never allow two workers to overwrite a checkpoint backward to an older value.

## 17. Reject/quarantine records

~~~sql
CREATE TABLE import_reject (
    job_id VARCHAR(80) NOT NULL,
    source_key VARCHAR(200) NOT NULL,
    error_code VARCHAR(80) NOT NULL,
    error_message VARCHAR(1000),
    payload_reference VARCHAR(500),
    rejected_at TIMESTAMP NOT NULL,
    PRIMARY KEY (job_id, source_key)
);
~~~

Raw payloads can be stored in separate storage with only a reference/hash in the database to prevent the reject table from bloating or storing unnecessary PII.

### 17.1. Rejects must be idempotent

If the same invalid source record is read again, it should not create infinite reject rows. Use a unique key `(job_id, source_key)` or event ID.

### 17.2. Distinguishing rejected and skipped

- `REJECTED`: record is invalid and recorded.
- `SKIPPED_DUPLICATE`: record was already processed previously per policy.
- `PROCESSED`: record written successfully.
- `RETRY_PENDING`: incomplete, eligible for retry.
- `FAILED_PERMANENT`: unrecoverable error.

Clear statuses help operators decide whether the job can be restarted or data must be fixed first.

## 18. Spring Batch and chunk-oriented processing

For large imports, Spring Batch provides a chunk-oriented processing model:

~~~text
ItemReader -> ItemProcessor -> ItemWriter
                   |
                 chunk
                   |
             transaction commit
~~~

A step can configure chunk size and transaction manager:

~~~java
@Bean
Step importCatalogStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<CatalogRow> reader,
        ItemProcessor<CatalogRow, CatalogItem> processor,
        ItemWriter<CatalogItem> writer) {

    return new StepBuilder("importCatalog", jobRepository)
        .<CatalogRow, CatalogItem>chunk(1000, transactionManager)
        .reader(reader)
        .processor(processor)
        .writer(writer)
        .build();
}
~~~

This is a skeleton following modern Spring Batch generations; exact constructors/configuration depend on version. Spring Batch manages chunk transactions, job/step execution metadata, and restart mechanisms per configuration.

### 18.1. Spring Batch does not turn a JPA writer into optimal JDBC batching by itself

If a writer calls `repository.save()` entity by entity, verify whether Hibernate JDBC batching is enabled and whether SQL shapes can be grouped. JPA writers need flush/clear management so the persistence context does not grow unbounded during large chunks.

### 18.2. Spring Batch chunk size differs from Hibernate batch size

~~~text
Spring Batch chunk size = 1,000
Hibernate JDBC batch size = 50
~~~

One chunk transaction processes 1,000 items; Hibernate may send multiple JDBC batches inside that transaction.

### 18.3. Retry/skip policies

Spring Batch supports retry and skip by exception classification. Classify exceptions explicitly, cap attempts, and ensure writers are idempotent when chunks replay.

### 18.4. Restart metadata and external side effects

Spring Batch stores job/step execution state in `JobRepository`. If a writer also sends emails, calls APIs, or publishes messages, those side effects are not automatically atomic with the database chunk transaction. Use outbox/idempotency keys or dedicated delivery designs.

## 19. JPA batching vs direct JDBC batching

Hibernate JDBC batching fits when you need ORM lifecycle, mappings, cascades, and managed entities.

If an import is huge, the schema is simple, and entity lifecycle is unnecessary, direct JDBC batching can cut ORM overhead:

~~~java
jdbcTemplate.batchUpdate(
    """
    INSERT INTO catalog_items
        (source_system, source_key, name, price)
    VALUES (?, ?, ?, ?)
    """,
    rows,
    500,
    (ps, row) -> {
        ps.setString(1, row.sourceSystem());
        ps.setString(2, row.sourceKey());
        ps.setString(3, row.name());
        ps.setBigDecimal(4, row.price());
    }
);
~~~

### 19.1. JDBC batching still requires transactions

Calling `batchUpdate` does not define the transaction boundary by itself. Wrap the chunk in an appropriate transaction manager if chunk atomicity is required.

### 19.2. JDBC bypasses the persistence context

After JDBC/native DML, already-managed entities in the same persistence context can be stale. If sharing a context, clear/refresh affected entities before rereading them.

### 19.3. Do not mix JPA and JDBC while ignoring ordering

If the same transaction persists entities with JPA and batch-inserts/updates the same table with JDBC, flush ordering and persistence-context state must be controlled. Flush ORM changes before JDBC needs to see pending writes; clear/refresh after JDBC if managed entities could be affected.

### 19.4. Choosing tools by semantics

| Requirement | Approach |
| --- | --- |
| Domain callbacks, cascades, entity validation | Hibernate/JPA batching |
| Simple table, huge import, explicit SQL control | JDBC batch |
| Database-specific upsert/bulk merge | Native SQL/JDBC |
| Job restart/skip/retry/chunk metadata | Spring Batch or equivalent coordinator |
| No persistence context/ORM lifecycle needed | JDBC or Hibernate `StatelessSession` |

## 20. StatelessSession for bulk workloads

Hibernate `StatelessSession` does not maintain a persistence context/automatic dirty checking like a regular `Session`:

~~~java
try (StatelessSession session =
         sessionFactory.openStatelessSession()) {

    Transaction tx = session.beginTransaction();

    try {
        for (CatalogRow row : rows) {
            session.insert(toEntity(row));
        }
        tx.commit();
    } catch (RuntimeException ex) {
        tx.rollback();
        throw ex;
    }
}
~~~

`StatelessSession` can lower persistence-context memory, yet omits semantics such as identity maps, cascades, and collection management present in normal `Session`. Verify API batch behavior and transaction integration for your Hibernate version.

Do not pick `StatelessSession` solely because of the word "stateless". If the workload relies on aggregate invariants, lifecycle callbacks, Envers, or cascades, verify whether those mechanisms still operate as expected.

## 21. Handling duplicates and concurrency across multiple jobs

Unique constraints are the final guard when two workers import the same business key concurrently.

### 21.1. Claiming jobs atomically

For example, update status only if no worker has claimed it yet:

~~~sql
UPDATE import_job
SET status = 'RUNNING',
    owner_id = :worker_id,
    lease_until = :lease_until,
    version = version + 1
WHERE job_id = :job_id
  AND status IN ('READY', 'RESTARTABLE');
~~~

Check affected rows. If 0, the worker does not own the job and must not proceed.

### 21.2. Lease expiry

If a worker dies, the lease expires so another worker can claim it. Leases need heartbeats and durations long enough for chunks. Prevent two workers from simultaneously thinking they own a job after GC pauses or network partitions; fencing tokens/versions reject stale workers.

### 21.3. Concurrent imports with the same source key

You can serialize per source system/job, partition inputs by business key, use unique constraints + upserts, use optimistic versioning, or use database locks/claim rows.

Never rely solely on SELECT-then-INSERT due to race conditions.

## 22. Memory, transaction duration, and chunk size

Chunk size balances multiple costs:

| Smaller chunks | Larger chunks |
| --- | --- |
| Shorter transactions | Fewer commits |
| Smaller rollbacks | Costlier rollbacks |
| Frequent checkpoints | Fewer checkpoints |
| Higher commit overhead | Longer lock durations |
| Less memory per chunk | Can increase memory/driver buffers |
| Less work replayed on restart | Larger chunk replayed |

### 22.1. Flush/clear interval can be smaller than chunk size

Example:

~~~text
Chunk size: 2,000
JDBC batch size: 50
flush/clear interval: 200
Transaction: 2,000 records
~~~

Within one transaction, you can flush/clear every 200 entities and commit after 2,000. This bounds persistence context size without shrinking transaction size.

### 22.2. Do not clear too often mechanically

Every `clear` detaches all entities. If relationship references or a managed parent are needed within the same chunk, clearing midway complicates code and leaves associations detached.

Design chunks so each record can be processed independently or hold only IDs/DTOs across intervals.

### 22.3. Monitoring heap and GC

Metrics should include heap used/committed, allocation rate, GC pauses/time, managed entity count/first-level context growth if measurable, JDBC batch execution count, chunk processing duration, transaction duration, connection pool active/pending, and rows/sec or records/sec.

Do not pick chunk size solely by row count. Heavy entity graphs and large JSON payloads have different memory profiles from small entities.

## 23. Validation and database constraints

Validation should be split into two layers.

### 23.1. Application validation

Before persisting, check required fields, length/format, decimal precision/scale, enum mappings, referential business rules, source version monotonicity, duplicate source keys inside the chunk, and normalization/canonicalization.

### 23.2. Database constraints

The database still needs `NOT NULL`, `UNIQUE`, `FOREIGN KEY`, `CHECK`, and indexes. Application validation improves error reporting; DB constraints protect data against race conditions and other writers.

### 23.3. Do not SELECT each reference per record

If each row validates a category/customer, running a SELECT per record creates import-side N+1. Preload reference IDs per chunk, use a bounded cache, or join staging data in SQL. Avoid preloading huge tables entirely into heap.

## 24. Importing via a staging table

For very large datasets or when reconciliation is needed, a staging table can simplify the pipeline.

~~~text
Raw file/API
    |
    v
Staging rows (source key, raw values, job id)
    |
    v
Validate / deduplicate / normalize
    |
    v
INSERT ... SELECT / MERGE / UPSERT
    |
    v
Target tables
    |
    v
Checkpoint + reject report
~~~

Advantages: raw rows can be loaded via bulk loaders/CSV COPY; validation/reconciliation runs as set-based SQL; easy to find duplicates/missing references; decouples raw source from target domain schema; each phase can restart independently.

Disadvantages: requires cleanup/retention policies; staging data may hold PII/sensitive fields; native merge/upsert is database-dependent; needs unique keys and job isolation.

With millions of rows, database-native bulk loading (such as PostgreSQL `COPY` or equivalent) can be orders of magnitude faster than ORM batching. Hibernate is not the right tool for every ETL workload.

## 25. Progress logging and observability

An import job should log per job/chunk, not per row at INFO level.

~~~text
job=CATALOG-2026-11
chunk=42
source_from=41001
source_to=42000
read=1000
processed=997
rejected=3
inserted=750
updated=247
duration_ms=1840
jdbc_batches=20
status=COMMITTED
~~~

### 25.1. Metrics

| Metric | Meaning |
| --- | --- |
| `import_records_read_total` | Input records read |
| `import_records_processed_total` | Successful records |
| `import_records_rejected_total` | Rejected records |
| `import_chunks_committed_total` | Chunks committed successfully |
| `import_chunk_duration_seconds` | Duration per chunk |
| `import_records_per_second` | Throughput |
| `import_retry_total` | Retry count |
| `import_batch_failure_total` | Batch failures |
| `import_checkpoint_lag` | Distance to high-water mark |
| `jdbc_batch_execute_total` | JDBC batches executed |
| `db_connection_wait_seconds` | Connection wait time |
| `heap_used_bytes` | Memory pressure |

Avoid high-cardinality labels like raw source keys, order IDs, or payloads. Put job IDs in logs/traces; metric labels should remain bounded sets like source type, status, and operation.

### 25.2. Distinguishing commit time from processing time

A chunk might spend 1 second parsing/mapping and 4 seconds flushing/committing. Measuring phases separately reveals whether the bottleneck is source reading, validation, Hibernate, JDBC, database locks, or commit.

### 25.3. Checkpoint lag

If the source produces 10,000 events/minute while the importer commits 6,000 records/minute, lag grows. Track lag by source offset/time to alert before backlogs grow too large.

## 26. A coordinator with explicit checkpoints

Conceptual code model with same-database checkpointing:

~~~java
@Service
public class CatalogImportCoordinator {

    private final ImportReader reader;
    private final CatalogChunkWriter writer;

    public CatalogImportCoordinator(
            ImportReader reader,
            CatalogChunkWriter writer) {
        this.reader = reader;
        this.writer = writer;
    }

    public void run(String jobId) {
        while (true) {
            ImportChunk chunk = reader.readNext(jobId, 1000);

            if (chunk.rows().isEmpty()) {
                writer.markCompleted(jobId);
                return;
            }

            writer.writeChunkAndCheckpoint(
                jobId,
                chunk.rows(),
                chunk.lastSourceId()
            );
        }
    }
}
~~~

The coordinator does not open a transaction spanning the entire job. The reader uses the committed checkpoint, and the chunk writer writes target rows and the checkpoint in the same transaction.

### 26.1. Race condition between read and claim

If only one worker runs per job, the example above may suffice. With multiple workers, reading the checkpoint and writing requires claiming/leasing or atomic partition assignment; otherwise two workers could read the same chunk.

### 26.2. Reader consistency

If source and target share a database yet the reader query runs outside the writer's transaction, input can change between read and write. Use immutable inputs, high-water marks, or staging snapshots to fix the job's dataset.

### 26.3. Marking completed

Only mark `COMPLETED` once the checkpoint reaches the high-water mark and all rejected records are handled per policy. A `COMPLETED_WITH_REJECTS` state can help operators distinguish partial rejects.

## 27. Import job design checklist

- [ ] Input has a stable key/order or immutable snapshot.
- [ ] Chunk size is determined by benchmarking.
- [ ] Hibernate JDBC batch size is configured and measured.
- [ ] Identifier strategy permits insert batching.
- [ ] Envers/cascade/lifecycle requirements are accounted for.
- [ ] `flush()` precedes `clear()`.
- [ ] Persistence context size is bounded by intervals.
- [ ] Transaction boundaries are explicit: per chunk or whole job.
- [ ] Self-invocation is not relied upon to start new transactions.
- [ ] Checkpoints advance only after target data commits.
- [ ] Target data and checkpoints share a transaction if in the same DB.
- [ ] Unique business keys/idempotency policies are defined.
- [ ] Retries apply only to transient failures, with backoff/jitter/max attempts.
- [ ] Failed transactions are never reused.
- [ ] Rejects/quarantine have schema and idempotency.
- [ ] Job ownership/leasing handles duplicate workers.
- [ ] Restarts are tested after process crashes and uncertain commit outcomes.
- [ ] JDBC/DB metrics, heap, GC, and chunk latency are monitored.
- [ ] Cleanup/retention exists for staging/reject/checkpoint data.
- [ ] Runbooks exist for pausing, retrying, restarting, and manual reconciliation.

## 28. Practice exercises

### Exercise 1 — Distinguishing batch and chunk

A job processes 120,000 records with chunk size 1,200 and Hibernate JDBC batch size 60. Estimate the number of chunks and JDBC batches for a uniform SQL shape.

### Exercise 2 — flush and clear

Why can calling `flush()` every 100 records without `clear()` still cause the persistence context's memory to grow until the end of the chunk/job?

### Exercise 3 — clear before flush

What can happen if you call `entityManager.clear()` before flushing pending inserts?

### Exercise 4 — Flush is not commit

A chunk flushes successfully, then the process throws an exception before commit. What will the database state be if the transaction rolls back properly?

### Exercise 5 — Transaction boundaries

Compare one whole-job transaction against per-chunk transactions regarding locks, rollback cost, checkpointing, and restartability.

### Exercise 6 — IDENTITY

Why can IDENTITY disable or restrict Hibernate INSERT batching? Which alternative strategies should be benchmarked?

### Exercise 7 — SEQUENCE allocation

A sequence mapping has `allocationSize` 50. What must align with the database sequence? Why are ID gaps after rollbacks not a bug?

### Exercise 8 — order_inserts

What does `hibernate.order_inserts=true` help with? Why should you not rely on incidental SQL order to guarantee business order?

### Exercise 9 — Batch versioned data

Why do batched updates with `@Version` require verifying JDBC driver row-count semantics?

### Exercise 10 — Spring self-invocation

A `@Transactional` method calls another `@Transactional` method in the same class. Why might per-chunk transactions fail to start as expected?

### Exercise 11 — Checkpoint crash window

A chunk commits, then the process dies before the checkpoint is saved to an external file. How should restart handle this?

### Exercise 12 — Checkpoint ordering

Why must `last_source_id` never be updated before target rows commit?

### Exercise 13 — Idempotency

Design a unique business key for importing catalogs from two source systems that can have colliding external IDs.

### Exercise 14 — Upsert

Compare SELECT-then-INSERT against database upserts regarding race conditions, round-trips, and Hibernate lifecycle.

### Exercise 15 — merge()

Why are Spring Data `save()`/`EntityManager.merge()` not native upserts by an external business key?

### Exercise 16 — Retry

A chunk hits a deadlock. Describe the proper retry transaction lifecycle and backoff. Why shouldn't validation errors be retried?

### Exercise 17 — Rejecting records

One record violates a unique constraint inside a batch. Why can catching the exception and continuing in the same transaction fail? Outline a quarantine strategy.

### Exercise 18 — Keyset restart

Design a checkpoint for inputs sorted by `(created_at, source_id)`. Why is storing only `created_at` insufficient?

### Exercise 19 — High-water mark

An import needs to process a snapshot of current input while the source keeps receiving new records. How do you use a high-water mark?

### Exercise 20 — Spring Batch

Spring Batch chunk size is 1,000, and Hibernate batch size is 50. Which layers do these two settings govern?

### Exercise 21 — JDBC batch

When is direct JDBC batching more appropriate than Hibernate? After native/JDBC writes, how must the persistence context be handled?

### Exercise 22 — Staging tables

With 10 million rows and multi-condition validation, when is staging + set-based SQL worth considering over ORM batching?

### Exercise 23 — Concurrency

Two workers claim the same job and process the same source range. Design leasing/versioning/fencing to prevent duplicate processing.

### Exercise 24 — Benchmark

Design a benchmark varying JDBC batch size 25/50/100 and chunk size 500/1,000/2,000. List metrics and constants to keep stable.

### Suggested answers

- **Exercise 1:** 100 chunks; roughly 20 JDBC batches/chunk, totaling roughly 2,000 executions for one uniform SQL shape with full batches.
- **Exercise 2:** Flush synchronizes SQL, yet managed entities remain in the first-level persistence context; `clear` is what detaches them and releases context-held references.
- **Exercise 3:** Pending changes may be detached before synchronization and never written.
- **Exercise 4:** Flush already sent SQL, yet transaction rollback undoes transactional writes.
- **Exercise 5:** Whole-job is atomic, yet causes long transactions, large rollbacks, and hard restarts; per-chunk permits partial progress, requiring idempotent checkpoints/retries.
- **Exercise 6:** DB must assign the ID and the provider needs the generated key immediately; benchmark SEQUENCE/application UUIDs.
- **Exercise 7:** Sequence allocation and mapping must align; gaps from preallocation/rollbacks are normal.
- **Exercise 8:** Groups inserts sharing SQL shapes to improve batching; business ordering must be expressed in the domain/schema.
- **Exercise 9:** Hibernate needs affected-row counts to detect stale versions; the driver must return compatible batch count semantics.
- **Exercise 10:** Self-invocation bypasses Spring proxies; move the chunk writer to another bean or use a transaction template.
- **Exercise 11:** Replay the chunk under at-least-once semantics; unique keys/idempotent upserts prevent duplicates.
- **Exercise 12:** Could checkpoint past uncommitted rows; checkpoints must be atomic with target data or written post-commit with idempotency.
- **Exercise 13:** `Unique(source_system, source_key)`, not external ID alone.
- **Exercise 14:** SELECT-then-INSERT has races and extra queries; DB upserts are atomic by constraint yet can bypass ORM lifecycles.
- **Exercise 15:** `merge` operates by entity identity/ID, not arbitrary business key lookup and atomic upsert.
- **Exercise 16:** Roll back failed transaction, open new transaction, use backoff/jitter and capped attempts; validation errors require fixing/quarantining.
- **Exercise 17:** DB may mark the transaction aborted; roll back the chunk and isolate bad records, or use a skip/quarantine policy with explicit transactions.
- **Exercise 18:** Store both `created_at` and `source_id` as a tie-breaker in the checkpoint.
- **Exercise 19:** Capture `MAX(source_id)` at startup and read up to the high-water mark via keyset.
- **Exercise 20:** Spring Batch size governs items per chunk transaction; Hibernate size governs statements per JDBC batch.
- **Exercise 21:** Simple/bulk SQL needing high throughput without cascades/lifecycles; flush ORM before JDBC when ordering matters, clear/refresh after JDBC DML.
- **Exercise 22:** When set-based validation/merges and bulk loaders eliminate ORM object overhead; staging needs retention/security/transaction design.
- **Exercise 23:** Atomic claiming, lease expiry, heartbeats, and fencing tokens/versions so stale workers cannot write after losing the lease.
- **Exercise 24:** Measure records/sec, chunk latency, commit/flush time, batch count, DB CPU/locks, pool waits, heap/GC, retries, and correctness; hold dataset, DB, indexes, driver, JVM, and concurrency constant.

---

## Summary

**Resilient imports require batching, chunking, transaction boundaries, and restart semantics working together.**

1. JDBC batch size cuts round-trips; chunk size bounds work/transaction scope. These two values are not identical.
2. Hibernate batching needs compatible SQL shapes and an appropriate identifier strategy. IDENTITY often limits INSERT batching; sequence/application-assigned IDs are worth benchmarking.
3. Call `flush()` to send pending changes, then `clear()` to detach managed entities and control persistence-context memory. Flush does not commit; clear does not roll back.
4. Per-chunk transactions allow incremental commits/checkpoints while introducing idempotency and restart requirements. Whole-job transactions are more atomic, yet can be very long and costly to roll back.
5. Checkpoints should commit alongside target data when sharing a database. When crash windows cannot be eliminated, at-least-once replay must be safe via unique business keys, upserts, or deduplication.
6. Retry only transient failures inside fresh transactions; data errors belong in reject/quarantine and reconciliation flows.
7. Measure records/sec, JDBC batches, rows, chunk/commit durations, database locks, pool waits, heap, and GC. Pick batch/chunk sizes by benchmarking on real databases/drivers.
8. For massive imports, staging tables, database-native bulk loaders, or direct JDBC batches may fit better than hydrating millions of Hibernate entities.

**An import job is only truly restartable when it knows exactly which chunks have committed, recognizes already-processed records, and can replay uncertain parts without creating duplicates or overwriting newer data.**
