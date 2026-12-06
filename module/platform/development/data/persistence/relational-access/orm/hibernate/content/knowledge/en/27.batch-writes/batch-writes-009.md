# Splitting Transactions, Saving Checkpoints, and Retrying After Errors in Hibernate Batch Writes

Batch write jobs often must process tens of thousands to millions of records: importing data from legacy systems, syncing batch data, migrating schemas, generating aggregate records, or running periodic status updates. Unlike a single CRUD request, such a job can run for minutes or hours. If the application stops, the database runs out of connections, a data row is invalid, or a transaction hits a deadlock, the system needs to know **which portion was durably committed** and **where to resume from**.

A safe design combines three ideas:

1. **Split work into multiple short transactions**: each chunk has its own transaction, rather than holding one giant transaction.
2. **Save checkpoints**: track the processed source position and confirm it only when the corresponding target data has committed.
3. **Retry in a controlled manner after errors**: retry at transaction boundaries without causing duplicate writes or skipped data.

With Hibernate, you must also understand the persistence context, `flush()`, `clear()`, JDBC batching, identifier generation, optimistic/pessimistic locking, and how `@Transactional` works.

**Overarching principle of this lesson:**

> If target data and the checkpoint reside in the **same database and same transaction**, commit them **atomically**. After an error, re-read the committed checkpoint and continue. If they live in two systems without a distributed transaction, add idempotency, an outbox/inbox, or a dedicated recovery protocol; never assume automatic exactly-once semantics.

## 1. Why not write one million records in a single transaction?

A simple yet risky example:

```java
@Transactional
public void importAll(List<LegacyCustomer> source) {
    for (LegacyCustomer item : source) {
        entityManager.persist(convert(item));
    }
}
```

When `source` has one million elements, you may encounter:

- The persistence context holding too many managed entities and snapshots, inflating heap/GC.
- Hibernate having to flush huge quantities of entities and collections.
- A long-lived transaction holding locks/connections and prolonging recovery time.
- A single error on the last record rolling back the entire job.
- After a process crash, no milestone proving what was committed.
- Retrying from the start potentially creating duplicate data if side effects exist or commits occurred elsewhere.

Merely increasing `hibernate.jdbc.batch_size` **does not solve** an overly long transaction. JDBC batching reduces round trips for certain statements; transaction chunking defines commit/rollback scope.

### 1.1. Distinguishing three sizes

| Concept | Example | What does it control? |
|---|---:|---|
| **Job size** | 1,000,000 records | Total workload volume |
| **Transaction chunk size** | 500 records | Number of records processed within one transaction |
| **JDBC batch size** | 50 statements | Number of compatible statements Hibernate/driver can group when sending a JDBC batch |
| **Flush interval** | 50–500 entities | When Hibernate synchronizes pending SQL with the database |

A chunk of 500 can be sent as JDBC batches of around 50 statements depending on SQL shape, driver, ID strategy, and configuration. `flush()` can happen inside a chunk, yet **is not commit**. The sizes do not have to match.

## 2. Consistency goals: completable, no duplicates, no skips

Suppose there are 1,200 source customers with ascending IDs. Each chunk holds at most 500 records:

```text
Source:         1 ... 500 | 501 ... 1000 | 1001 ... 1200
Transaction:       TX 1   |     TX 2     |      TX 3
Checkpoint:      last=500 | last=1000    | last=1200
```

If TX 2 fails before commit:

```text
TX 1: COMMITTED   -> target has 1..500, checkpoint=500
TX 2: ROLLED BACK -> target lacks 501..1000, checkpoint remains 500
TX 2 retry        -> continues reading source ID > 500
```

If the checkpoint is written **before** or **in a different transaction** from the target data, two failures can happen:

- Checkpoint advances to 1,000, yet target only has data up to 500 → **data loss** on resume.
- Target commits up to 1,000, yet checkpoint stays 500 → retry **writes duplicates** or hits unique constraint errors.

The design goal is preventing both scenarios within what can be guaranteed.

## 3. Key terminology

| Term | Meaning |
|---|---|
| **Chunk** | Small unit of work with a bounded record count |
| **Transaction boundary** | All-or-nothing boundary of one chunk |
| **Checkpoint** | Durable state recording what part of the source has committed |
| **Cursor / resume token** | Key or position used to continue reading |
| **High watermark / upper bound** | Upper boundary of the dataset for a given run |
| **Idempotency** | Repeating an operation causes no unintended side effects |
| **At-least-once processing** | Work may be re-executed after failure |
| **Exactly-once effect** | Business outcome applied once within the designed protocol |
| **Poison record** | Record that repeatedly fails and cannot succeed via standard retries |
| **Retryable failure** | Transient error likely to succeed upon rerun |
| **Commit uncertainty** | Client does not know whether transaction committed due to lost connection/response |

A checkpoint is only meaningful if **tied to a completed transaction**. "Called `persist()`" or "ran `flush()`" is not enough to declare a record durably processed.

## 4. Overall architecture

```mermaid
flowchart TD
    A["Job runner / scheduler"] --> B["Read committed checkpoint"]
    B --> C["Open transaction for one chunk"]
    C --> D["Lock/claim checkpoint"]
    D --> E["Read up to N source rows after cursor"]
    E --> F["Transform and write target"]
    F --> G["Update checkpoint in same TX"]
    G --> H{"Commit succeeded?"}
    H -->|"Yes"| I["Runner invokes next chunk"]
    H -->|"Rollback / error"| J["Classify error, backoff, retry"]
    J --> B
    I --> K{"Reached upper bound?"}
    K -->|"No"| B
    K -->|"Yes"| L["Mark COMPLETED in TX"]
```

**The job runner does not hold a single transaction across the entire job**. Each call to `processChunk(...)` is its own unit of work. Only after the transactional method finishes does the runner invoke the next chunk.

If source and target share a database, you can lock the checkpoint and update target data in the same transaction. If the source is another system, reading may sit outside the transaction while checkpoint + target writes still need a protocol preventing skips and duplicates.

## 5. Example design: migrating customers within the same database

For a consistent example, assume:

- Table `legacy_customer` is the source.
- Table `normalized_customer` is the target.
- Both tables and the checkpoint table reside in the **same database**.
- Source ID is a unique, stable, ascending `BIGINT`.
- The job is initialized once with a unique `jobId` and an `upperBoundId` limit.
- Each source ID produces one target row bearing the same source ID.
- The application performs no external non-database side effects inside the import transaction.

Illustrative DDL:

```sql
CREATE TABLE legacy_customer (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL,
    email VARCHAR(255) NOT NULL
);

CREATE TABLE normalized_customer (
    source_id BIGINT PRIMARY KEY,
    display_name VARCHAR(200) NOT NULL,
    email VARCHAR(255) NOT NULL
);

CREATE TABLE import_checkpoint (
    job_id VARCHAR(100) PRIMARY KEY,
    status VARCHAR(24) NOT NULL,
    last_committed_id BIGINT NOT NULL,
    upper_bound_id BIGINT NOT NULL,
    processed_count BIGINT NOT NULL,
    version BIGINT NOT NULL
);
```

Target uses `source_id` as a stable primary key. This lets the database prevent duplicate writes for the same source ID. A primary key alone does not solve full idempotency in every business scenario, yet provides an essential safeguard.

### 5.1. Source entity

```java
import jakarta.persistence.*;

@Entity
@Table(name = "legacy_customer")
public class LegacyCustomer {

    @Id
    private Long id;

    @Column(name = "full_name", nullable = false)
    private String fullName;

    @Column(nullable = false)
    private String email;

    protected LegacyCustomer() {}

    public Long getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }

    public String getEmail() {
        return email;
    }
}
```

Source data is not modified by the job in this example. If the source mutates concurrently, a snapshot policy is also needed; explained later.

### 5.2. Target entity

```java
@Entity
@Table(name = "normalized_customer")
public class NormalizedCustomer {

    @Id
    @Column(name = "source_id")
    private Long sourceId;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    @Column(nullable = false)
    private String email;

    protected NormalizedCustomer() {}

    public NormalizedCustomer(
            Long sourceId,
            String displayName,
            String email) {

        this.sourceId = sourceId;
        this.displayName = displayName;
        this.email = email;
    }
}
```

No IDENTITY generator is used here; target IDs come directly from the source, so multiple INSERTs can be JDBC batched when other conditions align.

### 5.3. Checkpoint entity

```java
import jakarta.persistence.*;

public enum ImportStatus {
    RUNNING, COMPLETED, FAILED, PAUSED
}

@Entity
@Table(name = "import_checkpoint")
public class ImportCheckpoint {

    @Id
    @Column(name = "job_id", length = 100)
    private String jobId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 24)
    private ImportStatus status;

    @Column(name = "last_committed_id", nullable = false)
    private long lastCommittedId;

    @Column(name = "upper_bound_id", nullable = false)
    private long upperBoundId;

    @Column(name = "processed_count", nullable = false)
    private long processedCount;

    @Version
    @Column(nullable = false)
    private long version;

    protected ImportCheckpoint() {}

    public ImportCheckpoint(String jobId, long upperBoundId) {
        this.jobId = jobId;
        this.upperBoundId = upperBoundId;
        this.lastCommittedId = 0L;
        this.processedCount = 0L;
        this.status = ImportStatus.RUNNING;
    }

    public ImportStatus getStatus() {
        return status;
    }

    public long getLastCommittedId() {
        return lastCommittedId;
    }

    public long getUpperBoundId() {
        return upperBoundId;
    }

    public long getProcessedCount() {
        return processedCount;
    }

    public void commitProgress(long sourceId, long rows) {
        if (sourceId < lastCommittedId) {
            throw new IllegalArgumentException(
                "Cursor cannot move backwards"
            );
        }
        this.lastCommittedId = sourceId;
        this.processedCount += rows;
    }

    public void complete() {
        this.status = ImportStatus.COMPLETED;
    }
}
```

Starting at `lastCommittedId = 0` assumes all valid source IDs are **greater than 0**. If the source has negative IDs, 0, or another key type, use a nullable/out-of-domain sentinel cursor and matching comparison query.

`@Version` helps detect concurrent checkpoint updates under optimistic locking. Inside chunk processing, we also lock the checkpoint with a pessimistic lock so two workers do not read the same cursor concurrently.

## 6. Initializing the job and framing the source dataset

A job needs to know where to stop. If it keeps reading newly arriving records indefinitely, the job might never finish or totals might shift continuously.

At initialization, capture `MAX(id)` as the **upper watermark**:

```java
@Service
public class ImportJobService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void start(String jobId) {
        Long maxId = em.createQuery(
            "select max(c.id) from LegacyCustomer c",
            Long.class
        ).getSingleResult();

        long upper = maxId == null ? 0L : maxId;

        em.persist(new ImportCheckpoint(jobId, upper));
    }
}
```

The checkpoint table stores:

```text
job_id = import-customers-2026-11
last_committed_id = 0
upper_bound_id = 1200
status = RUNNING
processed_count = 0
```

If source ID 1,201 arrives while running, this job will not pick it up; it can wait for the next run.

### 6.1. Upper watermark is not a complete snapshot

`MAX(id)` only establishes a key ceiling. It **does not guarantee** the source dataset state is "exact as of start time" if:

- A source row with an ID below the upper bound is backfilled late.
- Source rows are updated/deleted while the job runs.
- IDs are not assigned in commit order.
- The query also filters by a mutable status.

For strict snapshot requirements, consider capturing the list of source IDs and versions into a **staging table**, using consistent snapshots/CDC, or defining explicit versioning rules. A cursor is a resumption mechanism, not an automatic point-in-time snapshot over a mutating source.

## 7. Resuming via keyset cursor, not OFFSET

Source query per chunk:

```hql
select c
from LegacyCustomer c
where c.id > :lastCommittedId
  and c.id <= :upperBoundId
order by c.id
```

Attach `setMaxResults(chunkSize)` to fetch only one slice.

Example:

```java
List<LegacyCustomer> source = em.createQuery(
    """
    select c
    from LegacyCustomer c
    where c.id > :last
      and c.id <= :upper
    order by c.id
    """,
    LegacyCustomer.class
)
.setParameter("last", checkpoint.getLastCommittedId())
.setParameter("upper", checkpoint.getUpperBoundId())
.setMaxResults(chunkSize)
.getResultList();
```

If the cursor is 500, the query fetches source IDs greater than 500 (up to upper). Gaps in IDs cause no trouble: the cursor stores the **last processed ID**, not "count of records processed".

### 7.1. Why not use `OFFSET page * size`?

Suppose reading:

```sql
SELECT ...
FROM legacy_customer
ORDER BY id
LIMIT 500 OFFSET 500;
```

If the source has rows inserted, deleted, or reordered, OFFSET pages can duplicate or skip rows. Large offsets also force the database to scan and discard many rows.

Keyset:

```sql
WHERE id > :cursor
ORDER BY id
LIMIT :chunkSize
```

is far more stable when the sort key is **unique and immutable**, backed by an appropriate index.

### 7.2. Do not use an unstable value as a cursor

Values like `updatedAt` are unsafe if records can change timestamps while the job runs. If reading by timestamp is unavoidable, you generally need a composite key:

```text
(lastTimestamp, lastId)
```

with condition:

```sql
WHERE updated_at > :lastTime
   OR (updated_at = :lastTime AND id > :lastId)
ORDER BY updated_at, id
```

Yet if `updated_at` changes after the cursor has passed, a snapshot/CDC protocol or dedicated anti-skip mechanism is still needed. Adding `id` only breaks ties; it does not solve source order volatility.

## 8. Complete chunk transaction with Hibernate and Spring

In a Spring Boot/JPA application, you can create a worker that processes **one chunk per invocation**.

```java
public record ChunkResult(
    int processed,
    long lastCommittedId,
    boolean finished
) {}
```

Implementation:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.LockModeType;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;

@Service
public class CustomerChunkWorker {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public ChunkResult processChunk(
            String jobId,
            int chunkSize) {

        if (chunkSize < 1 || chunkSize > 1000) {
            throw new IllegalArgumentException(
                "chunkSize must be in 1..1000"
            );
        }

        // Lock job row so workers do not process
        // the same cursor range of one job.
        ImportCheckpoint job = em.find(
            ImportCheckpoint.class,
            jobId,
            LockModeType.PESSIMISTIC_WRITE
        );

        if (job == null) {
            throw new IllegalArgumentException(
                "Unknown import job: " + jobId
            );
        }

        if (job.getStatus() == ImportStatus.COMPLETED) {
            return new ChunkResult(
                0, job.getLastCommittedId(), true
            );
        }

        if (job.getStatus() != ImportStatus.RUNNING) {
            throw new IllegalStateException(
                "Import is not running"
            );
        }

        List<LegacyCustomer> rows = em.createQuery(
            """
            select c
            from LegacyCustomer c
            where c.id > :cursor
              and c.id <= :upper
            order by c.id
            """,
            LegacyCustomer.class
        )
        .setParameter("cursor", job.getLastCommittedId())
        .setParameter("upper", job.getUpperBoundId())
        .setMaxResults(chunkSize)
        .getResultList();

        if (rows.isEmpty()) {
            job.complete();
            em.flush();
            return new ChunkResult(
                0, job.getLastCommittedId(), true
            );
        }

        long maxProcessedId = job.getLastCommittedId();

        for (LegacyCustomer source : rows) {
            NormalizedCustomer target =
                new NormalizedCustomer(
                    source.getId(),
                    source.getFullName().strip(),
                    source.getEmail()
                );

            em.persist(target);
            maxProcessedId = source.getId();
        }

        // Same transaction as target INSERTs.
        job.commitProgress(maxProcessedId, rows.size());

        // Synchronize SQL, NOT yet committed.
        em.flush();

        // Release managed objects at end of chunk.
        // All changes to write have been flushed.
        em.clear();

        // Spring transaction interceptor will commit
        // after the method completes normally.
        return new ChunkResult(
            rows.size(), maxProcessedId, false
        );
    }
}
```

### 8.1. Why is the checkpoint updated in the same transaction?

If all target INSERTs and the checkpoint UPDATE use the same Spring-managed `EntityManager`/transaction/database connection, they form one database transaction:

```text
BEGIN
  SELECT checkpoint ... FOR UPDATE
  SELECT source ... WHERE id > cursor LIMIT N
  INSERT normalized_customer ...
  INSERT normalized_customer ...
  UPDATE import_checkpoint SET last_committed_id = ...
COMMIT
```

If the transaction rolls back, both the INSERTs and the checkpoint update are undone. If commit succeeds, both become durable together.

### 8.2. Why is `em.flush()` here?

`persist()` does not mean every INSERT was sent immediately. Hibernate can hold changes pending in the persistence context and send SQL at flush. Explicit `flush()` surfaces certain errors before the method exits and controls when JDBC batching fires.

However, **`flush()` is not `commit()`**. If the transaction rolls back after flush, the sent SQL must still roll back per database transaction semantics.

### 8.3. Why is `em.clear()` here?

`clear()` detaches entities from the persistence context, avoiding holding too many references/snapshots. Here it is called **after** all INSERTs and the checkpoint update have been flushed, so no pending changes are lost.

Calling `clear()` before flush discards unsynchronized changes and can detach the checkpoint so subsequent updates are not saved. Always control the order.

With small chunks where the transaction ends right after the method, `clear()` is not always required; it illustrates memory-management lifecycle. If flushing/clearing multiple times inside one chunk, account for the checkpoint becoming detached and lazy source entities becoming unusable after clear.

### 8.4. What happens after the method returns?

Under standard Spring proxy transactions, the `@Transactional` advice commits after the target method returns normally and **before the caller receives the completed result**. If commit fails, the caller typically receives an exception instead of a false success.

Do not log "chunk committed" **inside** the method before commit actually occurs. Inside the method, the accurate state is "flushed/ready to commit".

### 8.5. Why is there no single transaction wrapping the entire loop?

The worker processes **one** chunk. Another runner invokes the method repeatedly. Each invocation gets an independent transaction, making checkpoints meaningful after each chunk.

## 9. Orchestrator sits outside the transaction

A runner can execute sequential chunks:

```java
@Component
public class ImportRunner {

    private final CustomerChunkWorker worker;

    public ImportRunner(CustomerChunkWorker worker) {
        this.worker = worker;
    }

    // DO NOT place @Transactional on this method.
    public void run(String jobId) {
        while (true) {
            ChunkResult result =
                worker.processChunk(jobId, 500);

            if (result.finished()) {
                return;
            }

            System.out.println(
                "Committed through source ID "
                    + result.lastCommittedId()
            );
        }
    }
}
```

Here `ImportRunner` and `CustomerChunkWorker` are two distinct Spring beans. Calls to `worker.processChunk(...)` pass through the transaction proxy to open and commit a transaction per chunk.

### 9.1. Pitfall: self-invocation prevents `@Transactional` from working as intended

False expectation:

```java
@Service
public class ImportService {

    public void run(String jobId) {
        while (...) {
            processChunk(jobId); // Internal call this.processChunk.
        }
    }

    @Transactional
    public void processChunk(String jobId) {
        // ...
    }
}
```

In typical Spring AOP proxy configurations, internal calls within the same bean **bypass the proxy**, causing the annotation on the called method not to start a new transaction as intended.

Call across a separate bean, use `TransactionTemplate`, or design explicit transaction boundaries per framework rather than relying on self-invocation.

### 9.2. Pitfall: runner transaction wraps the chunks

If the runner itself is inside `@Transactional`, a chunk method with default `REQUIRED` propagation **joins the outer transaction** instead of starting a new one. Then 100 chunks still commit only once, and checkpoints are not durably persisted after each chunk.

Options:

- Runner has no transaction; worker uses regular `@Transactional`.
- If called from an existing transactional context, consider `Propagation.REQUIRES_NEW` on a proxied bean, while evaluating connection pool and semantic impacts.
- Use `TransactionTemplate` to demarcate each chunk boundary explicitly.

Do not scatter `REQUIRES_NEW` everywhere without understanding connection/lock costs and how the outer transaction remains active.

## 10. Spring `TransactionTemplate`: explicit boundaries in code

If you prefer not to rely on AOP method boundaries, split transactions programmatically:

```java
@Service
public class ImportCoordinator {

    private final TransactionTemplate txTemplate;
    private final ChunkProcessor processor;

    public ImportCoordinator(
            PlatformTransactionManager txManager,
            ChunkProcessor processor) {

        this.txTemplate = new TransactionTemplate(txManager);
        this.processor = processor;
    }

    public void run(String jobId) {
        while (true) {
            ChunkResult result = txTemplate.execute(
                status -> processor.processOneChunk(jobId, 500)
            );

            if (result.finished()) {
                return;
            }
        }
    }
}
```

In this conceptual example, `ChunkProcessor.processOneChunk` must use the persistence context managed by the active transaction manager without starting conflicting transactions. `TransactionTemplate` defaults to `REQUIRED` propagation; if called from an outer transaction, it also joins it. Ensure the runner holds no outer transaction or configure propagation accordingly.

The core point is not "annotations vs template"; it is that **each chunk genuinely commits independently**.

## 11. JDBC batching inside each chunk

Typical Hibernate configuration:

```properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
hibernate.order_updates=true
```

In Spring Boot:

```properties
spring.jpa.properties.hibernate.jdbc.batch_size=50
spring.jpa.properties.hibernate.order_inserts=true
spring.jpa.properties.hibernate.order_updates=true
```

Batching groups INSERTs/UPDATEs with compatible SQL shapes to reduce round trips. Actual statements/batches depend on mappings, driver, flush order, and ID generation strategy.

### 11.1. IDENTITY can restrict insert batching

If an entity uses:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

Hibernate generally needs to INSERT to obtain the database-assigned identity and may not batch INSERTs for that entity as desired. For workloads needing insert batching, consider SEQUENCE with appropriate allocation/optimizer (if supported by DBMS) or source-assigned keys as in the example.

Do not change an ID strategy purely for faster benchmarks if it breaks key design or portability. Measure on the actual DBMS/driver.

### 11.2. Batch size differs from transaction size

`hibernate.jdbc.batch_size=50` does not mean the database commits every 50 records. Commit is governed by the transaction manager.

```text
Transaction chunk: 500 records
JDBC batch:         up to 50 statements
Flush:              end of chunk
Commit:             once after chunk finishes
```

The JDBC driver may execute batches unevenly or other statements may interleave. Never write correctness logic depending on `executeBatch` counts.

### 11.3. Batching with optimistic versioning

When batching UPDATEs on `@Version` entities, Hibernate still needs affected row counts to detect stale updates. Drivers/DBMSs can return varying batch update counts; behavior and certain legacy settings change across Hibernate versions.

Test optimistic locking with integration tests on your actual DBMS/driver, especially after upgrading Hibernate. Never disable version checks just for throughput.

## 12. Periodic flush/clear inside large chunks

If a chunk must process 5,000–10,000 records without holding all managed entities, you can flush/clear on a smaller cadence. However, manage the checkpoint and entity references carefully.

Conceptual pattern:

```java
int flushedSinceLastClear = 0;

for (LegacyCustomer source : sources) {
    entityManager.persist(convert(source));
    flushedSinceLastClear++;

    if (flushedSinceLastClear >= 100) {
        entityManager.flush();
        entityManager.clear();
        flushedSinceLastClear = 0;
    }
}

// Flush remaining pending changes.
entityManager.flush();
```

**Do not copy this snippet verbatim into a method holding a managed checkpoint and then mutate the checkpoint without reloading/reattaching**, because `clear()` detaches both the checkpoint and source entities. You can:

- Use smaller transaction chunks so mid-loop clearing is unnecessary.
- Process only pre-read scalar/DTO source records rather than lazy entities.
- After clear, reload the checkpoint by ID in the same transaction and update it at the end of the chunk.
- Align persistence context and managed objects with flush boundaries.

A mid-chunk `flush()` does not create a committed intermediate checkpoint. If an exception happens later, **the entire chunk transaction rolls back**, including SQL already flushed earlier.

## 13. What fields should a checkpoint store?

A minimal checkpoint table should include:

| Field | Meaning |
|---|---|
| `job_id` | Unique identity of the run |
| `status` | `RUNNING`, `PAUSED`, `FAILED`, `COMPLETED` |
| `last_committed_id` | Source cursor durably committed |
| `upper_bound_id` | Source limit for this run |
| `processed_count` | Number of records successfully written per protocol |
| `version` | Detects concurrent checkpoint updates |

In real products, you can also add:

- `started_at`, `updated_at`, `completed_at`.
- `last_error_code`, `last_error_at`.
- `attempt_count` and `retry_after_at`.
- `worker_id` or `lease_owner`.
- `heartbeat_at`, `lease_expires_at`.
- `source_snapshot_id`/`schema_version`/`transform_version`.
- `failed_count`, `skipped_count`, and audit reason.

Do not dump huge full stack traces into a checkpoint column. Logs/traces can hold details; the checkpoint only needs metadata sufficient for coordination and recovery.

### 13.1. Cursor is position, count is quantity

If source IDs are:

```text
10, 20, 21, 100, 150
```

after three records, the cursor must be `21`, not `3`. `processed_count=3` is only for stats; on resume, query `WHERE id > 21`.

Never use `processed_count` as an OFFSET to resume on a changing source.

## 14. Failure matrix and expected state after recovery

| Failure point | Target writes | Committed checkpoint | Action on rerun |
|---|---|---|---|
| Before chunk starts | None | Old cursor | Run chunk normally |
| After reading source, before persist | No durable writes | Old cursor | Re-read chunk |
| Mid-persist loop before commit | Rolled back with transaction | Old cursor | Retry entire chunk |
| After `flush()` before commit | SQL sent, rolled back on TX failure | Old cursor | Retry entire chunk |
| During `commit()`, client loses connection | **Uncertain** commit or rollback | **Must re-read from DB** | Reload checkpoint, never guess |
| Commit succeeded before runner gets ACK | Both writes and checkpoint committed | New cursor | Read new checkpoint and continue |
| After completion, process crashes | Data committed | `COMPLETED` | Do not rerun job as a new job |

With the same database transaction, committing target and checkpoint is atomic. When the client does not know the outcome, read durable state from the database instead of incrementing a cursor in a local variable.

### 14.1. Do not increment the cursor in RAM and treat it as success

Wrong:

```java
lastProcessedId = source.getId();
entityManager.persist(target);
// Loop finishes then sends "done" message before commit.
```

`lastProcessedId` in Java is only transient state. It does not prove the database committed. If the process dies, it vanishes; if commit fails, that value is wrong.

Checkpoints must be saved and confirmed **inside the target data's transaction**.

## 15. Retries must start at a fresh transaction boundary

After a database error, the current transaction may already be marked rollback-only. Do not catch an exception inside the same `@Transactional` method and continue persisting remaining records as if nothing happened.

Anti-pattern:

```java
@Transactional
public void writeChunk(List<Item> items) {
    for (Item item : items) {
        try {
            entityManager.persist(convert(item));
            entityManager.flush();
        } catch (PersistenceException ex) {
            // Ignore and continue: very dangerous.
        }
    }
}
```

After a constraint/JDBC failure, the Hibernate Session and transaction state may no longer be safe to continue using. In particular, flush exceptions must not be treated as a minor warning to "keep writing the rest".

### 15.1. Safe retry pattern

1. Let the current chunk transaction roll back.
2. Let the exception exit the transactional boundary.
3. Classify the error in the runner.
4. If retryable, back off **outside** the transaction.
5. Open a new transaction.
6. Re-read the committed checkpoint.
7. Re-query source after the cursor.
8. Rewrite the chunk.

Never reuse a failed `EntityManager`/Session or `Predicate`/managed objects from an old transaction in a new retry.

## 16. Classifying transient vs. permanent errors

A practical retry policy must distinguish:

**Likely transient errors:**

- Deadlock victim or serialization failure.
- Lock timeout from contention.
- Temporary connection drop.
- Brief database failover.
- Certain recoverable resource errors.

**Errors unlikely to self-heal by retrying identical data:**

- Unique constraint from broken source/target mapping.
- NOT NULL/foreign-key violation from corrupt data.
- Value exceeding `VARCHAR` length or numeric overflow.
- Bug in transformation logic.
- SQL syntax error.
- Missing table/column or unrun migration.
- A source record violating a business rule.

Never retry every `RuntimeException` indefinitely.

### 16.1. SQLState and vendor codes are only hints

`SQLException` provides `SQLState` and vendor-specific error codes. They help identify deadlocks, serialization failures, or connection issues, yet there is no single portable classifier perfect across all DBMSs/drivers.

For example, SQLState class `40` typically relates to transaction rollback and `08` to connection exceptions per SQLState standards. However, check vendor error codes and framework exception translation; **do not auto-retry every error with that prefix without understanding idempotency**.

A service can leverage Spring's `DataAccessException` hierarchy or a retry library, yet the policy must be tested with the real driver.

## 17. Bounded retries and exponential backoff

Runner pseudo-code with retries:

```java
int maxRetries = 5;
int failures = 0;

while (true) {
    try {
        ChunkResult result =
            chunkWorker.processChunk(jobId, 500);

        failures = 0; // This chunk committed.

        if (result.finished()) {
            break;
        }
    } catch (RuntimeException ex) {
        if (!retryPolicy.isRetryable(ex)
                || failures >= maxRetries) {
            throw ex;
        }

        failures++;

        Duration delay =
            retryPolicy.backoffWithJitter(failures);

        sleeper.sleep(delay); // OUTSIDE transaction.
    }
}
```

`retryPolicy` and `sleeper` are application components to implement; the example illustrates control flow, not built-in Hibernate APIs.

Include:

- Maximum retry count.
- Capped exponential backoff.
- Jitter so workers do not retry in lockstep.
- Total job or per-chunk timeouts.
- Cancellation/PAUSED state.
- Metrics for retries and failures.

**Do not sleep while holding a transaction and database locks**, whenever avoidable.

### 17.1. Why reset `failures = 0` after a successful chunk?

Retry count should apply to a single chunk/consecutive failure streak. A long job may hit occasional transient failures; historical errors should not accumulate to unjustly reject the fifth retry near the end of the job.

Conversely, if the same chunk fails permanently repeatedly, the classifier must stop early rather than letting the runner spin endlessly.

## 18. "Commit outcome unknown": when idempotency is mandatory

Suppose the application calls `commit()`, the database commits, yet the network drops before the client receives the response.

The client sees an exception. The danger is not knowing whether to rewrite the chunk.

With **target and checkpoint in the same transaction**, you can resolve this as follows:

1. Discard the failed Session/connection.
2. Open a new transaction/session.
3. Read `ImportCheckpoint` from the primary database with a consistent read policy.
4. If the cursor advanced, both checkpoint and target committed together.
5. If the cursor did not advance, the chunk was not confirmed; retry from the old cursor.
6. If database state cannot be verified, hold the job for investigation rather than writing blindly.

If the database has read replica lag, avoid judging commit outcome solely from a lagging replica. Read from an appropriately consistent source, usually the primary or reliable read-your-writes routing.

### 18.1. Do not rely on worker response as the sole checkpoint

If a message queue/HTTP runner misses an ACK, it may redeliver the request. Durable checkpoints and idempotent target keys must be the self-protection mechanism, not merely a `processed=true` variable at the caller.

## 19. Idempotency: repeating without extra side effects

An operation is idempotent if repeating the same input yields the same business effect as running it once.

In the example:

```sql
normalized_customer.source_id BIGINT PRIMARY KEY
```

One source ID maps to one target row. Yet a **unique constraint does not automatically turn a repeated `persist()` into success**: a second INSERT usually throws a duplicate-key exception and rolls back the chunk. It prevents duplicate data, but does not ensure smooth replays.

Options:

### 19.1. Rely on atomic checkpoints for the same job

If each chunk commits target + cursor in the same transaction, retrying **the same job ID** after an uncertain outcome reads the updated checkpoint and skips resending the already-committed chunk. In the standard flow, no duplicate INSERTs occur during replay.

This is the simplest design when source/target/checkpoint share a database and only one valid writer owns the job.

### 19.2. Use upsert by business key

If a job may rerun from the beginning or multiple jobs overlap in scope, write using a stable key:

```sql
-- PostgreSQL example; not portable verbatim.
INSERT INTO normalized_customer (
    source_id, display_name, email
)
VALUES (:id, :name, :email)
ON CONFLICT (source_id)
DO UPDATE SET
    display_name = EXCLUDED.display_name,
    email = EXCLUDED.email;
```

Upsert makes the operation more repeatable **if** mapping is deterministic, there are no hidden side effects, and update semantics match application intent.

MySQL, SQL Server, Oracle, and other DBMSs have their own syntax/edge cases. Do not paste `ON CONFLICT` into HQL/JPA assuming Hibernate standardizes it across every DBMS.

### 19.3. Use a dedup/processed ledger table

You can store:

```sql
CREATE TABLE processed_record (
    job_id VARCHAR(100) NOT NULL,
    source_id BIGINT NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (job_id, source_id)
);
```

A ledger helps when each record has independent status or when a chunk contains items already processed under an at-least-once protocol. However, the ledger must update atomically with the target effect or pair with compensation/outbox rules; a separately committed "processed" table does not guarantee correctness.

### 19.4. Do not run `find()` before every INSERT just out of fear of duplicates

```java
if (em.find(NormalizedCustomer.class, sourceId) == null) {
    em.persist(new NormalizedCustomer(...));
}
```

This adds N extra SELECTs, leaves a race between check and insert, and hurts throughput. Use only when semantics and workload warrant it; uniqueness/upsert/atomic checkpoints are usually easier to prove.

## 20. Idempotency with updates and deletes

Batch jobs do not only INSERT. For UPDATEs, ask:

- Does the update **assign a fixed state** or **increment/decrement a value**?
- If rerun, will the result change a second time?
- Are there triggers or audits logging extra events?
- Is there an optimistic version guard?

Relatively idempotent example:

```sql
UPDATE purchase_order
SET status = 'ARCHIVED'
WHERE id = :id
  AND status = 'CANCELLED';
```

After the first pass, the record is no longer CANCELLED, so a rerun affects 0 rows. Audit triggers or business events, however, can complicate overall semantics.

**Non-idempotent** example:

```sql
UPDATE account
SET balance = balance + 100
WHERE id = :id;
```

Running twice adds 200. To guarantee adding only once, an idempotency key/transaction ledger or dedicated protocol is needed. You cannot rely on simple checkpoints if side effects commit separately.

DELETEs also require checking foreign keys, soft deletes, auditing, and cascades. Rerunning DELETE may affect 0 rows, yet you must still distinguish "already deleted properly" from "ID never existed".

## 21. When checkpoint and target reside in two systems

A common scenario:

```text
Source:     Kafka / S3 / REST API / DB A
Target:     DB B
Checkpoint: Redis / file / DB C
```

No single local database transaction spans all systems. Then:

- Committing target then updating checkpoint can crash in between.
- Updating checkpoint then committing target can skip data.
- Writing a local filesystem checkpoint is not atomic with a database commit.
- Publishing an external message inside a transaction can happen even if the database transaction rolls back.

### 21.1. Distinguishing guarantees

| Design | Typical guarantee |
|---|---|
| Target + checkpoint in same DB transaction | Atomic commit within that DB |
| Target DB and external checkpoint, no coordination | Failure window between the two writes |
| At-least-once + unique/upsert/ledger | Can achieve duplicate-free effect with proper operation design |
| Transactional outbox + idempotent consumer | Reduces dual-write risk and supports replay |
| Distributed transaction/XA | Can provide cross-participant atomicity when implemented properly, with its own cost and limits |

Do not label the entire job "exactly-once" if you only proved "each chunk has one DB transaction". End-to-end exactly-once also depends on source delivery, target effects, outbox, consumers, and external systems.

### 21.2. Transactional outbox for external side effects

If writing target must publish an event, avoid:

```java
em.persist(target);
emailService.sendWelcomeEmail(...); // External non-DB side effect.
```

If the transaction rolls back after the email is sent, retrying may send the email again.

Typical alternative:

1. In the same transaction, write target and an **outbox event** with an idempotency key.
2. Commit the transaction.
3. An independent dispatcher sends the outbox event.
4. The consumer processes idempotently/deduplicates by event ID.
5. Mark delivery status with dedicated retries.

An outbox closes the dual-write gap at the source, yet **does not make consumer delivery exactly-once by itself**: consumers still need idempotency for potential redeliveries.

## 22. Concurrent workers: preventing duplicate chunk processing

If two workers simultaneously read checkpoint `last=500` and both process `501..1000`, they can write duplicates or contend.

In the `processChunk` example, each worker uses:

```java
ImportCheckpoint job = em.find(
    ImportCheckpoint.class,
    jobId,
    LockModeType.PESSIMISTIC_WRITE
);
```

This requests an appropriate lock on the checkpoint row during the transaction. A second worker must wait or receive a lock timeout depending on DBMS/isolation.

### 22.1. One checkpoint row serializes one job

This is a simple, solid design for a job with a single cursor:

- Only one worker executes the cursor-advancing chunk at a time.
- Does not parallelize a single job across multiple concurrent workers.
- Different jobs can still run concurrently.
- Keep chunks short to avoid holding the lock long.

To parallelize within one job, switch to a **partition/range claim** model or per-item ledger with individual status, rather than one global cursor.

### 22.2. Partitioning by ID range

Example:

```text
Worker A: ID 1..10000
Worker B: ID 10001..20000
Worker C: ID 20001..30000
```

Each partition has its own checkpoint:

```text
(job_id, partition_id, last_committed_id, status)
```

Within each partition, the cursor advances independently. When aggregating results or marking the whole job COMPLETED, ensure all partitions finished with no unresolved error records.

### 22.3. Claim queues with leases

Another pattern stores work items/ranges with `READY`, `CLAIMED`, `DONE`, `FAILED` and a lease expiration.

Some DBMSs support `FOR UPDATE SKIP LOCKED` so multiple workers claim work without colliding. However, syntax, fairness, and semantics depend on DBMS/dialect.

An expired lease can allow an item to be reclaimed while the old worker is still running. Thus **leases do not replace idempotency**; workers need fencing/version checks or target-side protection against replay.

## 23. Checkpoints and `FAILED`/`PAUSED` states

When a chunk fails, that transaction should roll back, leaving the cursor unchanged. To mark the job `FAILED` or record the final error, that status write must happen in a **separate transaction** after the chunk fails.

Example flow:

```text
Chunk TX:
    -> INSERT/UPDATE target
    -> error
    -> ROLLBACK

Runner:
    -> classify error
    -> if retries exhausted:
         open new TX
         read/lock checkpoint
         update FAILED + error summary
         COMMIT
```

If you try setting `job.status=FAILED` **inside the rolled-back transaction**, the status change also rolls back, leaving `RUNNING` in the database.

### 23.1. Do not blindly mark FAILED when other workers exist

Before updating to FAILED in a new transaction, verify checkpoint version/status and ownership. Another worker might have committed the next chunk. Prevent an old failed runner from overwriting a COMPLETED job with `FAILED`.

### 23.2. PAUSED should happen at chunk boundaries

If an operator requests a pause:

1. Persist the PAUSE request via a synchronized state/flag.
2. Let the currently executing chunk finish or roll back safely.
3. Do not start a new chunk after observing PAUSED.
4. Preserve the committed checkpoint.
5. On resume, inspect the state and continue from the cursor.

Never use `Thread.stop()` or arbitrarily kill database transactions as a normal pause mechanism.

## 24. Poison records: never retry a bad row forever

Suppose source ID 847 has an email exceeding the column limit. Chunk `501..1000` repeatedly fails on that record. Retrying the whole chunk endlessly stalls the job.

Handling strategies:

1. **Fail-fast:** halt the job, report the source ID/constraint, require data repair before resuming.
2. **Quarantine:** move the failing record to a reject/parking-lot table with reason and audit; advance the cursor only when business policy allows skipping records.
3. **Split chunk:** shrink the chunk to isolate the offending record, then handle separately.
4. **Data repair:** fix input or mapping, rerun from the old checkpoint.
5. **Manual approval:** for financial/legal data, never auto-skip a record merely because it threw an error.

### 24.1. "Skipping and advancing the cursor" can lose data

If ID 847 fails and the job sets `last_committed_id=1000` without storing record 847's disposition, future `id > 1000` queries will never revisit it.

If skipping is allowed, there must be a **durable reject record/ledger** and clear semantics:

```text
source_id=847
status=QUARANTINED
reason=EMAIL_TOO_LONG
retry_policy=MANUAL_REVIEW
```

A checkpoint meaning "resolved through ID 1000" then covers records that succeeded **or were durably exception-handled per contract**; never equate it with "all targets inserted".

### 24.2. Do not keep a broken transaction to "save individual records"

After a `PersistenceException` from flush or a JDBC constraint failure, the Session/transaction may no longer be safe to continue. To isolate errors, roll back the chunk and execute in **new transactions** of smaller size.

## 25. Workloads changing while the job runs

When the source is updated during execution, a one-way keyset cursor can miss updates to IDs it already passed.

Example:

```text
T0: ID 10 status=NEW; job already processed ID 10.
T1: ID 10 changes to status=PAID.
T2: job is at cursor ID 500 and never revisits ID 10.
```

If the job requires "state as of start time", you need a verifiable source snapshot. If the job requires "all continuous changes", a source-ID cursor is insufficient; use CDC, an event log, or version/update-sequence tracking.

### 25.1. Snapshotting via a staging table

You can materialize the work-item list at job start:

```sql
CREATE TABLE import_work_item (
    job_id VARCHAR(100) NOT NULL,
    source_id BIGINT NOT NULL,
    source_version BIGINT,
    status VARCHAR(24) NOT NULL,
    PRIMARY KEY (job_id, source_id)
);
```

Storing only IDs freezes the **list of IDs**, not each record's contents. If contents as of T0 are needed, snapshot payloads or use an appropriate database snapshot/temporal version.

### 25.2. New data arriving past the upper bound

Normal policy:

- The current job processes only data up to `upperBoundId`.
- The next job takes the range above the upper bound.
- Ensure the gap between two jobs neither drops nor duplicates records, even if source IDs are allocated out of commit order.

If the database allocates IDs before commit and transactions commit out of order, `MAX(id)` may not reflect a contiguous committed-prefix boundary. For strict correctness, use a change sequence/commit log or work-item snapshot rather than relying solely on ascending IDs.

## 26. Transaction isolation and source data

Isolation level affects which rows each chunk sees:

- `READ_COMMITTED`: each query can see newly committed state between chunks, depending on DBMS.
- `REPEATABLE_READ`: the snapshot can stay stable within **one transaction**, yet each chunk is a separate transaction.
- `SERIALIZABLE`: stronger protection in some workloads, yet can increase contention/serialization failures.
- Snapshot isolation has DBMS-specific details and anomalies.

You cannot simply set `REPEATABLE_READ` on each chunk and claim the whole job sees one consistent snapshot over several hours. Multi-transaction snapshots require a dedicated source-data protocol.

### 26.1. Do not hold one long transaction just to keep a snapshot

Holding a transaction for hours just for a consistent snapshot can inflate MVCC bloat, locks, and recovery costs. If business logic needs a long-lived snapshot, consider exporting snapshot data to staging/object storage or using dedicated DB features and processing in chunks.

## 27. Hibernate `StatelessSession` and batch writes

Hibernate also offers `StatelessSession` for certain bulk/streaming workloads. It differs from standard `Session`:

- No normal persistence context in the same sense.
- Does not manage dirty checking/first-level cache like stateful Session.
- Different lifecycle, association, cascading, and cache semantics.
- Specialized insert/update/delete APIs depending on Hibernate version.

Conceptual example:

```java
try (StatelessSession session =
        sessionFactory.openStatelessSession()) {

    Transaction tx = session.beginTransaction();

    try {
        for (NormalizedCustomer target : chunk) {
            session.insert(target);
        }

        tx.commit();
    } catch (RuntimeException ex) {
        tx.rollback();
        throw ex;
    }
}
```

This is a conceptual direction, **not a direct drop-in replacement inside the `EntityManager` checkpoint code**. To preserve atomicity, checkpoint and target must flow through the **same explicitly coordinated transaction/connection**. `StatelessSession` APIs, batching, and callback semantics vary by Hibernate series; check the exact Javadoc for your version.

If the application needs cascades, entity listeners, dirty checking, or complex relationships, stateful `Session`/`EntityManager` may fit better. Never pick StatelessSession solely because its name sounds "lightweight" while ignoring correctness.

## 28. Bulk HQL/Criteria UPDATEs must also be split into transactions

For bulk UPDATEs, you can use:

```java
int affected = entityManager.createQuery(
    """
    update PurchaseOrder o
    set o.status = :next
    where o.id >= :fromId
      and o.id < :toId
      and o.status = :current
    """
)
.setParameter("next", OrderStatus.ARCHIVED)
.setParameter("current", OrderStatus.CANCELLED)
.setParameter("fromId", fromId)
.setParameter("toId", toId)
.executeUpdate();
```

Bulk DML can handle many rows in one SQL statement, yet:

- Does not run per-entity lifecycle/dirty checking like managed entity setters.
- Does not auto-increment `@Version` normally unless using specific extensions/rules.
- Persistence context may become stale.
- Target updates must coordinate with the checkpoint in the same transaction.
- Must define what `affected` means if status predicates changed.
- One SQL UPDATE across millions of rows is still a giant transaction unless split by ranges.

### 28.1. Range cursors for bulk SQL

A bulk update job can store `lastRangeEnd` and update one range per transaction:

```text
[1, 10001)
[10001, 20001)
[20001, 30001)
```

However, a range-based checkpoint must track **completed ranges**, not necessarily affected row counts. If IDs have gaps, the range is still resolved; if the source mutates concurrently, apply range-capture policies as discussed earlier.

## 29. Avoid external side effects inside chunk processing transactions

Source → target transformation should be as deterministic as possible:

```java
NormalizedCustomer convert(LegacyCustomer source) {
    return new NormalizedCustomer(
        source.getId(),
        source.getFullName().strip(),
        source.getEmail()
    );
}
```

Avoid inside the same function:

```java
NormalizedCustomer convert(LegacyCustomer source) {
    paymentGateway.charge(source.getId()); // Unsafe on retry.
    sendEmail(source);                      // Does not roll back with DB.
    return ...;
}
```

If external API interactions are required, use idempotency keys, an outbox, or Saga/compensation per semantics. A database rollback cannot recall an already-sent email or payment.

### 29.1. Transform duration affects locks

If transformation requires slow API calls, holding `PESSIMISTIC_WRITE` on the checkpoint during network calls blocks other workers and prolongs the transaction.

You can separate:

1. Claim source range in a short transaction.
2. Perform slow transformations outside the transaction.
3. Write results + mark claim complete in a short transaction.
4. Use leases/fencing/idempotency to handle crashes between claim and completion.

This design is more complex than a single checkpoint; use it only when the workload demands it.

## 30. Choosing chunk size empirically

There is no single universal chunk size for every system. Balance:

- Number of transactions/round-trips.
- Lock hold duration.
- Persistence context size.
- Statements per JDBC batch.
- Memory and GC.
- Rollback latency after errors.
- Work re-execution cost on retry.
- Database load and connection pool pressure.

Experimental options:

| Chunk size | Pros | Risks |
|---:|---|---|
| 10–50 | Fast rollback, low memory | High commit overhead |
| 100–500 | Usually an easy-to-measure starting point | Must tune batch/flush appropriately |
| 1,000–5,000 | Fewer commits | Longer locks, higher memory/rollback cost |
| 10,000+ | Can suit specialized bulk SQL | Easily becomes a giant transaction, hard to recover |

These ranges are illustrative, not fixed optimal thresholds. For payloads with huge LOBs/JSON, a chunk of 50 can already be heavy; for an indexed SQL range UPDATE, 5,000 rows can be very light.

### 30.1. Rule for starting measurements

Set an operational target for **single-chunk duration**—e.g., keeping transactions from holding locks too long—then adjust size by p95, rows/bytes, and rollback cost. If sharing the database with online traffic, prefer smaller chunks to minimize contention.

## 31. Tracking progress meaningfully

A dashboard should display:

- `jobId` and status.
- Cursor/upper watermark.
- Source records resolved.
- Succeeded, failed, and quarantined counts.
- Throughput (records/s) and chunk latency p50/p95.
- Retry counts by error category.
- Last commit timestamp.
- Transaction commit/rollback counts.
- JDBC batch executions and SQL statement counts.
- DB CPU/IO, lock waits, connection pool waits.
- Time since last checkpoint.

### 31.1. Do not divide cursor by upper bound for percentage if IDs have gaps

If source IDs have large gaps:

```text
Source IDs = 1, 1000, 5000
UpperBoundId = 5000
Cursor after 2 records = 1000
```

`cursor / upperBound` = 20%, yet 2/3 of source records are already done. For accurate record-based progress, snapshot/count the source set or total framed work items and define how updates are reflected if the source changes.

### 31.2. Update progress metrics after commit

If the system emits "committed 500 records" metrics before transaction commit, dashboards will misreport on rollback. Place confirmed progress metrics outside the transactional method after it returns successfully, or read from committed database checkpoints.

Attempt metrics and confirmed progress metrics can be tracked separately to diagnose retries.

## 32. Stopping and resuming after deploy/crash

When the process restarts:

1. Find `RUNNING` or `PAUSED` jobs per orchestration policy.
2. Check whether another worker already owns the job.
3. Read the durable checkpoint from the database.
4. Verify transform logic/schema version compatibility with the in-flight job.
5. Restore retry state/leases if applicable.
6. Open a new transaction for the next chunk.
7. Loop until the upper bound or an unrecoverable error.

Do not generate a new job ID on every restart if the goal is **resuming the same run**; creating a new job can cause duplicate target writes or reprocess old ranges.

### 32.1. Versioning transformations

Suppose a job wrote 500 records using `normalizeName V1`, then a deploy updates logic to V2. Resuming at ID 501 mixes two transform formats in the target.

A production design must specify whether:

- The job keeps the transform version pinned at start.
- Or migrates/reprocesses committed portions via idempotent upsert.
- Or halts the old job and runs a new job against a separate snapshot.

Storing `transform_version`/`schema_version` in the checkpoint and rejecting incompatible resumes is a useful safeguard.

## 33. Crucial test: rollback must not advance the checkpoint

An integration test using a real DBMS can deliberately inject a failure mid-chunk:

```java
@Test
void failedChunkRollsBackWritesAndCheckpoint() {
    String jobId = "test-failure";

    // Arrange: seed source, checkpoint=0.
    // Act: worker throws exception after some persists
    //      but before commit.
    assertThrows(
        RuntimeException.class,
        () -> failingWorker.processChunk(jobId, 100)
    );

    // Assert in a new persistence context/transaction:
    // - No target rows from the failed chunk.
    // - lastCommittedId is still 0.
}
```

What must be verified is **committed database state**, not managed object values lingering in the test context.

### 33.1. Do not let an outer test transaction skew measurements

Many Spring tests annotate the test method with `@Transactional` and roll back at test end. If the outer test transaction causes a `REQUIRED` worker to join the same transaction, you are not actually testing per-chunk commits.

Design test runners without an outer transaction, use `TransactionTemplate`, or inspect via a fresh transaction; if using `REQUIRES_NEW`, verify proxy invocation is configured properly.

### 33.2. Test after `flush()` but before commit

Inject an exception after `em.flush()` has sent SQL. Expect both target and checkpoint to roll back. This catches the "flush = commit" misconception.

## 34. Testing commit success when ACK is lost

Simulate the scenario where the chunk transaction commits, yet the runner misses the ACK or crashes right after commit.

How to test:

1. Run one chunk successfully.
2. Observe the checkpoint from another transaction.
3. Simulate the runner losing knowledge of the prior result.
4. Call `processChunk(jobId, size)` again.
5. Verify it resumes from the committed cursor without re-inserting the previous chunk.
6. Verify total target rows and `processed_count` are accurate.

If source IDs are 1..1000 and chunk size is 500:

```text
After commit #1: checkpoint=500, target rows=500
Retry due to lost ACK:
    query WHERE id > 500
    -> processes 501..1000
```

This scenario differs from pre-commit rollback, yet atomic checkpoints distinguish both cleanly by reading database state.

## 35. Concurrency test with two workers

Have two workers invoke `processChunk(jobId, 500)` nearly simultaneously:

- With proper checkpoint locking, both transactions must not commit range 1..500 together.
- One worker may wait on the lock, then see cursor=500 and process the next range.
- On lock timeout, the retry policy must open a fresh transaction.
- Target unique keys catch unexpected duplicates.

Verify:

```text
Unique Target IDs: 1..1000
Checkpoint: 1000
Processed count: 1000
No duplicates/skips
```

Method call count does not equal successful chunk count; measure durable commits. Use a large enough fixture and synchronization barriers in integration tests to deliberately provoke races.

## 36. Testing poison records and quarantine

Suppose ID 87 has an email exceeding the column limit.

The test must verify:

1. The chunk containing ID 87 rolls back completely.
2. The cursor does not advance past ID 87.
3. Bounded retries do not loop indefinitely.
4. The runner classifies it as a permanent failure.
5. Under a fail-fast policy, the job transitions to FAILED in a separate transaction.
6. Under a quarantine policy, the failing record is durably saved with reason/identity.
7. The cursor never advances unless the record was written or exception-handled under official policy.
8. After data repair, resuming does not duplicate earlier records.

Never write a test that only asserts an exception while ignoring checkpoint state.

## 37. Testing correctness when the source has gaps or mutates

Fixture:

```text
Source IDs: 1, 2, 10, 100, 1000
Chunk size: 2
Upper bound: 1000
```

Expected checkpoints:

```text
Chunk 1 -> 2
Chunk 2 -> 100
Chunk 3 -> 1000
Chunk 4 -> COMPLETED
```

Final `processed_count` is 5, not 1000.

If the source receives INSERTs/UPDATEs during execution, tests must reflect the chosen policy:

- ID-based high watermark.
- Staging snapshot.
- CDC.
- Mutations disallowed during active job.

You cannot let the source mutate arbitrarily while expecting a simple cursor to provide a consistent snapshot.

## 38. Common bugs and troubleshooting

| Symptom | Common cause | Resolution |
|---|---|---|
| One error rolls back a million rows | Single transaction wrapping whole job | Split commits per chunk |
| Heap climbs every chunk | Session/persistence context retains entities | Separate TX, appropriate flush/clear |
| SQL shows many individual INSERTs | Batching disabled or IDENTITY limits batching | Check JDBC batching, identifier strategy |
| Cursor advanced yet target lacks rows | Checkpoint written in different transaction | Atomic target+checkpoint; fix protocol |
| Target has rows yet cursor stayed old | Separate commits/lost ACK | Reload checkpoint, idempotency/upsert |
| Retry triggers duplicate key | Rewriting already-committed work or new job | Stable key, atomic checkpoint, upsert when needed |
| DB error then continuing in same Session | Transaction/Session already broken | Roll back and open fresh transaction |
| `@Transactional` fails to split chunks | Self-invocation or outer TX | Separate proxy bean / TransactionTemplate |
| Chunks deadlock continuously | Lock contention or lock order | Shrink size, bounded retries, check indexes/order |
| One bad record stalls entire job | Poison record | Quarantine/fail-fast/split chunk per policy |
| Multiple workers process same cursor | Checkpoint not locked/claimed | `PESSIMISTIC_WRITE`, partitions, lease/fencing |
| Pagination skips records | OFFSET on changing source | Stable keyset cursor or snapshot |
| Job never finishes | No upper bound / mutating source | Lock down watermark/snapshot |
| Percentage progress is wrong | Cursor ID treated as count | Track count/total work items separately |
| Restart alters output mid-job | Transform version changed | Pin version or controlled reprocessing |
| Duplicate emails/payments | Non-transactional side effects | Outbox/idempotency keys/consumer dedup |
| Batch UPDATE leaves entities stale | Bulk DML bypasses context state | Appropriate flush/clear/refresh |
| Completed flipped back to FAILED | Late status write from old runner | Lock/version/ownership check when updating status |

## 39. Pre-production operational checklist

A batch write job must answer:

- [ ] What are the chunk unit and transaction boundaries?
- [ ] Where does the transaction actually commit?
- [ ] Is any outer transaction accidentally wrapping the chunks?
- [ ] Is the checkpoint committed atomically with target effects?
- [ ] Is the cursor a unique, stable, ordered key?
- [ ] Is there an appropriate upper watermark/snapshot?
- [ ] If source IDs have gaps, does the cursor still work properly?
- [ ] If the source mutates after the job starts, are semantics defined?
- [ ] Are unique/idempotency keys protecting against duplicate writes?
- [ ] After an unknown commit outcome, is durable state reloaded?
- [ ] Do retries run only in fresh transactions with bounded backoff/jitter?
- [ ] Is there a clear policy for permanent/poison record errors?
- [ ] Is there protection against two workers claiming the same chunk?
- [ ] Are pause/cancel/restart/versioned transforms handled?
- [ ] Do non-database side effects use an outbox/idempotency protocol?
- [ ] Have JDBC batch size, flush interval, and chunk size been benchmarked?
- [ ] Are SQL statements, rows, heap, lock waits, throughput, and retries monitored?
- [ ] Have rollback after flush, lost ACK, concurrent workers, and poison records been tested?
- [ ] Have tests run on the exact DBMS/driver/Hibernate version of production?

Never mark all items passed just because a `persist()` loop succeeded on a tiny test dataset.

## 40. Lab A — Splitting 2,350 records into transactions

Suppose source has IDs 1..2350, chunk size 500. The job uses the same database transaction for target and checkpoint.

**Questions:**

1. How many chunks contain data?
2. What is the cursor after each chunk?
3. If the third chunk rolls back, what is the committed cursor value?
4. Why does `flush()` inside chunk three not advance the checkpoint?
5. If the runner retries chunk three, where should it read from?

**Suggested answers:**

- 5 chunks contain data: 500, 500, 500, 500, 350.
- Cursor after each chunk: 500, 1000, 1500, 2000, 2350.
- If chunk three rolls back, the cursor remains 1000.
- Flush does not commit; target and checkpoint roll back together with the transaction.
- Retry reads `id > 1000`, up to 500 records.
- If logic marks COMPLETED only when a query returns empty, there will be one final empty chunk invocation to transition status.

## 41. Lab B — Spotting bugs in checkpoint design

Code:

```java
void processChunk(List<SourceRow> rows) {
    checkpointRepository.saveLastId(
        rows.get(rows.size() - 1).id()
    );

    for (SourceRow row : rows) {
        targetRepository.insert(convert(row));
    }
}
```

Assume `saveLastId` and `insert` each run in their own transaction or auto-commit.

**Questions:**

1. If the 200th target INSERT fails, how is data lost on resume?
2. Why is ordering "write target first, checkpoint second" still insufficient across two separate transactions?
3. How do you fix it within one database?
4. How do you handle checkpoint and target living in two separate systems?

**Suggested answers:** Put target writes + checkpoint update into the same database transaction. If atomic cross-system commit is impossible, use stable idempotency keys, upsert/ledgers, outbox/inbox, or verified replay protocols. Never advance checkpoints based only on iterated item counts.

## 42. Lab C — `@Transactional` and self-invocation

Application:

```java
@Service
class JobService {

    void run() {
        for (...) {
            processChunk(); // Internal call.
        }
    }

    @Transactional
    void processChunk() {
        // Persist 500 entities.
    }
}
```

**Questions:**

1. Does the annotation reliably create a new transaction per call?
2. What happens if `run` is also annotated `@Transactional`?
3. Name two fixes that do not rely on self-invocation.
4. When should `REQUIRES_NEW` be considered?

**Hints:** Spring AOP proxies can be bypassed on internal calls. Extract a chunk worker bean or use `TransactionTemplate`. Ensure the runner holds no outer transaction; use `REQUIRES_NEW` deliberately when an independent transaction is required and its costs are understood.

## 43. Lab D — Designing deadlock retries

A chunk deadlocks three times yet succeeds on the fourth attempt.

**Questions:**

1. Should you retry inside the transaction that deadlocked?
2. Why back off outside the transaction?
3. How do you distinguish a deadlock from a duplicate-key error?
4. If commit outcome is uncertain due to a connection drop, what do you do before replaying?
5. After a chunk succeeds, should the retry count reset?

**Hints:** Roll back, open a fresh transaction, use a SQLState/vendor-code classifier, and bounded exponential backoff with jitter. Under commit uncertainty, reload the checkpoint from the database before deciding the next chunk.

## 44. Lab E — Emitting external events after a batch

A customer import job needs to publish a `CustomerImported` event to a message broker.

**Requirements:**

1. Identify the failure window if calling the broker right after `persist` before DB commit.
2. Identify the failure window if committing DB first and then calling the broker.
3. Propose a transactional outbox.
4. Specify a stable event ID/idempotency key.
5. Explain why consumers may still receive the same event multiple times.

**Hints:** Write target + outbox event in the same transaction. Dispatchers may retry sending; consumers use event IDs for dedup/idempotent processing. An outbox does not guarantee single network delivery.

## 45. Lab F — Resuming via composite cursor

The source is read by `(created_at, id)` with many records sharing identical timestamps.

**Requirements:**

1. Write the proper keyset condition for ascending order.
2. Store both timestamp and ID in the checkpoint.
3. Explain why storing only timestamp can skip records sharing the same timestamp.
4. Explain why mutating `created_at` after the cursor passed can still cause issues.
5. Propose a staging snapshot if the source must change concurrently.

Illustrative condition:

```sql
WHERE created_at > :last_time
   OR (
       created_at = :last_time
       AND id > :last_id
   )
ORDER BY created_at, id
```

If using a composite high watermark, bound the key pair with a matching upper condition. Execute on the target DBMS and verify null ordering/time precision.

## 46. Summary

Transaction splitting, checkpointing, and retries are a **data consistency** design, not merely a throughput optimization.

Principles to remember:

1. **Split jobs into small chunks**, each in an independent transaction.
2. **Distinguish JDBC batch, flush interval, and transaction chunk size.** They optimize different layers.
3. **Advance checkpoints only when target effects commit successfully**; ideally in the same DB transaction whenever possible.
4. **Flush is not commit**. Rolling back after flush must undo both target writes and the checkpoint.
5. **The runner sits outside transactions**, while the chunk worker is invoked across a real transaction boundary (proxy or template).
6. **Resume using stable keyset cursors**, never OFFSET/processed counts on volatile sources.
7. **Frame the source with an upper watermark or snapshot**, recognizing that an ID watermark is not a full snapshot.
8. **Retry in fresh transactions**, with error classification, backoff, retry caps, and poison-record policies.
9. **When commit outcome is unknown, re-read the durable checkpoint** instead of guessing or incrementing an in-RAM cursor.
10. **Idempotency differs from unique constraints**: uniqueness blocks duplicates, while smooth replays need proper cursor protocols/upserts/ledgers.
11. **Do not run arbitrary external side effects inside DB transactions**; use outboxes and idempotent consumers where needed.
12. **Multiple concurrent workers require locks/claims/partitions**, and leases do not replace fencing/idempotency.
13. **Mutable sources require snapshot/CDC policies** if point-in-time accuracy is required.
14. **Test crashes at multiple points**, including after flush, during commit, after commit before ACK, and under competing workers.
15. **Track progress from committed checkpoints**, not from records just iterated in RAM.

When target and checkpoint commit atomically per chunk, Hibernate can process massive volumes while cleanly recovering from rollbacks or restarts. In distributed systems, extend this foundation with idempotency and reliable delivery protocols. Success is not merely "writing fast", but **being provably resumable: skipping nothing and creating no duplicate side effects outside the business contract**.
