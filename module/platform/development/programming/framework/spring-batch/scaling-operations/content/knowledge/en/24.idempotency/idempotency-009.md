# Partition-Scoped Idempotency Keys

## 1. The problem: the same partition can execute multiple times

In the **Idempotency** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, we scale Spring Batch for high-volume workloads using multi-threaded steps, parallel steps, partitioning, and distributed models. When running sequentially once, it is easy to assume each record is processed once. At scale, however, **retries, rollbacks, process crashes, restarts, timeouts, and broker redeliveries** can all cause the same unit of work to be retried.

Suppose a manager splits 8 million invoices into 16 partitions. Worker A processes `partition07`, commits 120 chunks, and loses connectivity right before sending back its result. The manager only sees a missing reply; the broker may redeliver the request to Worker B. If Worker B starts over or resumes from a stale checkpoint, the system can:

- Write the same invoice into the target table twice.
- Credit a balance twice when logic executes `UPDATE balance = balance + amount`.
- Send two emails or initiate two payments for a single event.
- Falsely mark a partition `COMPLETED` from an old reply while a new attempt is running.
- Drop records if a partition is marked "processed" **before** business transactions commit.

A **partition-scoped idempotency key** is a stable key identifying **the same logical slice of work** across redeliveries or retries. However, **a partition key alone does not protect every item inside the partition**. To stay safe when a worker can crash after partial commits, distinguish at least **three identity layers**:

1. **Partition identity**: which logical slice of work is being assigned?
2. **Attempt/owner identity**: which process is currently authorized to work on this slice?
3. **Business effect identity**: which side effect must happen only once in domain terms?

> **Core rule:** The partition key must **remain unchanged across retries/restarts of the same work**, whereas attempt/lease tokens must **change when ownership transfers**. Meanwhile, business item keys must block duplicate side effects even if an item is accidentally routed to another partition.

### Learning objectives

After this lesson, you will be able to:

- Define the scope and structure of a stable `partitionKey`, avoiding per-execution IDs.
- Distinguish `JobInstance`, `JobExecution`, `StepExecution`, message IDs, and business idempotency keys.
- Design restartable partition manifests, partition names, and `ExecutionContext`s.
- Use unique-constrained deduplication/ledger tables to prevent re-applying business effects.
- Explain atomic transactions pairing **ledger inserts** and **business writes**.
- Design claim/lease/fencing for multi-JVM partitions, understanding heartbeat limitations.
- Configure Spring Batch 5.x local partitioning alongside an idempotent JDBC writer.
- Analyze pre/post-commit crashes, lost replies, overlapping partitions, and duplicate launches.
- Measure duplicate rates, contention, throughput, and retries/restarts, and verify correctness via fault injection.

## 2. What is idempotency, and at which layer does "once" apply?

An operation `F` is idempotent when applying the same request multiple times yields **an effective state equivalent to applying it once**:

\[
F(F(x)) = F(x).
\]

For example, `SET invoice.status = 'VALIDATED'` is easier to make idempotent than `UPDATE account SET balance = balance + 100`: an incremental update adds again if re-run. Yet even `SET` can trigger duplicate audit rows or notifications if side effects are uncontrolled.

In batch processing, distinguish these layers:

| Layer | "Once" is counted per | Protection tools | Limitation |
| --- | --- | --- | --- |
| **Message transport** | One delivery/ACK | Broker ACK, correlation, DLQ | ACK does not prove business transaction committed |
| **Partition dispatch** | One logical partition | `partitionKey`, claims, leases | Does not automatically block committed items from rerunning |
| **Step execution** | One `StepExecution` | `JobRepository`, status, checkpoints | Execution IDs can change on restart |
| **Chunk transaction** | One item batch inside a transaction | Transaction manager, `ItemStream` | Out-of-transaction HTTP/queue side effects can repeat |
| **Business effect** | One event/invoice/domain operation | Unique keys, idempotency ledger, conditional writes | Must choose proper key scope and retention |
| **Publish output** | One published result version | Manifests/versioned pointers, atomic CAS | No default shared transaction across heterogeneous systems |

The practical target is **at-least-once execution + idempotent business effects**, rather than promising worker code runs literally once. `JobRepository` provides checkpoints and restarts; it **never replaces** unique business keys or target-side deduplication.

### 2.1. Example: "processed" vs. "committed"

```text
Worker A:
  read invoice #101
  call processor(invoice #101)
  write(invoice #101) inside JDBC transaction
  JVM crashes right before COMMIT

Worker B after restart:
  re-reads invoice #101
  processor() runs again
  write() runs again

If the first transaction rolled back:
  the business effect commits only once,
  even though processor and writer ran twice.
```

Conversely, if the writer issues an out-of-transaction HTTP POST, the HTTP server **may have executed the action** before the JVM crashed. On retry, you need a **server-enforced idempotency key** or business status inquiry—JDBC checkpoints alone cannot help.

## 3. Partition key, attempt key, and item key: three keys for three purposes

### 3.1. Partition key must represent immutable logical work

A valid partition key describes the data slice unambiguously:

```text
logicalJob  = invoice-normalization/v1
dataset    = snapshot-2026-11-26-v3
partition  = invoices:ids:00000001-00025000

partitionKey =
  invoice-normalization/v1
  |snapshot-2026-11-26-v3
  |invoices:ids:00000001-00025000
```

In production, store fields separately in a registry or hash a canonical string when length limits apply. Key properties:

- Identical **logical job + dataset version + data slice** always yields **the same partition key**.
- Distinct data slices **never** collide on the same key.
- Keys never depend on thread order, hostnames, delivery IDs, random timestamps, or attempt counts.
- Partitioning logic must stay deterministic for restarting the same `JobInstance`.

A generic name like `partition0` **is insufficient as a system-wide idempotency key**: different jobs, snapshots, and runs can all produce `partition0`.

### 3.2. Which IDs remain stable across restarts?

| Field | Scope of stability | Use as idempotency key? |
| --- | --- | --- |
| `JobInstanceId` | Same `JobInstance` in one `JobRepository` | Usable as an **internal** namespace, not a cross-repository business key |
| Identifying `JobParameters` | Defines `JobInstance` if preserved | Good when carrying genuine snapshot/business identity |
| `JobExecutionId` | One job execution attempt | **Never** use as a logical partition key across restarts |
| `StepExecutionId` | One step/partition execution attempt | **Never** use as a key across attempts |
| `StepExecution.getStepName()` | Step name or `workerStep:partitionName` | Combine with job/dataset namespace and stable partition plan |
| `gridSize` | Hint to `Partitioner` | **Not** an identity; changing grid size changes mapping |
| JMS/Kafka delivery/message ID | One transport delivery or publish | Not guaranteed preserved across logical replays |
| `attemptToken` / `generation` | One owner/attempt | Used for ownership and fencing, **not** replacing logical keys |
| `datasetVersion + sourceRecordId + operation` | Side effect per domain contract | Suitable as an **item idempotency key** |

A `JobInstance` is identified by job name and identifying job parameters. On restart, Spring Batch creates a **new `JobExecution`** for the same instance along with new worker `StepExecution`s as needed. Putting `JobExecutionId` or `StepExecutionId` inside a logical idempotency key makes every restart look like brand-new work.

### 3.3. Partition keys vs. item keys

Suppose partition A covers invoices #100 to #199. If the idempotency ledger stores only:

```text
key = "invoice-normalization|snapshot-v3|partitionA"
status = DONE
```

then it blocks replaying the **entire partition after DONE**. Yet if a worker crashes after committing invoices #100–#149 before reaching `DONE`, the next worker must resume. Without per-item idempotency, #100–#149 can be written twice.

Therefore:

```text
Partition key:
  normalize|snapshot-v3|ids:100-199
  -> Assignment, claims, ownership, completion status

Item effect key:
  normalize|snapshot-v3|invoice:100
  normalize|snapshot-v3|invoice:101
  ...
  -> Prevents re-applying the same side effect
```

**A partition key does not replace per-item keys** when chunks span multiple transactions. Conversely, item keys stop duplicate effects yet **do not stop two workers from wasting resources reading the same source or clobbering output files**. The two complement each other.

## 4. Designing partition identity from an immutable manifest

### 4.1. Why lock down a manifest?

A partitioner should never rescan files or recompute live `MIN/MAX` bounds arbitrarily when restarting the same `JobInstance`. Example:

| Run | What does `partition2` mean? | Risk |
| --- | --- | --- |
| Initial run | IDs 50,001–75,000 | Checkpoints record positions within this range |
| Restart after changing `gridSize` | IDs 25,001–37,500 | Same name, shifted range; checkpoints misalign |
| Restart after new file arrives | `orders-C.csv` instead of `orders-B.csv` | Completed file skipped or new data missed |

**Persist the partition plan** as a manifest bound to identifying parameters:

```json
{
  "logicalJob": "normalize-invoice-v1",
  "datasetVersion": "snapshot-2026-11-26-v3",
  "partitionPlanVersion": 1,
  "partitions": [
    {"name": "range_0000001_0000250", "fromId": 1, "toId": 250},
    {"name": "range_0000251_0000500", "fromId": 251, "toId": 500},
    {"name": "range_0000501_0000750", "fromId": 501, "toId": 750},
    {"name": "range_0000751_0001000", "fromId": 751, "toId": 1000}
  ]
}
```

This is an illustrative application contract, not Spring Batch's built-in `ExecutionContext` format. In production, store manifests in a dedicated table or immutable versioned object; let `ExecutionContext` carry `manifestId`, `partitionKey`, and required bounds.

### 4.2. Never mutate key semantics after issuance

If a key encodes only `startId-endId` while the input snapshot changes, the same key ends up representing different data. Include **dataset version, checksum, or source snapshot identity**.

If a CSV file's contents are overwritten at the same URI `file:/input/orders.csv`, line-based checkpoints break. On DB sources, `maxId` does not form a snapshot if older rows are updated or deleted. Pick snapshot and isolation semantics fitting your domain.

### 4.3. Hashing a canonical key when needed

For overly long keys, hash them deterministically:

\[
K_p=\operatorname{SHA256}(
\text{namespace} \parallel \text{datasetVersion}
\parallel \text{partitionType}\parallel\text{stableRange}).
\]

Specify strict canonical rules: algorithm version, UTF-8, field order, unambiguous length-prefixing or escaped delimiters, and normalized IDs. **Never use `Object.hashCode()` or nondeterministic `HashMap` iteration order** to derive persistent keys.

Keep raw source fields alongside hashes for collision auditing and debugging. SHA-256 collisions are negligible when used properly, yet **hashing does not replace domain validation** or stop the same item from landing in two different partitions.

## 5. State machine of an idempotent partition workflow

An external registry outside `JobRepository` can manage partition ownership and deduplication:

```mermaid
stateDiagram-v2
    [*] --> READY: Manifest locked
    READY --> CLAIMED: Claim succeeded
    CLAIMED --> RUNNING: Worker started
    RUNNING --> COMPLETED: Commit + verification done
    RUNNING --> RETRYABLE: Crash / recoverable error
    RUNNING --> FAILED: Fatal error
    RETRYABLE --> CLAIMED: New owner authorized
    FAILED --> CLAIMED: Only after recovery decision
    COMPLETED --> PUBLISHED: Reconciliation passed
    PUBLISHED --> [*]
```

This is a **recommended business state machine**, not built-in `BatchStatus` values. Two state sources may coexist:

- `JobRepository` tracks `JobExecution`/`StepExecution` lifecycle, checkpoints, and counters.
- The partition registry/manifest tracks claims, owner tokens, generations, and business completion/publication.

**Never let the registry mark `COMPLETED` and force `BATCH_STEP_EXECUTION.STATUS='COMPLETED'` via raw SQL.** Reconcile both layers through application lifecycle and transactions.

### 5.1. Both too early and too late open failure windows

If you do:

```text
mark partition DONE
-> write 100,000 records
-> crash at record #50,000
```

the next run sees `DONE` and skips 50,000 unwritten records: **data loss**.

If you do:

```text
write 100,000 records across multiple committed chunks
-> crash before marking DONE
-> next run reprocesses from an earlier checkpoint
```

already-committed records run again: **duplicate writes unless the writer is idempotent**.

Because a partition spans many chunk transactions, you cannot collapse an entire partition into one tiny transaction simply by reordering those two steps. You need **chunk checkpoints + business idempotency**; mark `DONE` only after step completion and output verification.

## 6. PostgreSQL: two ledgers serving two distinct purposes

### 6.1. Partition ownership table

Illustrative PostgreSQL schema:

```sql
-- Application registry, NOT Spring Batch's BATCH_* tables.
CREATE TABLE batch_partition_owner (
    job_key         TEXT NOT NULL,
    partition_key   TEXT NOT NULL,
    dataset_version TEXT NOT NULL,
    from_id         BIGINT NOT NULL,
    to_id           BIGINT NOT NULL,
    state           TEXT NOT NULL
                    CHECK (state IN ('READY','CLAIMED',
                                    'COMPLETED','FAILED')),
    owner_id        TEXT,
    generation      BIGINT NOT NULL DEFAULT 0,
    lease_until     TIMESTAMPTZ,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (job_key, partition_key),
    CHECK (from_id <= to_id)
);

CREATE INDEX idx_partition_owner_lease
    ON batch_partition_owner (state, lease_until);
```

`READY` rows are seeded from the manifest **once per logical job/dataset**; restarts reconcile keys and bounds instead of inserting a new plan with colliding names and different data.

### 6.2. Atomic claim

```sql
UPDATE batch_partition_owner
SET state = 'CLAIMED',
    owner_id = :ownerId,
    generation = generation + 1,
    lease_until = CURRENT_TIMESTAMP + INTERVAL '90 seconds',
    updated_at = CURRENT_TIMESTAMP
WHERE job_key = :jobKey
  AND partition_key = :partitionKey
  AND (
      state = 'READY'
      OR (state = 'CLAIMED'
          AND lease_until < CURRENT_TIMESTAMP)
  )
RETURNING generation, dataset_version, from_id, to_id;
```

Inside a PostgreSQL transaction, conditional row updates serialize safely. A worker may start only if it receives one row, verifies dataset/range against the manifest, and retains the issued `generation`. Receiving zero rows means it has zero authority to process.

**Never conclude an old worker died simply because its lease expired.** It might merely be partitioned from the claim store while still writing to the target database.

### 6.3. Lease renewal

```sql
UPDATE batch_partition_owner
SET lease_until = CURRENT_TIMESTAMP + INTERVAL '90 seconds',
    updated_at = CURRENT_TIMESTAMP
WHERE job_key = :jobKey
  AND partition_key = :partitionKey
  AND state = 'CLAIMED'
  AND owner_id = :ownerId
  AND generation = :generation
  AND lease_until >= CURRENT_TIMESTAMP;
```

If `rowsAffected=0`, the worker must stop assuming ownership. Report lost ownership, cease accepting new side effects per protocol, and check whether an in-flight blocking operation might still finish late.

### 6.4. Marking a partition completed

```sql
UPDATE batch_partition_owner
SET state = 'COMPLETED',
    lease_until = NULL,
    updated_at = CURRENT_TIMESTAMP
WHERE job_key = :jobKey
  AND partition_key = :partitionKey
  AND state = 'CLAIMED'
  AND owner_id = :ownerId
  AND generation = :generation;
```

Update only after **the worker genuinely finishes, outputs pass reconciliation, and ownership remains valid**. If business writers live in a separate database, this statement is not atomic with chunk history; rely on checkpoints and the item ledger below for safe restarts.

### 6.5. Per-item / business-effect deduplication table

```sql
CREATE TABLE batch_item_dedup (
    dataset_version     TEXT NOT NULL,
    source_id           BIGINT NOT NULL,
    operation           TEXT NOT NULL,
    payload_sha256      CHAR(64) NOT NULL,
    first_partition_key TEXT NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (dataset_version, source_id, operation)
);

CREATE TABLE normalized_invoice (
    dataset_version TEXT NOT NULL,
    source_id       BIGINT NOT NULL,
    amount          NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (dataset_version, source_id)
);
```

**Why does `batch_item_dedup`'s unique key omit `partition_key`?** Because an item could be reassigned to another partition if a plan ever changes. Keying by `(partition_key, source_id)` would create **two distinct keys** for the same item across partitions A and B. Business effect keys must stay **independent of worker organization**.

`first_partition_key` is stored for audit/investigation only—never use it alone to decide whether an effect applied.

### 6.6. Persisting ledger and effect in the same transaction

Rule inside one JDBC transaction using **the same DataSource and transaction manager**:

```text
BEGIN TRANSACTION

  1. INSERT dedup(effectKey, payloadHash) ON CONFLICT DO NOTHING
  2. If inserted:
        apply business effect
     If already present:
        read existing payloadHash
        if identical -> no-op / replay succeeds
        if different -> fail "same key, different meaning"

COMMIT
```

In PostgreSQL, the unique constraint arbitrates two transactions racing on the same effect key. If the first rolls back, both its ledger row and business write revert together, letting the second proceed. Once the first commits, the second observes the existing key, verifies the hash, and **skips re-applying the effect**.

If the ledger and business write span **two independent databases/transaction managers**, atomicity breaks. If the ledger commits while the effect fails, retries drop data; if the effect commits before the ledger, retries double-apply. Move them into one transaction, use a transactional outbox, rely on receiver-side idempotent APIs, or implement domain reconciliation/compensation.

## 7. Spring Batch 5.x example: fixed partitions and item-ledger writer

This section illustrates a **local partitioning job** with Java 17+, Spring Batch 5.x, and PostgreSQL. Source data `invoice_source(id, amount)` is frozen as a snapshot for the run. Each partition gets a `@StepScope` reader. The writer applies effects keyed by `(datasetVersion, sourceId, operation)` **inside the same JDBC chunk transaction**.

The example fixes four partitions across IDs 1–1,000 with up to four executor threads. **In production**, the partitioner reads from an immutable manifest tied to `JobInstance`; hardcoded ranges here simplify testing.

### 7.1. Item types and partitioner

```java
import java.math.BigDecimal;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.context.annotation.Bean;

record Invoice(long id, BigDecimal amount) {}
record NormalizedInvoice(long id, BigDecimal amount, String payloadHash) {}
record FrozenRange(long fromId, long toId) {}

@Bean
Partitioner fixedInvoicePartitioner() {
    // Production: load from frozen manifest by identifying params.
    List<FrozenRange> frozenRanges = List.of(
        new FrozenRange(1, 250),
        new FrozenRange(251, 500),
        new FrozenRange(501, 750),
        new FrozenRange(751, 1000)
    );

    return gridSize -> {
        // gridSize is only a hint. Plan for a JobInstance must stay stable.
        Map<String, ExecutionContext> result = new LinkedHashMap<>();
        for (FrozenRange range : frozenRanges) {
            String name = "range_" + range.fromId() + "_" + range.toId();
            ExecutionContext context = new ExecutionContext();
            context.putLong("fromId", range.fromId());
            context.putLong("toId", range.toId());
            context.putString("partitionName", name);
            result.put(name, context);
        }
        return result;
    };
}
```

Even with `gridSize(8)`, if `frozenRanges` contains four ranges, the partitioner returns four entries; actual worker count depends on **the returned map**, handler, and executor, not `gridSize` alone.

### 7.2. Step-scoped reader and checkpoints

```java
import javax.sql.DataSource;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

@Bean
@StepScope
JdbcCursorItemReader<Invoice> partitionReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['fromId']}") Long fromId,
        @Value("#{stepExecutionContext['toId']}") Long toId) {

    return new JdbcCursorItemReaderBuilder<Invoice>()
        .name("partitionInvoiceReader")
        .dataSource(dataSource)
        .sql("""
            SELECT id, amount
            FROM invoice_source
            WHERE id BETWEEN ? AND ?
            ORDER BY id
            """)
        .preparedStatementSetter(ps -> {
            ps.setLong(1, fromId);
            ps.setLong(2, toId);
        })
        .rowMapper((rs, rowNum) ->
            new Invoice(rs.getLong("id"), rs.getBigDecimal("amount")))
        .saveState(true)
        .build();
}
```

`@StepScope` creates one reader instance per **worker `StepExecution`**, avoiding shared mutable cursors across partitions. `saveState(true)` persists reader position in `ExecutionContext`, yet checkpoints remain trustworthy only when source snapshots, sort order, and partition bounds stay fixed. `@StepScope` **does not give each chunk thread a separate reader** if a worker step also enables multi-threaded chunks.

### 7.3. Processor canonicalizing output and payload hash

Hashes detect **same idempotency key with differing payloads**. Never call `BigDecimal.toString()` without normalizing scale or hash maps with unstable key ordering:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.context.annotation.Bean;

@Bean
ItemProcessor<Invoice, NormalizedInvoice> normalizeInvoice() {
    return item -> {
        var normalized = item.amount().setScale(
            2, java.math.RoundingMode.HALF_UP);

        // Contract: versioned canonical input ID + normalized amount.
        String canonical = "NORMALIZE_V1|" + item.id()
            + "|" + normalized.toPlainString();
        byte[] bytes = canonical.getBytes(StandardCharsets.UTF_8);
        String digest;
        try {
            digest = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(bytes));
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
        return new NormalizedInvoice(item.id(), normalized, digest);
    };
}
```

This normalization is **simplified for the example**. If your domain includes currency, timezone, tax rules, or mapping versions, include every effect-bearing factor in the canonical payload or operation version. `payloadHash` is a conflict check **after choosing the right effect key**, never a substitute for record identity.

### 7.4. JDBC writer: ledger first, effect second, single transaction

```java
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.jdbc.core.JdbcTemplate;

@Bean
@StepScope
ItemWriter<NormalizedInvoice> idempotentInvoiceWriter(
        JdbcTemplate jdbc,
        @Value("#{jobParameters['datasetVersion']}") String datasetVersion,
        @Value("#{stepExecutionContext['partitionName']}") String partitionName,
        @Value("#{stepExecutionContext['fromId']}") Long fromId,
        @Value("#{stepExecutionContext['toId']}") Long toId) {

    return chunk -> {
        for (NormalizedInvoice item : chunk) {
            if (item.id() < fromId || item.id() > toId) {
                throw new IllegalStateException(
                    "Item outside assigned partition: " + item.id());
            }

            int inserted = jdbc.update("""
                INSERT INTO batch_item_dedup (
                    dataset_version, source_id, operation,
                    payload_sha256, first_partition_key
                )
                VALUES (?, ?, 'NORMALIZE_V1', ?, ?)
                ON CONFLICT (dataset_version, source_id, operation)
                DO NOTHING
                """,
                datasetVersion, item.id(),
                item.payloadHash(), partitionName);

            if (inserted == 1) {
                // Shares the same JDBC transaction as the dedup INSERT.
                jdbc.update("""
                    INSERT INTO normalized_invoice (
                        dataset_version, source_id, amount
                    ) VALUES (?, ?, ?)
                    """,
                    datasetVersion, item.id(), item.amount());
            } else if (inserted == 0) {
                String previousHash = jdbc.queryForObject("""
                    SELECT payload_sha256
                    FROM batch_item_dedup
                    WHERE dataset_version = ?
                      AND source_id = ?
                      AND operation = 'NORMALIZE_V1'
                    """,
                    String.class, datasetVersion, item.id());

                if (!item.payloadHash().equals(previousHash.trim())) {
                    throw new IllegalStateException(
                        "Same idempotency key, different payload: "
                        + item.id());
                }
                // Equivalent effect already applied: do not write again.
            } else {
                throw new IllegalStateException(
                    "Unexpected dedup affected rows: " + inserted);
            }
        }
    };
}
```

**Mandatory requirements for this example:** `JdbcTemplate`, `batch_item_dedup`, and `normalized_invoice` must use **the same PostgreSQL DataSource + transaction manager** governing the chunk step. Never use `REQUIRES_NEW` for the ledger. When the chunk transaction rolls back, **both the new ledger row and the new business row roll back**.

Trade-offs to note:

- The example writes **per item** for clarity; large workloads should benchmark batch inserts, staging tables, or set-based SQL to cut round trips.
- When a key exists with a matching hash, the writer **skips the business INSERT**. For operations emitting side effects outside this DB transaction, this pattern alone is **insufficient**.
- `first_partition_key` stores the partition name for audit; the business effect key remains `(datasetVersion, sourceId, operation)`.
- If an existing key has a matching hash while the business row was manually deleted/altered outside the ledger, the dedup query assumes the effect occurred. Therefore **forbid bypassing the ledger, add reconciliation, and govern retention/manual edits**.
- `IllegalStateException` on differing payloads must transition the step to `FAILED`—never configure it to skip blindly.

### 7.5. Worker step, manager step, and job

```java
import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
Step normalizeWorker(
        JobRepository repository,
        PlatformTransactionManager transactionManager,
        JdbcCursorItemReader<Invoice> partitionReader,
        ItemProcessor<Invoice, NormalizedInvoice> normalizeInvoice,
        ItemWriter<NormalizedInvoice> idempotentInvoiceWriter) {

    return new StepBuilder("normalizeWorker", repository)
        .<Invoice, NormalizedInvoice>chunk(100, transactionManager)
        .reader(partitionReader)
        .processor(normalizeInvoice)
        .writer(idempotentInvoiceWriter)
        .build();
}

@Bean
TaskExecutor partitionTaskExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("normalize-part-");
    executor.initialize();
    return executor;
}

@Bean
Step normalizeManager(
        JobRepository repository,
        @Qualifier("normalizeWorker") Step worker,
        Partitioner fixedInvoicePartitioner,
        @Qualifier("partitionTaskExecutor") TaskExecutor executor) {

    return new StepBuilder("normalizeManager", repository)
        .partitioner("normalizeWorker", fixedInvoicePartitioner)
        .step(worker)
        .gridSize(8)
        .taskExecutor(executor)
        .build();
}

@Bean
Job normalizeInvoicesJob(
        JobRepository repository,
        @Qualifier("normalizeManager") Step manager) {
    return new JobBuilder("normalizeInvoicesJob", repository)
        .start(manager)
        .build();
}
```

These `@Bean` definitions belong in valid `@Configuration` class(es), with DTO records shared in the application package. Supply `DataSource`, `JdbcTemplate`, Spring Batch metadata schema, source tables, and identifying `JobParameters` (with `datasetVersion` as an identifying parameter defining the snapshot period).

This is a **local partitioning** example. It does not dispatch remote workers on its own; scaling to remote requires adding a `PartitionHandler`, request/reply adapters, a shared repository, and duplicate-ownership guards.

### 7.6. Why keep both checkpoints and a ledger?

**Checkpoints** reduce how much data must be re-read: workers resume after committed chunks. **Ledgers** protect side effects when checkpoints are stale, messages redeliver, metadata and business data live in separate resources, or items get misrouted. Never drop checkpoints relying solely on the ledger: data stays correct under ideal conditions, yet replays waste heavy I/O and CPU and spike load.

## 8. Remote partitioning: duplicate requests and lingering old owners

In remote partitioning, the manager dispatches `StepExecutionRequest`s to workers over middleware. The broker may deliver **at-least-once**, workers can crash after commit before reply/ACK, or the manager may time out and resend.

```mermaid
sequenceDiagram
    participant M as Manager
    participant B as Broker
    participant A as Worker A
    participant D as Business DB
    participant W as Worker B
    participant JR as JobRepository
    M->>B: Request partition P
    B->>A: Deliver P
    A->>D: Commit items of P
    A->>JR: Update checkpoint
    Note over A: Crash before reply
    A-xM: No final reply
    B->>W: Redeliver request P
    W->>D: Item ledger blocks already-committed effects
    W->>JR: Follow valid lifecycle/recovery
    W-->>M: Report outcome per protocol
```

This diagram illustrates **risks and responsibilities**, not a claim that Spring Batch automatically reruns a `StepExecution` solely on broker redelivery. `StepExecutionRequestHandler`, repository state, remote `PartitionHandler`, broker ACKs/transactions, and restart rules determine whether the request executes or is rejected.

### 8.1. A partition key is not ownership

Two workers may both know `partitionKey=P`, yet **that does not authorize both to write**. If Worker A's heartbeat times out over the network, the manager may assign the work to Worker B while A is still running with an active connection to the target DB.

This is the **zombie worker / split-brain** problem. A claim store merely recording `generation=5` **cannot stop** A carrying `generation=4` from continuing to write.

**True fencing** requires the target resource to check ownership generation or enforce an equivalent rejection of stale owners. For instance, if the claim store and business DB share the same PostgreSQL instance, you can check/lock the ownership row via `SELECT ... FOR UPDATE` inside the business write transaction while ownership transfers lock/update that same row. On separate databases, APIs without fencing, or object stores lacking conditional writes, never declare automatic failover completely safe.

### 8.2. Semantics of three message fields

| Field | Preserved on logical redelivery? | Purpose |
| --- | --- | --- |
| Logical `partitionKey` | **Yes** | Deduplicate requests by work slice |
| `stepExecutionId` | May match on same-request redelivery, **may change on restart** | Load exact execution metadata |
| `attemptGeneration` | Changes when coordinator transfers ownership | Fencing / rejecting stale responses |

`StepExecutionId` does not replace `partitionKey`. And a transport message ID must never dictate business uniqueness.

### 8.3. Late replies

Worker A (generation 4) might send a reply after Worker B (generation 5) claimed the partition. The manager should verify:

```text
jobKey + partitionKey:
  expected generation = 5

reply A: generation = 4 -> stale; do not declare DONE
reply B: generation = 5 -> proceed to verify StepExecution + business data
```

In Spring Batch Integration, framework message classes and protocols have specific structures; never arbitrarily alter internal payloads. Attach extra generation or correlation metadata through **version-verified headers, registries, or handlers** without breaking the `StepExecutionRequest` contract.

## 9. Partition idempotency across local, remote, and remote chunking

| Architecture | Dispatch unit | Identity to stabilize | Common duplicate source |
| --- | --- | --- | --- |
| Local `TaskExecutorPartitionHandler` | Partition `StepExecution` | Dataset + partitionName/range | Restart after uncertain chunk commit |
| Remote partitioning | Partition `StepExecutionRequest` | Dataset + partitionName/range + ownership | Redelivery, lost reply, zombie worker |
| Remote chunking | `ChunkRequest` carrying items; reader on manager | Chunk correlation + **item effect key** | Worker commits then loses `ChunkResponse` |
| Multi-threaded step | Chunk threads sharing `StepExecution` | Business item key, thread-safe checkpointing | Out-of-order chunk completion/commits |
| Parallel steps | Multiple logical steps in one flow | Step/operation namespace when effects differ | Two steps accidentally applying same effect |
| Remote step (Spring Batch 6.x) | Delegated whole-step execution | Logical step/job + business effect keys | Remote step disconnect or restart |

**Remote chunking does not create a separate `StepExecution` per chunk by default.** Using a partitioning `partitionKey` to deduplicate every `ChunkRequest` targets the wrong granularity. In remote chunking, pair protocol-level chunk correlation/sequences with item-level idempotency and manager checkpoints.

In a multi-threaded chunk step, `@StepScope` remains scoped per **`StepExecution`**, not per thread. Synchronizing `read()` alone while chunks commit out of order complicates checkpoints; test restarts and thread safety directly rather than assuming an item ledger fixes everything.

## 10. Failure windows and what is actually protected

Suppose a worker processes partition P with 1,000 items at commit interval 100.

| Failure | Where might the checkpoint be? | Ledger/business state | On replay |
| --- | --- | --- | --- |
| Crash before writing chunk 3 | After chunk 2 | Chunk 3 uncommitted | Can reprocess chunk 3 |
| Crash after ledger INSERT, before business INSERT (same tx) | After chunk 2 if tx rolls back | Both ledger and business roll back | Chunk 3 effects not lost |
| Crash after business INSERT before commit (same tx) | After chunk 2 if tx rolls back | Both ledger and business roll back | Safe replay |
| Crash after ledger + business commit, before reply | Checkpoint may or may not advance depending on repo tx | Effect already exists | Ledger detects duplicate; skips extra write |
| Ledger and business use separate DBs/transactions | Arbitrary | Two sides can diverge | **Unsafe** without outbox/reconciliation |
| Two workers process P concurrently | Both may execute | Unique ledger blocks duplicate items in same DB | Still wastes resources; claims/fencing needed |
| Different `payloadHash` on same effect key | Checkpoint depends on run | Business meaning conflict | **Fail**; never silently skip or overwrite |
| HTTP POST succeeds before JDBC rollback | JDBC checkpoint unrecorded | HTTP side effect may already exist | API needs idempotency key and status lookup |
| Claim lease expires; old worker still running | Manager may re-dispatch | DB effects need ledger; files/APIs need fencing | Never treat lease expiry as proof of termination |
| Partition marked DONE before all items commit | Incomplete | Missing data | Can **drop items** due to wrong-level dedup |

### 10.1. Why marking a partition DONE early is dangerous

If a registry marks `DONE` when the manager **dispatches the request**, it tracks "dispatched", not "completed successfully". On worker crash, controllers cannot safely skip unfinished work using that status.

A sound design separates:

- `DISPATCHED/CLAIMED`: request dispatched or owned by a worker.
- `STEP_COMPLETED`: worker step finished per framework.
- `BUSINESS_VERIFIED`: data and side effects passed reconciliation.
- `PUBLISHED`: final output published per manifest/version.

Never collapse these four milestones into one `processed=true` boolean.

### 10.2. Why "write ledger first" is safe only inside the same transaction

`INSERT ledger` before `business write` is safe only when **both changes commit or roll back together**. If the ledger sits in DB A while the business action calls an HTTP API, crashing in between leaves a `DONE` ledger entry while the API was never called. For external side effects, use other designs:

- Target API accepts an idempotency key, returning prior outcomes on repeat calls.
- Transactional outbox records **intent to send** in the same DB transaction as source data/ledger; a relay delivers at-least-once and the endpoint deduplicates by key.
- State table tracks `PENDING/CONFIRMED`, with status inquiry and reconciliation for ambiguous outcomes.
- If no synchronization or compensation exists, never advertise exactly-once.

## 11. Idempotency keys for HTTP, messages, and file outputs

### 11.1. HTTP POST with side effects

Suppose a worker calls a payment API per invoice. Never send a POST with a **new idempotency key on every retry**:

```text
Unsafe:
  request attempt 1 -> Idempotency-Key: random-A
  request attempt 2 -> Idempotency-Key: random-B
  => endpoint may create two transactions

Intended:
  request attempt 1 -> Idempotency-Key: pay|invoice-501|operation-v1
  request attempt 2 -> Idempotency-Key: pay|invoice-501|operation-v1
  => endpoint deduplicates by key + verifies payload
```

**Preconditions:** the receiving API **must genuinely implement** the key, retain it long enough, store status/results atomically with the effect, and reject identical keys carrying differing payloads. Sending an `Idempotency-Key` header from the client **creates zero idempotency** unless the server implements the contract.

Never reuse a single `partitionKey` across individual invoice POSTs: thousands of invoices in one partition would share one key and collide as a single transaction on the server. Use **operation + business entity/action keys**.

### 11.2. Publishing and consuming messages

When a worker publishes `InvoiceNormalized` events to Kafka/JMS:

- Give events a **business event ID** stable across replays.
- Consumers deduplicate by event ID with unique keys and proper transactions.
- Producers can use a **transactional outbox** so committed DB state never loses events.
- Broker ACKs do not mean consumers committed business results; messages can be redelivered.
- Kafka partitions/offsets or `JMSMessageID`s do not always preserve logical event identity across republishes.

### 11.3. File outputs and publishing results

Suppose a partition writes `output/partition7.csv`. If Workers A and B both open that path, a DB idempotency ledger **does not stop two file writers from clobbering the file**.

Instead:

```text
staging/jobKey/partitionKey/generation-4.part.tmp
staging/jobKey/partitionKey/generation-5.part.tmp

finalizer:
  verify winning generation
  verify checksum/record count
  publish manifest referencing exactly one version per partition
```

On filesystems supporting it, same-filesystem atomic moves help; on object storage, never assume renames are atomic. Use **immutable output keys + versioned manifests/pointers with provider conditional writes**. If the manager crashes before publishing, it can retry publication using stable keys without rewriting the entire file.

## 12. Restarting the same JobInstance vs. intentional reruns

### 12.1. Restarting a failed job

Spring Batch's `JobRepository` identifies `JobInstance`s by job name and identifying `JobParameters`. On valid restarts after `FAILED`/`STOPPED`, the framework creates a new `JobExecution` for the same instance; already-`COMPLETED` worker partitions are normally skipped by default.

On restart:

- Preserve `datasetVersion`, `manifestId`, and identifying parameters tied to inputs.
- Preserve partition keys, names, and ranges matching the manifest.
- Let each `@StepScope` worker hold its own reader/checkpoint.
- Keep the idempotency ledger across restarts—**never purge it just because a new `JobExecution` started**.
- If metadata stays `STARTED` after a process crash, use safe administrative recovery rather than blindly editing `VERSION`/`STATUS` via SQL.
- If a stale remote worker could still write, verify termination or enforce fencing before re-dispatching.

### 12.2. Intentional reruns differ from restarts

Reprocessing a period for a business correction can introduce a new **operation version** or **dataset version**. Scope keys intentionally:

| Intent | Suitable key | What to verify |
| --- | --- | --- |
| Retry same request | Keep same logical key | Payload retains identical meaning |
| Restart same `JobInstance` | Keep manifest + partition/item keys | Prior checkpoints and outputs stay valid |
| New `JobInstance` on same dataset/effect | May keep business effect key | Avoid duplicate effects just because job ID changed |
| Reprocessing after rule change | Consider new `operationVersion` | Decide update/replace/compensate—never double-add effects |
| New business period | Namespace by new business period/version | Avoid colliding with prior period |

**Never inject `run.id=System.currentTimeMillis()` as an identifying parameter to "unstick" a failed job.** That creates a new `JobInstance`, and any ledger scoped by `JobInstanceId` will fail to block duplicate business effects.

### 12.3. Ledger retention is part of the contract

If the ledger is purged after 7 days while a broker can redeliver events after 30 days, an old request looks brand new. Size retention to **cover at least the full valid replay/retry window**, or back it with durable business unique keys.

Do not store raw payloads/PII indefinitely solely for deduplication. Store minimal effect keys, hashes, operation versions, states, and timestamps per policy, with archival/purge routines preserving replay safety.

## 13. Distinguishing partition identity from checkpoints

`StepExecutionContext` can hold:

```text
partitionName: range_1_250
fromId: 1
toId: 250
reader state: position / count / cursor checkpoint
```

`partitionName/fromId/toId` describes **the unit of work**. Reader state describes **progress inside that unit**.

**Never use positional checkpoints as idempotency keys**, because:

- Positions shift with reader implementations, skips/filters, or source changes.
- The same item in a different partition has a different position.
- Two attempts may checkpoint at different points while triggering the same business effect.

Checkpoints enable **efficient resumption**; business effect keys **prevent duplicate effects**. Both are necessary whenever transactions cannot span the entire pipeline.

## 14. Monitoring JobRepository and ledgers

### 14.1. Inspecting partition StepExecutions

```sql
SELECT
    STEP_EXECUTION_ID,
    JOB_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    EXIT_CODE,
    READ_COUNT,
    WRITE_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    START_TIME,
    END_TIME,
    LAST_UPDATED
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = ?
ORDER BY STEP_EXECUTION_ID;
```

In partitioning, both the manager step and worker steps (`normalizeWorker:range_1_250`...) have rows. The manager may aggregate worker counters, so **never add manager counts to worker counts** to estimate unique records.

`LAST_UPDATED` is not a steady heartbeat. A worker blocked on I/O mid-chunk shows unchanged metadata until commit/update.

### 14.2. Inspecting the partition registry

```sql
SELECT
    job_key,
    partition_key,
    dataset_version,
    state,
    owner_id,
    generation,
    lease_until,
    updated_at
FROM batch_partition_owner
WHERE job_key = :jobKey
ORDER BY partition_key;
```

If a `CLAIMED` row has an expired lease, **flag it `SUSPECT`**—do not blindly overwrite Batch states or re-dispatch before verifying old workers and fencing/side effects.

### 14.3. Counting unique item effects

```sql
SELECT
    dataset_version,
    operation,
    COUNT(*) AS applied_effect_keys
FROM batch_item_dedup
WHERE dataset_version = :datasetVersion
GROUP BY dataset_version, operation;
```

`applied_effect_keys` counts committed ledger effect keys—**not necessarily valid input invoices** if items produced no effect, were filtered, or triggered multiple operations. Reconcile against the business table and manifest:

```sql
SELECT COUNT(*) AS normalized_rows
FROM normalized_invoice
WHERE dataset_version = :datasetVersion;
```

In this 1-operation/1-row pattern, after successful execution both counts should match unless external edits or omissions occurred. Any mismatch warrants investigating transaction wiring, ledger bypasses, rollbacks, or corruption—**never just patch the counters**.

### 14.4. Detecting source IDs assigned to the wrong partition

```sql
SELECT
    first_partition_key,
    COUNT(*) AS effect_count
FROM batch_item_dedup
WHERE dataset_version = :datasetVersion
GROUP BY first_partition_key
ORDER BY first_partition_key;
```

Cross-check with the manifest/ranges to confirm every `source_id` landed in its intended partition. Never assume from a global total that all boundaries behaved cleanly.

### 14.5. Metrics to monitor

| Metric | Source | Purpose |
| --- | --- | --- |
| Ledger inserts/s and dedup hits/s | Item writer/DB | Are replays or overlapping assignments occurring? |
| Payload conflict count | Writer validation | Detect identical keys with differing content |
| Duplicate claims / failed renewals | Claim store | Detect owner contention or lease bugs |
| Stale generation write rejects | Business sink | Detect zombie workers / fencing hits |
| Partition start/finish age | Manager / `JobRepository` | Spot stalled partitions / stragglers |
| Broker redeliveries, queue age | Middleware | Track request replays and worker lag |
| JDBC pending, lock waits, deadlocks | DB / connection pool | Check if ledger unique index is bottlenecking |
| Read/write/commit/rollback counts | `StepExecution` | Track chunk progress |
| Unique business rows, checksum/totals | Data reconciliation | Prevent missing or duplicate business effects |
| Throughput items/s, P95/P99 chunk latency | Metrics / APM | Balance safety and performance |

Never attach high-cardinality `partitionKey` or `sourceId` values as unbounded Prometheus labels; put them in access-controlled logs/traces while aggregating metrics by operation, outcome, and worker pool.

## 15. Performance: idempotency ledgers have overhead

At 20 million items, one ledger insert plus one business insert per item generates tens of millions of index/transaction operations. Adding workers improves throughput until **the target database, unique index, WAL/redo log, connection pool, or locks** become the bottleneck.

### 15.1. Conditional optimization strategies

1. **Measure baseline first:** chunk sizes 100–500, scale concurrency from low to high, log P95/P99 chunk duration and lock waits.
2. **Keep transactions short:** ledger and effect must stay atomic, yet never hold DB transactions open across slow HTTP calls when stages can be decoupled.
3. **Batch/set-based operations:** staging tables in the same transaction, set-based UPSERTs/conditional inserts, unique-keyed outputs; benchmark with realistic data.
4. **Right-size keys:** keep unique indexes compact—never embed large JSON payloads inside keys.
5. **Avoid hot keys:** avoid all workers updating a single `processed_count` row; use partition-local counters aggregated later.
6. **Lightweight partition registry:** renew leases every few seconds rather than hammering `BATCH_STEP_EXECUTION` from background threads to simulate leases.
7. **Retention/partitioned tables:** for massive ledgers, partition by business period/dataset aligned with replay windows without deleting data early.
8. **Bounded concurrency:** balance executor threads, broker consumers, HTTP pools, JDBC pools, and DB capacity.

### 15.2. Suggested benchmark matrix

| Trial | Partitions | Worker threads | Chunk size | What to check |
| --- | ---: | ---: | ---: | --- |
| A | 4 | 1 | 100 | Baseline transaction/ledger latency |
| B | 4 | 4 | 100 | I/O overlap and DB contention |
| C | 16 | 4 | 100 | Metadata overhead with more partitions |
| D | 16 | 8 | 250 | Throughput vs. lock waits |
| E | 32 | 16 | 500 | DB pool / unique index saturation? |
| F | 16 | 8 | 250 | Inject 5% duplicates to measure dedup hits |

Never extrapolate "16 threads means 16× faster". If the database is the bottleneck, adding workers can **lower throughput while increasing rollbacks and deadlocks**. Validate optimizations alongside fault injection and output reconciliation, not elapsed time alone.

## 16. Classic misconceptions

| Misconception | Consequence | Correct practice |
| --- | --- | --- |
| "`partition0` works as a global key." | Collisions across jobs and snapshots | Namespace by logical job + dataset + stable range |
| "Use `JobExecutionId` to dedup across restarts." | ID changes on restart; effects treated as new | Stable business idempotency keys |
| "Use `StepExecutionId` as an item key." | Each attempt can mint a new key | Source/business ID + operation |
| "`gridSize` defines partition identity." | Changing grid plan breaks mapping | Frozen manifest + stable partition names |
| "With a partition key, no item ledger is needed." | Crash mid-partition replays committed chunks | Checkpoints + per-item idempotency |
| "With an item ledger, no claim/lease is needed." | Two workers still race on files/APIs and add contention | Ownership/fencing where required |
| "Expired lease proves the worker stopped." | Zombie worker may still write | Target-side fencing or verified shutdown |
| "A UUID attempt token acts as a fencing token." | Unordered and sink cannot reject stale owners | Monotonic generation + conditional writes |
| "Writing ledger first in a separate commit is safe." | Ledger exists while effect never applied | Ledger + effect in same transaction |
| "Adding an HTTP `Idempotency-Key` header is automatically safe." | Server may ignore it or expire keys early | Verify server contract and status lookup |
| "Duplicate response means duplicate business effect." | Reply may replay even though effect committed once | Correlation + idempotent aggregator |
| "`ON CONFLICT DO NOTHING` handles all mismatches." | Same key with differing payload silently ignored | Compare canonical payload hashes and fail |
| "Job COMPLETED proves all business effects are right." | Logic may skip/filter or bypass the ledger | Reconcile business keys and checksums |
| "Purge ledger immediately when job turns green." | Late replies/replays treated as brand-new requests | Retention covering the full replay window |
| "More partitions scale metadata infinitely." | `JobRepository`/unique index becomes bottleneck | Measure throughput, lock waits, and pools |
| "`@StepScope` gives every chunk thread its own bean." | Shared mutable state and unsafe checkpoints | Scoped per `StepExecution`; design thread safety explicitly |

## 17. Runbook when suspecting duplicate partition processing

1. **Identify the work:** `logicalJob`, `datasetVersion`, `manifestId`, `partitionKey`, and expected range/file version.
2. **Trace executions:** gather `JobInstanceId`, related `JobExecutionId`s, and `StepExecutionId`s; separate restarts from reruns.
3. **Check live processes:** stale workers, new workers, broker redeliveries, heartbeats, and owner generations.
4. **Halt uncontrolled replays:** stop dispatching the same partition until ownership is clear.
5. **Inspect transactions:** do the ledger and business sink share one DB/transaction? Are out-of-transaction HTTP/file/message effects involved?
6. **Reconcile ledgers:** unique keys, hash mismatches, `first_partition_key`, business output counts, and source data.
7. **Inspect checkpoints:** `ExecutionContext` and `StepExecution` states; never manually patch `VERSION`/`STATUS` to force runs.
8. **Stop zombie writers:** confirm stale workers exited or are fenced at the destination.
9. **Recover controllably:** restart the same `JobInstance` when safe, keeping the plan fixed; replay effects only under clear idempotency contracts.
10. **Publish safely:** publish only after all partitions verify and business reconciliation passes.
11. **Prevent recurrence:** fix key scoping, broker ACKs, transaction wiring, leases/fencing, or bottlenecks based on root cause.

A sound runbook specifies **emergency stop conditions**: whenever the same key shows differing payload hashes, two simultaneous owners appear, or a sink fails to protect critical side effects, **fail/hold and investigate**—never keep retrying until state is understood.

## 18. Practice lab: crash and replay of the same partition

**Scenario:** A job normalizes 2 million invoices in snapshot `snapshot-2026-11-26-v3`, split across 16 partitions. Workers process chunks of 250 and write to PostgreSQL. Requests may be redelivered when workers crash or replies drop. Requirements: zero duplicate business effects and restartable checkpoints.

Steps:

1. **Define keys:** specify `logicalJob + datasetVersion + partitionName/range` and `datasetVersion + invoiceId + NORMALIZE_V1`. Explain why the two keys are not interchangeable.
2. **Manifest:** lock 16 non-overlapping ranges and persist partition keys. Restarts must reuse the exact plan rather than recomputing ranges over shifting data.
3. **DB:** create `batch_item_dedup` and `normalized_invoice` with unique keys as in Section 6; verify the writer shares the transaction manager.
4. **Reader:** inject `fromId/toId` via `@StepScope`, enable `saveState(true)`, and sort `ORDER BY id` over an immutable snapshot.
5. **Replay same payload:** re-run the same invoices post-commit, measure `dedup hit` metrics, and confirm business effects do not grow.
6. **Replay differing payload:** send the same key with a different amount; confirm the worker becomes `FAILED` with a conflict error instead of silently overwriting.
7. **Crash before commit:** kill the process after ledger insert before chunk commit; confirm both ledger and business writes roll back together.
8. **Crash after commit before reply:** let the worker commit and drop the reply; on redelivery, verify the ledger blocks extra effects.
9. **Duplicate partition:** deliberately dispatch the same `partitionKey` to two workers; measure claim conflicts and confirm the unique index stops item duplicates.
10. **Zombie worker:** expire the old owner's lease while keeping its DB connection open; test sink rejection of the stale generation **or** document why auto-failover cannot be enabled safely.
11. **Change `gridSize`:** attempt to give `partition3` a different range on restart; explain why manifest mutations must be rejected.
12. **New `JobInstance`:** pass a different identifying `run.id` on the same dataset; observe that a dataset/effect-keyed ledger still deduplicates while a `JobExecutionId`-keyed ledger fails.
13. **External API:** simulate a processed HTTP POST whose response timed out; server must deduplicate by effect key and expose status inquiry.
14. **Benchmark:** test pool sizes 2, 4, 8, 16 and chunk sizes 100/250/500; record throughput, ledger latency, DB pool pending count, deadlocks, rollbacks, and duplicate hit ratio.
15. **Reconcile:** verify source business keys, ledger, target table, and `COMPLETED` partitions; never sum manager and worker counters.
16. **Write runbook:** document suspected-duplicate triage, stop thresholds, restart authority, and ledger retention rules.

### Self-check questions

1. Why should `partitionKey` never be derived from `JobExecutionId` or `StepExecutionId`?
2. When must dataset version and operation version be included in keys?
3. Why is `partitionKey` alone insufficient to stop duplicate writes after a crash mid-way through multiple chunks?
4. Why does `batch_item_dedup`'s unique key intentionally **exclude the partition key**?
5. If a ledger commits while the business effect did not, what risk occurs on retry?
6. When a worker delivers a late reply after owner generation advanced, how must the manager handle it?
7. How do claims/leases differ from idempotency? What extra protection does fencing add?
8. Why does broker at-least-once delivery not imply once-only business effects?
9. When is `ON CONFLICT DO NOTHING` insufficient, requiring payload hash comparison?
10. Why does reader `saveState(true)` not replace a business idempotency ledger?
11. Does a multi-threaded step share one `StepExecution` across chunk threads? Does `@StepScope` automatically create one bean per thread?
12. In remote chunking, how does work-unit correlation differ from remote partitioning?
13. Why should idempotency ledgers never be purged before the replay window closes?
14. What conditions are required for an HTTP `Idempotency-Key` to genuinely work?
15. If a partition is marked `DONE` before business commits, what type of data corruption happens?
16. Which metrics distinguish normal replays from partition key collisions or partitioning bugs?

## 19. References

- [Spring Batch 5.2 — Scaling and Parallel Processing / Partitioning](https://docs.spring.io/spring-batch/reference/5.2/scalability.html).
- [Spring Batch 5.2 — Domain Language of Batch](https://docs.spring.io/spring-batch/reference/5.2/domain.html).
- [Spring Batch 5.2 — JobRepository](https://docs.spring.io/spring-batch/reference/5.2/job/configuring-repository.html).
- [Spring Batch 5.2 — ItemStream](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/item-stream.html).
- [Spring Batch 5.2 — Late Binding / Step Scope](https://docs.spring.io/spring-batch/reference/5.2/step/late-binding.html).
- [Spring Batch 5.2 — Batch Meta-Data Schema](https://docs.spring.io/spring-batch/reference/5.2/schema-appendix.html).
- [Spring Batch 5.2 — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration/externalizing-execution.html).
- [PostgreSQL — INSERT and ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html).
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html).

**Takeaway:** A partition-scoped idempotency key must identify **an immutable logical unit of work** across redeliveries, while `attemptGeneration` tracks **current ownership** and business item keys guard **side effects against duplication**. `JobRepository` provides lifecycle and checkpointing, not automatic protection for out-of-transaction side effects. In parallel or distributed batch jobs, keep partition manifests stable, commit ledgers and business effects in the same transaction whenever possible, check payload conflicts, use claims/fencing across ownership transfers, and reconcile actual data before publishing results.
