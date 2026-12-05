# Safe Chunk Replay in Spring Batch

> **Chapter:** Idempotency
>
> **Module:** SPRING_BATCH_SCALING_OPERATIONS — Scaling Spring Batch for high-volume workloads via multi-threaded steps, parallel steps, partitioning, and distributed processing models. This lesson focuses on **replaying a chunk without losing or duplicating business effects**, even under rollbacks, retries, restarts, or broker redeliveries after failure.

A chunk that has been *read* is not necessarily *committed*. Even when a worker successfully writes to destination storage, the manager may not have received the reply. Therefore, resilient batch architectures must accept that the same item or chunk **may execute multiple times**, while preserving accurate business outcomes.

## Learning objectives

After this lesson, you will be able to:

1. Explain when Spring Batch reprocesses a chunk and distinguish **in-run retry**, **restart of the same `JobInstance`**, and **redelivery of a remote chunk request**.
2. Identify the milestones **read, process, write, checkpoint update, commit, reply/ACK** along with the gaps where data loss or duplication occurs.
3. Design idempotent writers built on **business operation keys**, unique constraints, and transactions rather than `chunkId` or `StepExecutionId` alone.
4. Distinguish safe replay across same-transaction databases, external APIs, message brokers, and file/object storage.
5. Build fault-injection, concurrency, retry/restart, and reconciliation tests to verify accuracy as workloads scale.

## 1. What is chunk replay?

In Spring Batch, a **chunk** is a group of items read, processed, and written under a step-configured transaction boundary. For instance, `chunk(100, transactionManager)` normally groups up to 100 items into a single write/commit, aside from end-of-input boundaries or fault-tolerant scan behaviors.

**Chunk replay** means **the same set of items or an equivalent subset is processed/written again** after a failure or replay request. It is not necessarily an API method named `replayChunk()`; it is a system phenomenon that must be handled safely across layers.

Example:

~~~text
Chunk C-17: [ORDER-101, ORDER-102, ORDER-103]

Attempt #1:
  read -> process -> write -> COMMIT?
  network error / worker crash / manager never receives reply

Attempt #2:
  one or all three orders reach the writer again

Expectation:
  each business operation produces one valid final outcome,
  or an investigable conflict state;
  never credit money twice or create two invoices.
~~~

### Three common forms of replay

| Form | What triggers it? | Scope that may be reprocessed |
| --- | --- | --- |
| **Chunk rollback/retry** | Exception in reader/processor/writer; fault-tolerant step retries | Uncommitted items/chunks; writer may also be re-invoked while isolating failing items |
| **Job restart** | `JobExecution` `FAILED`/`STOPPED`; operator restarts same `JobInstance` | Items from the durable checkpoint onward; chunks not recorded as completed |
| **Remote redelivery** | Broker missed ACK or manager missed reply | Same chunk request can arrive at a worker again, even after business commit |

These three forms have different triggers yet raise the same question: **If this item already caused a business effect, will re-executing it cause that effect to happen a second time?**

## 2. Transaction milestones and dangerous gaps

In a simple chunk step, logical phases include:

~~~mermaid
sequenceDiagram
    participant R as ItemReader
    participant P as ItemProcessor
    participant W as ItemWriter
    participant J as JobRepository
    participant D as Business database
    R->>R: read(items)
    R->>P: process(items)
    P->>W: write(chunk)
    W->>D: SQL mutations
    R->>J: ItemStream.update(context)
    J->>J: Store checkpoint/counters
    Note over D,J: Atomic commit only if transaction setup supports it
~~~

This diagram shows **conceptual milestones**, not a claim that every implementation issues SQL in that exact order. `ItemStream.update(...)` and metadata persistence are orchestrated by Spring Batch across the chunk lifecycle; exact commit timing depends on your transaction manager, datasources, and step implementation.

### Crash windows to check

| Failure point | Business effect | Checkpoint/metadata | Risk after restart |
| --- | --- | --- | --- |
| Before writer writes | None yet | Not validly advanced | Items reprocessed; normally safe if reader state is sound |
| Writer ran SQL but **before commit** | Uncommitted mutations | Likely uncommitted | If same transaction: rolls back and replays |
| Business DB **committed**, metadata DB uncommitted/unwritten | Target data already exists | May remain at old checkpoint | **Replays already-written items**; writer must be idempotent |
| Metadata checkpoint marked done while business effect is not durable | Business effect missing | Advanced | Risk of **dropped items**; broken transaction design |
| Remote worker committed, reply/ACK lost | Effect already occurred | Manager may be unaware | Broker/manager may re-dispatch work unit |

**Conclusion:** Verify **which resources truly participate in the same transaction**. Never assume `JobRepository`, the business DB, the broker, and HTTP APIs automatically commit together.

### When business data and metadata share a transaction

If the writer and chunk metadata updates genuinely enlist in the **same atomic transaction** with a compatible database and transaction manager, rollbacks avoid the "data committed while checkpoint stayed behind" split for covered resources. That provides clean checkpoint-based restarts.

Even then, the writer must remain safe under **framework retries** and any out-of-transaction side effects. Once an application writes to a second datasource or calls an API, atomicity can no longer be inferred merely from `@Transactional` or the name `PlatformTransactionManager`.

## 3. Choosing the right identity granularity for replay

Spring Batch and messaging infrastructure expose many IDs, none of which can substitute for every other.

| Identifier | Example | What is it for? | Sufficient to prevent duplicate business writes? |
| --- | --- | --- | --- |
| `JobInstance` identity | job name + identifying parameters | Identifies the logical job to restart | No: a job contains many items |
| `JobExecutionId` | `501` | One run/restart attempt | No: changes on restart |
| `StepExecutionId` | `7001` | One worker/step attempt | No: changes when worker reruns |
| Partition key | `range-0003` | Identifies a work slice in the plan | No: spans many items |
| Chunk request/correlation ID | `C-17` | Identifies one remote chunk request | Useful only to optimize chunk dedup; insufficient for per-item side effects |
| Source record ID | `sourceA:ORD-1001` | Traces source record | Must pair with exact version and domain action |
| **Business operation ID** | `capture:PAY-1001` | Identifies an effect **allowed at most once** | **Usually the single most critical key** |

A typical business key:

~~~text
(tenantId, operationId)
~~~

Or in snapshot pipelines where the same source item across two versions **is allowed** to yield two independent results:

~~~text
(tenantId, sourceVersion, sourceItemId, operationType)
~~~

**Lock down semantics before locking down the unique key.** If the same payment command replays inside a new snapshot and your unique key includes the snapshot ID, you can accidentally double-charge. Conversely, valid updates to a newer version may be wrongly blocked if the key is overly broad.

### Same key, changed payload

A legitimate replay must carry **the same business meaning**. Receiving:

~~~text
operationId=PAY-1001, amount=100.00
operationId=PAY-1001, amount=900.00
~~~

is not a normal duplicate. The writer must **detect the conflict** via payload hashes or immutable fields, raise an error, or route to reconciliation. `ON CONFLICT DO NOTHING` without payload checks can mask unexpected data mutations.

## 4. Defining business invariants before writing code

An idempotent job needs explicit verifiable criteria, rather than merely checking `BatchStatus.COMPLETED`.

Example job writing a ledger from transaction files:

1. For every valid `(tenantId, operationId)`, the ledger holds **at most one** record.
2. Replaying the same operation with an identical payload leaves the outcome unchanged.
3. For the same operation ID with a differing payload, the job **does not arbitrarily pick** the latest value or silently skip; it flags a conflict.
4. After recovery, every source record in the snapshot has an explicit state: `APPLIED`, validly `FILTERED`, `QUARANTINED`, or `PENDING`; zero items vanish silently.
5. When publishing/calling APIs, status reflects **actual target confirmation**, not merely the processor's return value.

~~~mermaid
flowchart LR
    S["Input item + stable business key"] --> C{"Key already exists?"}
    C -- "No" --> N["Write data / ledger inside transaction"]
    C -- "Yes" --> H{"Payload equivalent?"}
    H -- "Yes" --> D["Valid duplicate:<br/>create no new effect"]
    H -- "No" --> E["Conflict:<br/>fail/quarantine"]
    N --> OK["Commit succeeded"]
    D --> OK
~~~

**Invariants are enforced at the destination system**, such as unique constraints/transactions in a database or idempotency keys enforced by a receiving API. Checking an in-JVM `HashSet` fails across multiple threads, nodes, or restarts.

## 5. Replay-safe writer with PostgreSQL

For a writer targeting a single database, the straightforward design uses a **unique business key** and inspects the existing record's content. Goal: insert once; valid replays no-op; differing-payload replays raise an investigable conflict.

### 5.1. Illustrative schema

~~~sql
CREATE TABLE ledger_output (
    tenant_id       VARCHAR(80)  NOT NULL,
    operation_id    VARCHAR(160) NOT NULL,
    source_version  VARCHAR(120) NOT NULL,
    source_id       VARCHAR(160) NOT NULL,
    payload_hash    VARCHAR(128) NOT NULL,
    amount          NUMERIC(18, 2) NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (tenant_id, operation_id)
);
~~~

The `(tenant_id, operation_id)` primary key prevents creating two ledger rows for the same operation even when two workers in different JVMs run concurrently. `source_version` and `source_id` aid traceability; they **do not** alter operation identity in this example.

Never store `payload_hash` without defining canonicalization: differing encodings of identical numbers or JSON fields can yield different hashes. Standardize algorithm, field ordering, schema version, and decimal representation. For critical exact-value fields, compare key immutable columns directly rather than trusting hashes alone.

### 5.2. Java ItemWriter with conflict checking

Spring Batch 5.x, PostgreSQL, and Spring JDBC example:

~~~java
import java.math.BigDecimal;
import java.util.Objects;

import org.springframework.batch.item.Chunk;
import org.springframework.batch.item.ItemWriter;
import org.springframework.jdbc.core.JdbcTemplate;

record LedgerOutput(
        String tenantId,
        String operationId,
        String sourceVersion,
        String sourceId,
        String payloadHash,
        BigDecimal amount) {}

record StoredLedger(
        String sourceVersion,
        String sourceId,
        String payloadHash,
        BigDecimal amount) {}

public final class IdempotentLedgerWriter
        implements ItemWriter<LedgerOutput> {

    private final JdbcTemplate jdbc;

    public IdempotentLedgerWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public void write(Chunk<? extends LedgerOutput> chunk) {
        for (LedgerOutput item : chunk) {
            int inserted = jdbc.update(
                    """
                    INSERT INTO ledger_output (
                        tenant_id, operation_id, source_version,
                        source_id, payload_hash, amount)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT (tenant_id, operation_id)
                    DO NOTHING
                    """,
                    item.tenantId(),
                    item.operationId(),
                    item.sourceVersion(),
                    item.sourceId(),
                    item.payloadHash(),
                    item.amount());

            if (inserted == 1) {
                continue; // First time writing this operation.
            }

            StoredLedger prior = jdbc.queryForObject(
                    """
                    SELECT source_version, source_id,
                           payload_hash, amount
                    FROM ledger_output
                    WHERE tenant_id = ? AND operation_id = ?
                    """,
                    (rs, rowNum) -> new StoredLedger(
                            rs.getString("source_version"),
                            rs.getString("source_id"),
                            rs.getString("payload_hash"),
                            rs.getBigDecimal("amount")),
                    item.tenantId(),
                    item.operationId());

            boolean samePayload = prior != null
                    && Objects.equals(
                            prior.sourceVersion(), item.sourceVersion())
                    && Objects.equals(
                            prior.sourceId(), item.sourceId())
                    && Objects.equals(
                            prior.payloadHash(), item.payloadHash())
                    && prior.amount().compareTo(item.amount()) == 0;

            if (!samePayload) {
                throw new IllegalStateException(
                        "Duplicate operationId with differing data: "
                        + item.operationId());
            }
            // Valid duplicate: do not write to ledger again.
        }
    }
}
~~~

**Assumptions for correctness:**

- `JdbcTemplate` uses the **business DataSource** managed by the chunk step's transaction manager. Each `write(...)` runs inside an active transaction.
- `ON CONFLICT DO NOTHING` is **PostgreSQL** syntax; substitute the equivalent atomic construct on other databases.
- Competing transactions sharing the same unique key are arbitrated by the database; in PostgreSQL, one transaction may wait for the other to finish before resolving the conflict.
- Comparing against the existing row happens after the DB confirms zero rows inserted; under default `READ COMMITTED` isolation, the subsequent query sees the committed row. Test thoroughly if using stricter isolation levels or non-standard transaction setups.
- This example **intentionally** treats `sourceVersion` as immutable per operation. If business rules allow re-emitting the same operation under a new snapshot, adjust comparison rules intentionally.
- Illustrative records/types can be moved to separate `.java` files per project conventions. Never place non-idempotent HTTP/email calls inside this loop.

This is a clarity-first pattern, **not a batch-optimized writer**: each duplicate triggers an extra `SELECT`, which can slow down at massive duplicate rates. After verifying correctness, you can optimize with batch SQL or staging merges while keeping conflict detection, unique keys, and transaction semantics intact.

### 5.3. Wiring the writer into a chunk step

~~~java
@Bean
Step ledgerImportStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<OrderInput> reader,
        ItemProcessor<OrderInput, LedgerOutput> processor,
        ItemWriter<LedgerOutput> idempotentLedgerWriter) {

    return new StepBuilder("ledgerImportStep", jobRepository)
            .<OrderInput, LedgerOutput>chunk(200, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(idempotentLedgerWriter)
            .build();
}
~~~

`OrderInput`, `processor`, and `reader` are application-defined components. For Spring Batch 5.x, import `Step`, `StepBuilder`, `JobRepository`, `ItemReader`, `ItemProcessor`, `ItemWriter`, `PlatformTransactionManager`, and `@Bean` accordingly.

**Critical requirement:** `transactionManager` must govern **this writer's** transactions. If the step uses a different transaction manager, do not assume chunk commits/rollbacks apply to ledger rows. Also verify how `JobRepository` persists checkpoints to handle crash windows accurately.

## 6. Why accurate checkpoints still do not guarantee once-only effects

With restartable readers, `ItemStream` implements `open/update/close` and saves read position in `ExecutionContext`. Example:

~~~text
Chunk 1: ID 1..200      COMMIT → checkpoint 201
Chunk 2: ID 201..400    COMMIT → checkpoint 401
Chunk 3: ID 401..600    crashes mid-write/checkpoint

After restart, IDs 401..600 may be re-read.
The writer must tolerate replays of already-written operations.
~~~

When business writes and checkpoints commit atomically in the same transaction, uncommitted work rolls back and restarts resume cleanly. However, across two datasources or out-of-transaction side effects, items that already affected the target can still be re-read.

### Dangerous checkpoint mistakes

| Mistake | Consequence |
| --- | --- |
| Reader saves "read up to ID 600" before writer commits | On worker crash, uncommitted items can be skipped |
| Query lacks a deterministic sort key | Paging restarts skip or duplicate rows if data shifts |
| Changing partition ranges when restarting same `JobInstance` | Old checkpoints no longer match new slices |
| Non-`saveState` reader assumed to resume | Replays entire range or resumes at wrong offset |
| Multi-threaded chunks updating one shared `lastId` key | Out-of-order commits cause missed items |
| Timestamp-generated `chunkId` used as business key | Replay generates a new key, bypassing dedup |

**Keep them distinct:** Checkpoints solve "where to resume from"; idempotency solves "what happens if resumed work overlaps already-applied effects". Reliable systems generally require **both**.

## 7. Retry and skip can re-invoke the writer

In a Spring Batch fault-tolerant step, a chunk write failure rolls back the transaction; the framework may retry or scan items individually to apply skip policies.

~~~text
Chunk [A, B, C, D]
    |
    +-- First writer call: exception on C
    |
    +-- Roll back transaction
    |
    +-- Retry / scan path to isolate failing item
    |
    +-- Writer may see A, B, C, or D again
    |
    +-- C is skipped if exception is skippable and within skipLimit
~~~

**Never equate `ItemWriter.write(...)` invocation counts with committed chunk counts.** A writer can be called repeatedly, whereas only a successful commit persists durably to the database.

### Core rules

- **Keep processors pure data transforms** whenever possible. If a processor sends emails or charges cards before the writer, a writer rollback cannot undo them.
- **Writers with side effects** must tolerate retries/replays. For databases, use transactions and unique business keys; for APIs, use target-side idempotency keys.
- **Skipping does not undo earlier writes** to non-transactional external systems. If C is skipped after prior requests already fired, run dedicated reconciliation.
- **`skipLimit` is scoped per `StepExecution`**, not a global budget shared across all partitions or restarts.

## 8. Remote chunking: replay happens at the messaging layer

In **remote chunking**, the manager reads items and dispatches **chunk requests** over middleware; workers process/write chunks and send **replies** back to the manager. Unlike remote partitioning, requests do not automatically map to independent per-range worker `StepExecution`s.

~~~mermaid
sequenceDiagram
    participant M as Manager: reader/chunking
    participant Q as Broker
    participant W as Worker: processor/writer
    participant D as Business DB
    M->>Q: Chunk request C-17
    Q->>W: Deliver C-17
    W->>D: Write business operations
    D-->>W: COMMIT
    W--xQ: Reply/ACK lost
    Q->>W: Redeliver C-17
    W->>D: Replay items with same operation keys
    D-->>W: Dedupe: no extra business effect
    W->>Q: Reply/ACK after valid handling
    Q-->>M: Correlated reply
~~~

This diagram illustrates a redelivery scenario; actual ACK/reply mechanics depend on Spring Batch Integration, Spring Integration, and your transport. Never assume sending a reply automatically means the broker ACKed or the manager persisted checkpoints.

### Three deduplication layers in remote chunking

| Level | Purpose | Limitation |
| --- | --- | --- |
| **Transport request ID / chunk correlation** | Avoids redundant reprocessing of the same chunk request and correlates replies | May change across restarts; insufficient for partial business effects |
| **Item / business operation ID** | Prevents each item from repeating side effects | Must persist durably at target; cannot be a volatile cache |
| **Manager progress / checkpoint** | Tracks read progress and framework-confirmed chunks | Must stay aligned with replies and recovery; does not replace idempotent writers |

Never assume `ChunkRequest`, sequence numbers, or middleware metadata formats stay identical across all Spring Batch versions. Inspect your actual adapter/framework version, use stable correlation for **request attempts**, and rely independently on business operation keys for **domain deduplication**.

### Why deduplicating chunk IDs alone is insufficient

Suppose a chunk holds 200 payments. The worker calls an external API and the first 120 succeed before a crash. If an inbox records `chunk C-17 COMPLETED` **only after all 200 succeed**, redelivery restarts the entire chunk and may re-execute those 120 payments.

Conversely, marking the chunk complete **before writing all items** risks dropping the remaining 80 payments on crash.

Whenever external effects sit outside an atomic transaction, you need **per-operation idempotency or a state machine with reconciliation**, not just a boolean "chunk processed" flag.

### Delayed replies, duplicate replies, and attempts

The manager might receive two replies for the same request, or receive an old attempt's reply after a job restart. Correlate replies to request/attempt IDs and validate against the current execution before advancing progress. An old reply must never trick a restarted manager into marking **new work** complete.

## 9. Remote partitioning and parallel workers

In **remote partitioning**, the manager creates/selects worker `StepExecution`s by partition key and dispatches execution requests. `JobRepository` distinguishes `COMPLETED` workers from those eligible for restart.

| Identifier | Where is it used? |
| --- | --- |
| `JobInstance` + manager step + partition key | Identifies logical slice across restarts |
| `StepExecutionId` | Identifies a worker **attempt**; may change on restart |
| Business operation ID | Deduplicates individual items at target DB/API |

If Worker A is still running while the manager assumes A timed out and dispatches the same partition to B, both can write overlapping data. Use infrastructure-level ownership/leases/fencing alongside **idempotent target writers**. An in-memory lock on the manager or a `@StepScope` field cannot guard side effects across JVMs.

### What @StepScope helps with—and what it doesn't

`@StepScope` gives each worker `StepExecution` its own stateful reader/processor (range IDs, files, tenants). It prevents singleton mutable state cross-talk across concurrent partitions, **yet does not** guarantee non-overlapping SQL ranges or stop two workers in separate JVMs from writing the same operation.

If a worker step runs **multi-threaded chunks** within a single `StepExecution`, those threads may share the scoped target reader/context; evaluate thread safety and checkpointing separately.

## 10. Replay with external out-of-DB side effects

### 10.1. HTTP APIs with idempotency keys

When a worker calls a payment API, generate a stable `idempotencyKey` **before the first retry**, usually derived from the business operation ID; pass the **exact same key** across all retries/restarts and let the receiver store results by key.

~~~http
POST /payments/capture HTTP/1.1
Idempotency-Key: tenant-A:CAPTURE:PAY-1001
Content-Type: application/json

{"paymentId":"PAY-1001","amount":"100.00","currency":"USD"}
~~~

This protocol snippet is illustrative, **not a universal API standard**; header names, key lifetimes, and response-replay semantics vary by provider. On timeout, the API may have completed the effect while the response was lost. Never resend with a fresh key; query status or retry with the **exact same key and equivalent payload** per the API contract.

### 10.2. Outbox when publishing messages

If a chunk writes to a database and must emit a downstream event, use a **transactional outbox**:

1. The writer persists the business row and an outbox event with a durable `eventId` in one compatible transaction.
2. A dispatcher/CDC publishes events post-commit.
3. The dispatcher may resend if publishing succeeds right before updating outbox status.
4. Downstream consumers deduplicate by stable event ID / business operation ID.

An outbox guarantees **publish intent is not forgotten inside the DB transaction**, rather than promising external consumers receive events once.

### 10.3. Files and object storage

Appending directly to the same `output.csv` during chunk replay can create duplicate lines. A safer design:

- Write objects/segments using deterministic names keyed by `JobInstance`, partition, and output segment, paired with checksums.
- Finalize temporary files, then publish via atomic rename/manifest operations supported by your filesystem/object store.
- Deduplicate by business key when merging segments rather than relying solely on file byte size.
- Prevent stale/new workers racing to overwrite valid output with partial files.

On object storage, atomicity of renames, overwrites, listings, and conditional writes **varies by provider**; verify specific capabilities. `@StepScope` does not prevent two pods from writing to the same object key.

### 10.4. Email and non-idempotent side effects

If a target offers no idempotency API or delivery lookup, **you cannot simply assert exactly-once**. You may need a durable send ledger, outbox, `PENDING_CONFIRMATION` state, reconciliation, or an acknowledged at-least-once model with compensation. State actual guarantees honestly at system boundaries.

## 11. Never confuse "valid duplicate" with a data conflict

A writer using `INSERT ... ON CONFLICT DO NOTHING` prevents extra rows, yet if an incoming record shares a key with a differing amount, ignoring it makes the job report success despite changed input.

### Decision table

| Replay input | Target data | Correct response |
| --- | --- | --- |
| Same operation ID, same payload/meaning | Already committed | No-op; return idempotent success |
| Same operation ID, different amount/tenant | Existing row has different content | **Conflict**; fail/quarantine for investigation |
| New operation ID | No row yet | Execute for the first time and commit |
| Row unseen because concurrent tx is in flight | Contending | Let unique constraint/transaction arbitrate; controlled retry if needed |
| External side effect outcome unknown | No reliable status | Reconcile; never mint a new key or fake success |
| Intentional rerun under new business version | Old key/payload | Define an explicit **new operation/version** instead of bypassing dedup |

Never turn every `DataIntegrityViolationException` into a skip or no-op; a unique violation can signal a real business conflict rather than harmless redelivery.

## 12. Measuring and reconciling after replay

Spring Batch tracks `readCount`, `writeCount`, `skipCount`, `rollbackCount`, and `commitCount` per `StepExecution`. These metrics are useful, yet **do not necessarily equal new database rows** when writers deduplicate or upsert.

Example:

~~~text
Attempt #1: writeCount = 200 (chunks recorded by framework)
Attempt #2: replays 50 items from same input; writer no-ops 50 operations

Total writeCount across attempts != unique new operations.
Query unique operations directly in the business store by key.
~~~

A high `writeCount` does not prove external APIs avoided duplicates; a low `writeCount` does not prove data loss if the writer idempotently filtered and reconciled properly.

### Useful metrics

| Metric | Purpose |
| --- | --- |
| `chunk_attempts_total` | Chunk requests received/processed by workers |
| `chunk_redelivery_total` | Rate of redelivered chunk messages |
| `business_operation_inserted_total` | New operations committed |
| `business_operation_duplicate_total` | Valid replay operations suppressed |
| `business_operation_conflict_total` | Same key with differing payload |
| `chunk_rollback_total` / `StepExecution.rollbackCount` | Rollback/retry frequency |
| `remote_reply_timeout_total` | Potential manager/worker desynchronization |
| `outbox_pending_count` | Pending outbound events |
| `reconciliation_mismatch_total` | Discrepancies across input, ledger, audit, and output |

Count **attempts** and **unique business operations** separately; never sum raw counters across `JobExecution`s and call the result unique records.

### Avoid excessive metric cardinality

`operationId`, `sourceId`, and `StepExecutionId` belong in **structured logs, traces, and audit databases**, not as labels on every Prometheus time series. Aggregate metrics by service, job type, partition group, outcome, and reason code instead.

## 13. Performance: idempotency has overhead, yet cannot be dropped

At millions of items, unique indexes and duplicate checks add overhead. Optimization options:

| Technique | Benefit | Safety prerequisite |
| --- | --- | --- |
| Batch insert with unique constraint | Cuts round trips | Handle per-item conflicts and never skip differing payloads |
| Staging table + merge | Optimizes bulk loads | Merge on stable business key with reconciliation |
| Indexes aligned to dedup lookup keys | Lowers duplicate-check latency | Never omit critical tenant/namespace or operation types |
| Smaller chunk size when rollbacks are frequent | Limits rework per chunk | Measure transaction overhead vs. net throughput |
| Higher partition count | Boosts parallelism while resources remain | DB pool, locks, indexes, and broker must not bottleneck |
| Cache for recent duplicates | Saves reads on hot duplicates | Cache is strictly an optimization; target DB/service remains authoritative |

If increasing worker counts spikes unique-index lock waits without improving throughput, the **target is bottlenecked**—do not blindly raise `gridSize`. Measure CPU, DB connection pool, I/O, transaction latency, duplicate ratio, and rollback rate.

### Smaller vs. larger chunk size?

- Larger chunks reduce commit count and transaction overhead under low error rates.
- Larger chunks raise rollback/replay rework when writers fail; external effects become harder to recover.
- Smaller chunks increase transaction/checkpoint and messaging overhead, yet bound uncommitted work.
- There is no universal "optimal" chunk size; benchmark under **realistic failure rates and replay ratios**.

## 14. Testing safe replay

Calling `write()` twice in a unit test is not enough to prove crash safety: test with **real transactions, real unique constraints, two concurrent connections, and fault injection**.

### 14.1. Testing writer re-invocation across two committed transactions

Using a PostgreSQL test database and `TransactionTemplate` on the same datasource:

~~~java
@Test
void ghiLaiCungOperationKhongTaoHaiLedgerRows() {
    LedgerOutput output = new LedgerOutput(
            "tenant-A", "op-1001", "snapshot-v1",
            "row-1001", "hash:payload-v1",
            new BigDecimal("125.00"));

    Chunk<LedgerOutput> chunk = new Chunk<>(List.of(output));

    transactionTemplate.executeWithoutResult(
            status -> writer.write(chunk));
    transactionTemplate.executeWithoutResult(
            status -> writer.write(chunk)); // Simulate replay.

    Integer count = jdbc.queryForObject(
            "SELECT COUNT(*) FROM ledger_output "
            + "WHERE tenant_id = ? AND operation_id = ?",
            Integer.class, "tenant-A", "op-1001");

    assertEquals(1, count);
}
~~~

This assumes `transactionTemplate`, `writer`, and `jdbc` are injected in a Spring test wired to a properly migrated database; add JUnit, `Chunk`, `List`, and `BigDecimal` imports. Do not wrap the test method in `@Transactional` when **simulating two independent commits**. Also assert amount, source ID, hash, and absence of secondary external effects.

### 14.2. Testing rollback before commit

~~~java
transactionTemplate.executeWithoutResult(status -> {
    writer.write(chunk);
    status.setRollbackOnly(); // Simulate failure before commit.
});

// After rollback, no new row should exist.
// Re-executing in a fresh transaction must succeed.
transactionTemplate.executeWithoutResult(
        status -> writer.write(chunk));
~~~

This test is meaningful only when `writer` and `TransactionTemplate` share the **same transaction manager/datasource**; assert row counts before and after replay. When a writer triggers HTTP side effects, DB rollbacks do not cancel them: add tests simulating API timeouts and idempotency keys.

### 14.3. Mandatory crash-window matrix

| Fault injection | Expected outcome |
| --- | --- |
| Crash before writer | Retry processes normally; no prior effect |
| Writer SQL succeeds, then rolls back before commit | DB retains no partial rows; retry writes accurately |
| DB commits, then response to manager is lost | Redelivery no-ops by business key; no double side effect |
| Metadata/reader checkpoint failed to advance | Items may be re-read; writer stays safe |
| Two workers receive the same operation concurrently | Unique constraint blocks second write; no lost updates |
| Same operation ID, different payload | Conflict detected; never silently ignored |
| Chunk mixes valid and invalid items | Transactions/retry/skip preserve valid items accurately |
| Source snapshot mutates across restart | Input drift detected; old checkpoints never applied to shifted data |
| Remote chunk request redelivery | Accurate chunk reply/correlation; business effects happen once |
| Stale reply arrives after restart | Never corrupts current attempt state |
| Stale remote worker still running as new worker starts | Fencing/transactions/idempotency prevent duplicate effects |
| Outbox dispatcher republishes | Downstream consumer deduplicates by event ID |
| HTTP timeout after server processed request | Retry with same key or reconcile; never double-charge |
| Dedup TTL expires before DLQ replay | Business ledger/constraints still protect the operation |

### 14.4. Testing concurrency properly

Have two `ExecutorService` tasks or two worker processes call the writer with the **same `operationId`** in two separate transactions. Use a latch so they arrive nearly simultaneously; only one row should commit. Testing against a real database matching production beats mocking a `Map`.

Never test a `synchronized` singleton service and conclude multi-JVM safety. Prove that the **DB unique constraint** or target idempotency API acts as the final guardrail.

### 14.5. Spring Batch integration tests

A reliable integration test should:

1. Prepare an immutable input snapshot with an expected set of operation IDs.
2. Wire a restartable reader, idempotent writer, `JobRepository`, and proper transaction manager.
3. Inject a failure after several committed chunks; inspect `JobExecution`/`StepExecution` status and checkpoints.
4. Restart the **same `JobInstance`**; preserve partition-key → input-range mappings and identifying parameters.
5. Reconcile the ledger: **one row per operation**, valid amounts/hashes, no missing items or duplicate effects.
6. For remote setups, simulate redelivery/reply loss and verify broker ACKs and correlation using the real adapter.

**Never** merely assert `BatchStatus.COMPLETED` or sum `writeCount`: neither proves all side effects happened once.

## 15. Runbook when suspecting incorrect chunk replay

1. **Scope the incident:** Identify `JobInstance`, `JobExecution`, `StepExecutionId`, partition key, input version, chunk/request correlation, and business operation IDs.
2. **Check failure events:** Were there rollbacks, timeouts, broker redeliveries, manager reply timeouts, pod crashes, or DB failovers?
3. **Inspect metadata:** Check `StepExecution` status, commit/rollback counts, and `ExecutionContext` checkpoints; do not manually edit metadata.
4. **Inspect business store:** Does the unique operation key actually exist? Are there duplicate rows or conflicting payloads?
5. **Inspect transactions:** Do business data and metadata share an appropriate transaction? Do external APIs support idempotency?
6. **Reconcile messaging:** Was the request ACKed, did replies arrive late/duplicated, or are outbox/DLQ entries pending?
7. **Check concurrent owners:** Did the stale worker stop? Are leases/fencing enforced, or are multiple manager instances coordinating simultaneously?
8. **Reconcile input vs. output:** Compare source operation IDs against the ledger, quarantine/filter/pending states, and totals/checksums per business rules.
9. **Recover safely:** Never delete unique keys/inbox rows to "rerun cleanly from scratch". For uncertain external effects, query target state and decide replay/compensation from evidence.
10. **Harden defenses:** Add tests for that crash window, update idempotency retention, monitoring, backpressure, and runbooks.

### Signals requiring a stop / publish gate

If identical `operationId`s carry differing amounts, ledger and manager statuses contradict each other, or payment API commit state is uncertain, do not continue publishing downstream data as if every chunk finished cleanly. Stage/reconcile and review manually according to risk.

## 16. Scenario exercise

An ingestion job processes 3 million transactions split into 12 partitions. Each worker uses `chunk(200)` to write to database A while also calling a transfer API on database/service B. The manager orchestrates via remote chunking. Inside one chunk, a worker completes 180 transfers on service B, then disconnects before sending its reply. The manager resends the chunk; the writer checks `StepExecutionId` to deduplicate, yet a restart creates a new `StepExecutionId`. Consequently, several customers are charged twice.

**Questions:**

1. Why is `StepExecutionId` insufficient as an idempotency key for transfers?
2. Does merely marking `chunk C-17 COMPLETED` fix the 180 side effects executed before the crash?
3. Why doesn't database A's transaction automatically roll back transfers made on service B?
4. Which key should be sent to the transfer API, and across which attempts must it stay stable?
5. If the API lacks idempotency support, how should ambiguous timeout states be handled?
6. Which metrics and tests prove the fix is safe?

**Answer guidance:** `StepExecutionId` identifies an **attempt**, not a **business operation**. Chunk-level dedup alone drops or replays partial effects. Separate systems do not automatically join one atomic transaction; you need a **durable business operation ID** enforced by the receiving API and kept identical across retries, redeliveries, and restarts. When an API lacks idempotency, maintain a state ledger, reconcile by reference ID, and confirm/compensate before resending. Test commit-before-reply-loss, partial chunks, concurrent requests, restarts with new execution IDs, and actual net totals in service B.

## References

- [Spring Batch Reference — Chunk-Oriented Processing](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing.html): read/process/write lifecycle and chunk commits.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): `ItemStream`, checkpoints, and restarts.
- [Spring Batch Reference — Configuring Retry Logic](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/retry-logic.html): retries in fault-tolerant chunk processing.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, partitioning, and throughput.
- [Spring Batch Reference — Remote Chunking](https://docs.spring.io/spring-batch/reference/spring-batch-integration/remote-chunking.html): manager/worker request–reply.
- [Spring Batch Reference — Remote Partitioning](https://docs.spring.io/spring-batch/reference/spring-batch-integration/remote-partitioning.html): remote worker `StepExecution`s.
- [Spring Batch Reference — Metadata Schema](https://docs.spring.io/spring-batch/reference/schema-appendix.html): execution metadata and `JobRepository`.
- [Spring Framework Reference — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): transaction boundaries and proxies.
- [PostgreSQL Documentation — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): atomic uniqueness and conflict handling.

> **Takeaway:** **Safe chunk replay does not mean a chunk runs only once.** It means **every re-execution preserves the exact same business outcome**. Stabilize business operation IDs, enforce target-side unique constraints or idempotency, detect payload conflicts, understand transaction/checkpoint boundaries, ACK/reply strictly after commit, and test crash windows, restarts, and concurrency on real infrastructure.
