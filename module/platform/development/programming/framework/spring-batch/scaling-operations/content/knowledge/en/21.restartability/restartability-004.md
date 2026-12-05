# Restarting Remote Chunks in Spring Batch: Recovering Safely After Distributed Failures

## Lesson Objectives

In the **Restartability** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, we dive into recovering a job that uses **remote chunking**. This is a Spring Batch scaling pattern for large workloads where **the manager reads and splits items into chunks**, and **workers in separate processes handle processing and writing** over middleware. In exchange, transactions, message delivery, checkpoints, and business state no longer reside within a single execution boundary.

After this lesson, you will be able to:

- Distinguish **restarting a JobInstance**, chunk retries, broker redeliveries, and business replays.
- Describe the roles of the manager `StepExecution`, `JobRepository`, `ChunkMessageChannelItemWriter`, `ChunkRequest`, `ChunkResponse`, and worker `ChunkProcessorChunkHandler`.
- Explain why a worker's successful commit **does not guarantee** that the manager received the reply or persisted the corresponding checkpoint.
- Build stable business identities across restarts; avoid using transient message/chunk/JobExecution identifiers as sole idempotency keys.
- Design idempotent worker writers, stable input snapshots, request/reply channels, and in-flight work reconciliation procedures.
- Test crashes/timeouts/lost replies, duplicates/redeliveries, rollbacks, late replies, and performance before production operations.

> **Version:** Java examples target **Spring Batch Integration 5.2.x**, Spring Framework 6, and Java 17+. The manager `RemoteChunkingManagerStepBuilderFactory`, worker `RemoteChunkingWorkerBuilder`, and `PollableChannel` APIs shown here belong to the 5.2 line. Spring Batch 6.x APIs have evolved, so do not mix code across versions without checking the corresponding Javadocs.

## 1. How Does Remote Chunking Differ from Local Chunking?

In a sequential chunk-oriented step, reader, processor, writer, and transaction normally run inside the **same process**. With remote chunking, Spring Batch separates **reading and grouping items into chunks** on the manager from **processing/writing items** on workers.

```mermaid
flowchart LR
    DB[("Snapshot data source")] --> R["Manager ItemReader"]
    R --> C["Manager: assemble Chunk"]
    C --> MW["ChunkMessageChannelItemWriter"]
    MW --> MQ[("Request broker / queue")]
    MQ --> W1["Worker A: processor + writer"]
    MQ --> W2["Worker B: processor + writer"]
    W1 --> OUT[("Business database / sink")]
    W2 --> OUT
    W1 --> REP[("Reply broker / queue")]
    W2 --> REP
    REP --> MG["Manager: receive ChunkResponse"]
    MG --> JR[("JobRepository / StepExecution")]
```

Primary roles:

| Component | Role in Remote Chunking | Relationship to Restart |
| --- | --- | --- |
| **Manager `Step`** | Reads input and builds chunks; owns the manager `StepExecution` lifecycle | JobRepository stores step status, reader checkpoints, and JobExecution history |
| `ChunkMessageChannelItemWriter` | Manager-side writer turning chunks into requests, collecting replies, and tallying worker contributions | Maintains in-flight coordination state; requires checking versions/timeouts and recovery |
| `ChunkRequest<T>` | Message carrying chunk items and metadata like sequence/job correlation IDs | Used for correlation/reconciliation; not inherently a business idempotency key |
| **Worker** | Receives requests, processes chunks via processor/writer, sends `ChunkResponse` | May experience redelivery or reprocess the same items |
| `ChunkResponse` | Chunk result, status/contribution, and correlation | An arriving reply does not prove an atomic commit across manager/broker/DB |
| **Middleware** | Routes, persists/delivers requests and replies per configuration | Delivery, ack, retention, redelivery, DLQ, and timeouts must be designed |
| `JobRepository` | Manager-side JobInstance/JobExecution/StepExecution metadata and ExecutionContext | Identifies the JobInstance to restart, but **does not deduplicate external business side effects** |

### Remote Chunking Is Not Remote Partitioning

| Characteristic | Remote Chunking | Remote Partitioning |
| --- | --- | --- |
| Where does the reader live? | **Manager** reads and splits into chunks | Worker Step usually reads its assigned data slice |
| Dispatched unit | Chunk of items | Request to execute a child `StepExecution` |
| What does the worker receive? | `ChunkRequest` processed by `ChunkProcessor` | A worker `Step` with the partition's `ExecutionContext` |
| Worker metadata | Remote chunking workers **do not need access to the manager's JobRepository** to process chunks | Partition workers use their corresponding StepExecution/JobRepository metadata |
| Restart mechanism | Manager reader checkpoint + chunk messages/replies + idempotent sink | Partition names, child StepExecutions, ExecutionContexts, and worker restarts |
| Bottleneck | Manager reader and broker can become bottlenecks | Partitioner, partition skew, broker, and DB/workers |

Do not take `PartitionStep`, `PartitionHandler`, or `MessageChannelPartitionHandler` examples and attach them directly to a remote chunking manager: that is a **different remote partitioning model**. In remote chunking 5.2, the idiomatic APIs are `RemoteChunkingManagerStepBuilderFactory` / `RemoteChunkingWorkerBuilder`.

## 2. "Restart" Has at Least Four Layers to Distinguish

**Layer 1 — Spring Batch restart:** Rerunning the **same JobInstance** with matching identifying JobParameters after a prior execution ended `FAILED` or `STOPPED` and is eligible for restart. `JobRepository` restores StepExecution/reader state.

**Layer 2 — Chunk processing retry:** On transient failures, a chunk or item may be retried depending on policies, error flow, and implementation. A retry is not a new JobExecution and does not automatically preserve identical chunk boundaries if data or the reader is unstable.

**Layer 3 — Broker redelivery:** A worker receives a message again due to consumer crash, timeout, or missed broker acknowledgement. This is transport behavior; it can happen **even when the manager has not been restarted**.

**Layer 4 — Business replay/reconciliation:** Operations intentionally replays data to fix omissions, e.g., keyed by a fixed run key or launching a new versioned run. This is a business decision and should not be disguised by arbitrarily inventing new JobParameters.

```mermaid
flowchart TD
    F["Remote chunk incident"] --> Q{"Any workers still running/in-flight?"}
    Q -->|Yes or unknown| I["Isolate, inspect broker + sink, stop issuing new work"]
    Q -->|No| S["Read JobRepository status"]
    I --> S
    S --> D{"Is JobExecution restartable?"}
    D -->|Eligible FAILED / STOPPED| R["Restart exact JobInstance"]
    D -->|COMPLETED| V["If reprocessing needed: intentional reprocess"]
    D -->|Anomalous STARTED / UNKNOWN| X["Investigate, restore safe operational state"]
    R --> C["Reader checkpoint and requests may be replayed"]
    C --> W["Idempotent worker writer by business key"]
    W --> A["Reconcile committed dataset"]
```

**Principle:** Restart does not mean "resend every message." The manager must restore the right JobInstance and reader state; the broker may still hold old requests; workers must tolerate receiving the same business items again.

## 3. The Core Challenge: No Global Transaction

Remote chunking typically spans separate transaction/ack boundaries:

1. **Manager** transaction/metadata for the reader and `JobRepository`.
2. **Broker** request delivery/ack mechanics.
3. **Worker** transaction writing business data.
4. **Worker-to-manager** reply delivery/ack.
5. **Manager** recording `StepExecution` progress/contributions.

There is no default guarantee that these five operations commit or roll back atomically together. For example, a worker finishes writing data, commits its DB transaction, and then crashes **before sending the reply to the manager**: the manager never observes success, yet the side effect already exists.

```mermaid
sequenceDiagram
    participant M as Manager + JobRepository
    participant B as Request broker
    participant W as Remote worker
    participant D as Business DB
    participant R as Reply broker
    M->>B: ChunkRequest(sequence=17, items)
    B->>W: Delivery
    W->>D: BEGIN / process / write / COMMIT
    D-->>W: Commit succeeded
    Note over W,R: Worker crashes before sending reply
    M-->>M: Waits for reply / times out per config
    B->>W: May redeliver request
    W->>D: Reprocesses same business items
    Note over W,D: Idempotent writer must protect outcome
    W->>R: ChunkResponse
    R->>M: Reply arrives, possibly late
```

In Spring Batch Integration 5.2, the manager's `ChunkMessageChannelItemWriter` dispatches chunks and gathers contributions from `ChunkResponse`; it also enforces reply wait limits. This mechanism coordinates the manager **but is not an end-to-end exactly-once certificate** for payments/APIs/files at destination systems.

### Failure Window Matrix

| Where Failure Occurs | What Manager May See | What Business Sink May Have | Safe Recovery |
| --- | --- | --- | --- |
| Before request is successfully sent | No reply, chunk may be unrecorded | No side effects | Restart/re-read from checkpoint and verify broker |
| Request sent successfully, manager crashes | Metadata may lag behind sent messages | Worker may not have run or may have already run | Reconcile in-flight requests; idempotent writer if replayed |
| Worker receives request then fails before DB commit | No success reply | Transaction rolled back if configured properly | Bounded broker redelivery/worker retry |
| **Worker commits then crashes before reply** | Manager may not see success | **Data already written** | Deduplicate by business key; do not double-add/insert |
| Reply lost or arrives after timeout | Manager sees pending/timeout per config | Worker may have already completed | Inspect business sink; handle late reply, never guess "not run" |
| Manager receives reply then crashes before durable checkpoint | Metadata may not reflect full result | Worker data already committed | Restart may reprocess; verify idempotency |
| Broker delivers duplicate request | Two runs may execute concurrently | Risk of duplicate/out-of-order overwrites | Unique keys/transactions or inbox deduplication |
| Worker triggers API side effect before DB commit, then DB rolls back | Manager may see failure | API already executed | API-side idempotency key or outbox/saga |
| Manager already FAILED while old worker still running | Operator might restart too early | Data keeps changing underneath | Drain/stop/reconcile in-flight work before restarting |

This table describes **possible scenarios**, not a claim that a default implementation handles every case identically. Timeouts, broker acknowledgements, transactions, retries, threading models, and lifecycles must be tested in a realistic environment.

## 4. Stable Identity: Use Business Item Keys, Not Transient IDs

A critical design requirement is that every business operation has a consistent identifier across **retries, broker redeliveries, and Batch restarts**.

For example, suppose a job processes transactions for a specific `snapshotId`. Define:

```text
runKey          = "settlement-2026-11-25-v1"
paymentId       = 912345
operation       = "normalize"
idempotencyKey  = (runKey, paymentId, operation)
```

If a worker receives the same payment twice, both must resolve to **a single logical outcome**.

### Why Not Use `JobExecutionId` Alone?

A single `JobInstance` can span **multiple JobExecutions** across restarts. If `jobExecutionId` is used as the sole deduplication key, a restarted run gets a new ID and fails to recognize payments written by the prior run. Similarly, broker message IDs or chunk sequences can shift when item grouping or reader restarts change.

Use a delivery-independent business key such as `(runKey, paymentId)`; `runKey` must be anchored to the **JobInstance/logical processing unit** and preserved on restart. If multiple mutations of the same payment can occur, include `paymentVersion` or snapshot version and define a clear upsert policy.

| Identifier | Useful For | Risk as Sole Idempotency Key |
| --- | --- | --- |
| `JobInstanceId` or identifying JobParameters | Linking restarts of one logical job | Too coarse when multiple items share a job |
| `JobExecutionId` | Distinguishing each launch/restart attempt | **Changes** across restarts |
| `StepExecutionId` | Querying metadata of a single step execution | Not a business item identifier |
| Broker Message ID | Tracing delivery | Redelivery/republication can generate a new ID |
| Chunk sequence | Correlating request/reply within one orchestration flow | Not inherently stable across chunk boundary changes or restarts |
| `(runKey, paymentId, operation/version)` | Per-item business idempotency | Requires clear versioning and run key policies |

**Do not** use entire payloads containing sensitive data as message keys or metric tags; use short, stable technical IDs and protect business data as required.

## 5. Spring Batch Integration 5.2.x Architecture Example

This skeleton clarifies where to place the **reader**, **worker processor/writer**, request/reply channels, and restart state. It is **not a runnable application out of the box**: it needs imports, Spring Integration transport adapters, schemas, JobRepository, transaction managers, manager/worker deployments, compatible serializers, and broker infrastructure.

### 5.1. Input and Output DTOs

```java
public record PaymentCommand(
        String runKey,
        long paymentId,
        String currency,
        BigDecimal grossAmount) implements Serializable {}

public record NormalizedPayment(
        String runKey,
        long paymentId,
        String currency,
        BigDecimal netAmount) {}
```

`PaymentCommand` is sent over message transport and must match middleware serialization/mapping. If using a JSON serializer, configure DTO/type header mappings, schema versions, and test version skew between manager and workers. Implementing `Serializable` does not mean every broker uses Java serialization by default or that unrestricted Java deserialization should be enabled.

Output `NormalizedPayment` only needs to exist on the worker in this example. Its fields are immutable values, so the processor does not need to share mutable state.

### 5.2. Manager Reader with Stable Input

```java
@Bean("remotePaymentReader")
@StepScope
JdbcPagingItemReader<PaymentCommand> remotePaymentReader(
        DataSource dataSource,
        @Value("#{jobParameters['runKey']}") String runKey,
        @Value("#{jobParameters['snapshotId']}") String snapshotId) {

    return new JdbcPagingItemReaderBuilder<PaymentCommand>()
            .name("remotePaymentReader")
            .dataSource(dataSource)
            .selectClause("SELECT id, currency, gross_amount")
            .fromClause("FROM payment_snapshot")
            .whereClause("WHERE snapshot_id = :snapshotId")
            .parameterValues(Map.of("snapshotId", snapshotId))
            .sortKeys(Map.of("id", Order.ASCENDING))
            .pageSize(100)
            .rowMapper((rs, rowNum) -> new PaymentCommand(
                    runKey,
                    rs.getLong("id"),
                    rs.getString("currency"),
                    rs.getBigDecimal("gross_amount")))
            .build();
}
```

The manager maintains `ItemStream` state and persists checkpoints per `StepExecution`. The `payment_snapshot` table holds **fixed data** for a snapshot/run (e.g., materialized from source before running), not just a live table filtered by date while continuously mutated.

- `id` is a unique sort key within `snapshotId`.
- `snapshotId` and `runKey` must stay identical between the failed run and restart.
- Production requires an index on `(snapshot_id, id)` and query plan verification.
- Never change page size, filter rules, sort keys, schema, or mapping logic across restarts without assessing checkpoint impact.
- Each `PaymentCommand` carries `runKey` so workers do not have to read a `currentJob` singleton in a separate process.

### 5.3. Manager Step with Request/Reply

Spring Batch Integration 5.2 provides `RemoteChunkingManagerStepBuilderFactory`. Example:

```java
@Bean("remotePaymentManagerStep")
TaskletStep remotePaymentManagerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        @Qualifier("remotePaymentReader")
        ItemStreamReader<PaymentCommand> reader,
        @Qualifier("managerRequests") MessageChannel requests,
        @Qualifier("managerReplies") PollableChannel replies) {

    var factory = new RemoteChunkingManagerStepBuilderFactory(
            jobRepository, transactionManager);

    RemoteChunkingManagerStepBuilder<
            PaymentCommand, NormalizedPayment> builder =
            factory.get("remotePaymentManager");

    return builder
            .chunk(100)
            .reader(reader)
            .outputChannel(requests)
            .inputChannel(replies)
            .build();
}
```

Key details:

- `remotePaymentManager` is the manager `StepExecution` name.
- `chunk(100)` is the commit interval/dispatch unit on the manager; workers may have widely varying processing times.
- `reader(reader)` runs on the manager; do not put a reader on remote chunking workers.
- `outputChannel(requests)` sends `ChunkRequest` messages to middleware.
- `inputChannel(replies)` is a **`PollableChannel`** receiving `ChunkResponse`, per the 5.2 API.
- The builder creates `ChunkMessageChannelItemWriter` and reply-gathering mechanics; do not add a business `ItemWriter` directly to the manager builder.
- The manager's transaction manager does not automatically extend into a distributed transaction with worker DBs.

```java
@Bean("remotePaymentJob")
Job remotePaymentJob(
        JobRepository jobRepository,
        @Qualifier("remotePaymentManagerStep") Step managerStep) {

    return new JobBuilder("remotePaymentJob", jobRepository)
            .start(managerStep)
            .build();
}
```

You can use `@EnableBatchIntegration` to autowire the builder factory as in the 5.2 docs instead of instantiating the factory manually. With Spring Boot, pick one consistent JobRepository/Batch Integration configuration strategy; avoid mixing auto-configuration and manual `@EnableBatchProcessing` in ways that create unintended duplicate repository/launcher beans.

### 5.4. Worker Processor and Writer

```java
@Bean("paymentProcessor")
ItemProcessor<PaymentCommand, NormalizedPayment> paymentProcessor() {
    BigDecimal factor = new BigDecimal("0.98");

    return input -> new NormalizedPayment(
            input.runKey(),
            input.paymentId(),
            input.currency().trim().toUpperCase(Locale.ROOT),
            input.grossAmount()
                    .multiply(factor)
                    .setScale(2, RoundingMode.HALF_EVEN));
}
```

The processor creates a new output per item and holds no mutable fields. This uses a mock rounding rule; real financial workflows must have verified normalization/fee/currency rules.

The writer configuration below uses PostgreSQL with unique key `(run_key, payment_id)`:

```sql
CREATE TABLE processed_payment (
    run_key         varchar(100) NOT NULL,
    payment_id      bigint       NOT NULL,
    currency        varchar(3)   NOT NULL,
    net_amount      numeric(20,2) NOT NULL,
    processed_at    timestamptz  NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (run_key, payment_id)
);
```

```java
@Bean("idempotentPaymentWriter")
JdbcBatchItemWriter<NormalizedPayment> idempotentPaymentWriter(
        DataSource workerDataSource) {

    return new JdbcBatchItemWriterBuilder<NormalizedPayment>()
            .dataSource(workerDataSource)
            .sql("""
                INSERT INTO processed_payment
                    (run_key, payment_id, currency, net_amount)
                VALUES
                    (:runKey, :paymentId, :currency, :netAmount)
                ON CONFLICT (run_key, payment_id) DO NOTHING
                """)
            .itemSqlParameterSourceProvider(item ->
                    new MapSqlParameterSource()
                            .addValue("runKey", item.runKey())
                            .addValue("paymentId", item.paymentId())
                            .addValue("currency", item.currency())
                            .addValue("netAmount", item.netAmount()))
            .assertUpdates(false)
            .build();
}
```

When two messages carrying the same payment arrive, the unique constraint prevents **two rows** with the same key. `assertUpdates(false)` is appropriate because `ON CONFLICT DO NOTHING` can affect 0 rows.

**Limitation:** This is a simple "first write wins" policy. If a reprocessed item carries a new version or different amount, silently doing `DO NOTHING` can hide anomalies. Production should validate payload/version or use conditional UPSERTs, log conflicts, and report mismatches. Any other writes must share the transaction or an appropriate idempotency strategy to consider the business operation complete.

### 5.5. Worker Flow and Transaction Boundaries

```java
@Bean("paymentWorkerFlow")
IntegrationFlow paymentWorkerFlow(
        @Qualifier("workerRequests") MessageChannel requests,
        @Qualifier("workerReplies") MessageChannel replies,
        @Qualifier("paymentProcessor")
        ItemProcessor<PaymentCommand, NormalizedPayment> processor,
        @Qualifier("idempotentPaymentWriter")
        ItemWriter<NormalizedPayment> writer) {

    return new RemoteChunkingWorkerBuilder<
            PaymentCommand, NormalizedPayment>()
            .itemProcessor(processor)
            .itemWriter(writer)
            .inputChannel(requests)
            .outputChannel(replies)
            .build();
}
```

`RemoteChunkingWorkerBuilder` builds `ChunkProcessorChunkHandler` along with a Spring Integration `IntegrationFlow`. Workers **do not need a worker `Step` in the manager's JobRepository** just to handle remote chunks, unlike remote partitioning.

However, to ensure DB rollback when a worker fails, you must configure **proper transactions on the message listener/inbound endpoint and worker-side resources**. Never assume the builder above automatically wraps broker receive, worker DB commit, and reply publish in one transaction. Inspect acknowledgement modes, local/JTA transactions if applicable, retries, and broker DLQ policies. Sending a reply before the DB commits breaks the meaning of "worker finished."

### 5.6. Internal Channels Are Not a Distributed Broker

On the manager, `managerRequests` can be a `DirectChannel` and `managerReplies` a `QueueChannel`; on the worker, `workerRequests` and `workerReplies` are internal channels. However, **merely declaring those channels does not transport messages across two JVMs**.

```text
Manager JVM:
  managerRequests (MessageChannel)
     -> outbound adapter
     -> broker destination payment.requests

  broker destination payment.replies
     -> inbound adapter
     -> managerReplies (PollableChannel)

Worker JVM(s):
  broker destination payment.requests
     -> inbound adapter
     -> workerRequests (MessageChannel)
     -> ChunkProcessorChunkHandler
     -> workerReplies (MessageChannel)
     -> outbound adapter
     -> broker destination payment.replies
```

You can use JMS, AMQP/RabbitMQ, or another transport via appropriate Spring Integration adapters. Pick one broker stack and explicitly define serializers, delivery guarantees, durable queues, TTL, redelivery, consumer concurrency, receive timeouts, and dead-letter policies. A reply queue shared across multiple managers must have **routing/correlation and isolation** so replies from another job are never misread.

## 6. What Spring Batch Can Recover — and Cannot Automatically Recover

### 6.1. JobRepository and Reader Checkpoints

JobRepository helps:

- Identify `JobInstance` via job name + identifying JobParameters.
- Record `JobExecution`, `StepExecution`, `BatchStatus`, and `ExitStatus` history.
- Persist `ExecutionContext` for reader and step restarts.
- Prevent disallowed launches, such as the same JobInstance already running or completed under default semantics.

However, JobRepository **does not replace** a record of "which business items committed in the worker DB" unless the application enforces such constraints and reconciliation itself. Standard remote chunking workers do not open a separate `StepExecution` per chunk in JobRepository the way remote partitioning does.

### 6.2. Replies and `StepContribution`

`ChunkResponse` wraps the chunk processing result, including `StepContribution` and correlation metadata. The manager uses incoming replies to aggregate progress. When messages arrive late or fail, metadata counters may **not be an exact count of existing business side effects**.

For example, if an `ON CONFLICT DO NOTHING` writer receives the same payment again, `writeCount` reflects item writer/`StepContribution` semantics rather than necessarily equaling the number of **newly** inserted rows. For business reconciliation, query `processed_payment` by `runKey` and the source snapshot.

### 6.3. A Timeout Is Not a Remote Rollback

If the manager times out waiting for a reply, there is no guarantee the worker stopped or its transaction rolled back. The worker may still be running, committing, or sending the reply. Never treat a timeout as a signal to wipe all worker-written data or endlessly resend messages.

Follow an operational procedure to determine real state:

1. Check broker request/reply queues, pending/in-flight message counts, and DLQ.
2. Check worker logs by correlation and business keys.
3. Query the business sink by `runKey` and committed key counts.
4. Check manager `StepExecution` status; wait for, stop, or reconcile in-flight workers.
5. Only when safe, restart the exact JobInstance or run an intentional reprocess.

## 7. Recommended Restart Policy

### Step 1 — Lock In the JobInstance Inputs

Identifying parameters such as `snapshotId`, `runKey`, and transformation version policies must bind to an immutable dataset. The reader must have a unique sort key and a restorable checkpoint. If live input mutates, paging/offsets can miss or duplicate items after restart even with a deduplicating writer.

Example:

```java
JobParameters parameters = new JobParametersBuilder()
        .addString("runKey", "settlement-2026-11-25-v1", true)
        .addString("snapshotId", "snapshot-2026-11-25-v1", true)
        .toJobParameters();
```

When restarting **the same JobInstance**, reuse the matching identifying values. Adding a new identifying `run.id` just to "make it run" typically creates a different JobInstance and can cause unintended replay.

### Step 2 — Define Per-Item Idempotency

Every worker must derive outcomes from `(runKey, paymentId, operation/version)`, not from thread, message ID, or chunk sequence. Use unique constraints and transactions; when writing to APIs/files/queues, use target-side idempotency keys or outbox/inbox patterns.

**Never use an in-memory `Set<PaymentId>` singleton inside a worker for deduplication:** workers can span multiple JVMs and in-memory state vanishes on crash.

### Step 3 — Protect the Worker Commit / Reply Boundary

Enforce the rule: workers emit a success reply **only after** the write commits under configured semantics. When the broker and database use separate transactions, receive acknowledgements and reply publishing must be designed to survive crashes. Policy should tolerate reprocessing (at-least-once) at failure boundaries and rely on idempotency.

### Step 4 — Distinguish Retryable Errors from Stop Errors

- **Transient:** DB deadlocks, brief network blips, broker timeouts — bounded retry with backoff.
- **Permanent/business:** malformed amounts, data contract violations, missing snapshot — record failure with root cause, decide skip/quarantine/reprocess per business policy.
- **Unknown:** uncertain whether request committed — **reconcile** before resending or marking success.

Never infinitely retry a payload that consistently fails; use a DLQ and controlled data-remediation workflows.

### Step 5 — Close/Reconcile In-Flight Work Before Restarting

Ensure **two managers** cannot accidentally orchestrate the same JobInstance and run key concurrently. An old worker may still be writing even after the manager timed out; establish draining, attempt/generation verification, and overlap prevention. Never edit `BATCH_JOB_EXECUTION` directly to force `STARTED` to `FAILED` without proof that the process has stopped.

### Step 6 — Restart and Post-Verify

After fixing the root cause, restart via standard Spring Batch mechanisms for eligible executions. Run source-to-target reconciliation by `runKey` and business keys before publishing downstream; a `COMPLETED` job status **alone is insufficient** to prove zero missing or duplicate records in external systems.

## 8. Reconciliation SQL: What Was Actually Written?

Suppose the source snapshot table is keyed by `(snapshot_id, id)`. A finished or failed job can be evaluated with the following queries.

### 8.1. Expected Source Item Count

```sql
SELECT COUNT(*) AS expected_items
FROM payment_snapshot
WHERE snapshot_id = :snapshotId;
```

### 8.2. Total Worker-Written Items

```sql
SELECT COUNT(*) AS committed_items
FROM processed_payment
WHERE run_key = :runKey;
```

### 8.3. Source Items Missing at Destination

```sql
SELECT s.id
FROM payment_snapshot s
LEFT JOIN processed_payment p
  ON p.payment_id = s.id
 AND p.run_key = :runKey
WHERE s.snapshot_id = :snapshotId
  AND p.payment_id IS NULL
ORDER BY s.id;
```

If the processor applies valid filtering, add the exact **approved predicate** to the query. If the source allows duplicate IDs across tenants, join keys must include tenant/version accordingly.

### 8.4. Destination Records Not Belonging to Snapshot

```sql
SELECT p.payment_id
FROM processed_payment p
LEFT JOIN payment_snapshot s
  ON s.id = p.payment_id
 AND s.snapshot_id = :snapshotId
WHERE p.run_key = :runKey
  AND s.id IS NULL;
```

These queries investigate missing/duplicate items by business key instead of relying solely on `readCount`/`writeCount`. In production, index these lookups and avoid huge full scans under heavy load; consider dedicated reconciliation tables and partitioned queries.

## 9. Caution When Replaying by Chunk ID

In remote chunking, `ChunkRequest` and `ChunkResponse` carry sequence/correlation for the manager to match replies. However:

- The same business item may land in a different chunk after restart if `chunkSize`, reader state, filters, or source data changed.
- Sequence numbers are not business keys guaranteed to persist across job versions.
- Messages can be redelivered by the broker with the same sequence, or republished by the app with a new message ID.
- A chunk holds multiple items: if a worker processes part of it and crashes with non-transactional external side effects, chunk ID alone cannot tell which items committed.

**Recommendation:** Deduplicate at the **business item** level and persist commit outcomes by `runKey/paymentId`. Use chunk correlation for tracking/awaiting replies, not as the sole correctness mechanism.

When chunk-level pre-aggregation is unavoidable, create a contribution identifier that is **durable and stable across replays**, record it in the same transaction as the aggregate, and define partial failure handling explicitly. If that cannot be guaranteed, per-item staging followed by post-barrier aggregation is usually far easier to prove correct.

## 10. When Can You Trust a "Success" Reply?

Consider three types of signals:

| Signal | What You Can Infer | What You Cannot Infer |
| --- | --- | --- |
| Broker confirms request receipt | Transport accepted message per configuration | Worker committed business data |
| Worker sends success `ChunkResponse` | Worker flow reports chunk succeeded per its processing config | An atomic distributed transaction with manager JobRepository occurred |
| Manager StepExecution COMPLETED | Spring Batch recorded manager step completion per lifecycle | Every out-of-transaction side effect was strictly exactly-once |

A system requiring "accurately settled/closed books" must add a **business completion contract**, such as:

- Output rows per run key contain all expected business keys.
- No records exist from another version/snapshot.
- All required outbox events were created and delivered per policy.
- No stale requests/workers are still writing to the same run key out of control.
- Aggregations/checksums across business dimensions match the source.

Never use the `writeCount` metric as the sole basis for releasing financial reports.

## 11. Handling Late Replies, Duplicate Replies, and Shared Queues

If manager job A stops while request A remains in the broker and a worker replies later, manager job B or a restarted run A might be sharing the reply queue.

Risks:

1. A reply from a previous execution is consumed by the new execution's listener.
2. Replies lacking correlation or misrouted get credited to another job.
3. Duplicate replies inflate reported counts twice if the application increments counters manually.
4. One broker queue accumulates messages from different jobs, inflating receive timeouts.
5. A worker running newer code processes payloads sent by an older manager, causing schema/semantic mismatches.

Mitigations:

- Configure reply destinations/selectors/correlation compatible with your version's `ChunkResponse`.
- Avoid having multiple managers from different JobInstances consume a single `PollableChannel` without routing isolation.
- Configure TTL, retention, and DLQ policies; never drop "unrecognized" replies without reconciliation.
- Log `jobName`, `jobInstanceId`, `jobExecutionId`, `stepExecutionId`, request sequence, message ID, run key, and reply status under access-controlled logging.
- Enforce serializer/schema versioning; deploy compatible manager/worker pairs or drain traffic during upgrades.

Spring Batch Integration does inspect JobInstance-related metadata on replies; still, choosing proper queue topologies and message governance remains the application's responsibility. Never rely on a single framework check to guarantee correctness across every multi-tenant or late-reply edge case.

## 12. Failure/Restart Testing: Mandatory Matrix

The best test is **reproducible fault injection** using test containers/brokers and a real database or Testcontainers matching production engines. Tests routed entirely over `DirectChannel` do not prove behavior under broker timeouts or redeliveries.

| Scenario | How to Inject Fault | What Must Be Proven |
| --- | --- | --- |
| Happy path | 1 manager, 2 workers, 1,000 items | Manager COMPLETED; all business keys present; zero duplicates |
| Worker crash before commit | Kill worker right before DB commit | No partial committed writes if transaction is configured properly; request has recovery path |
| **Worker crash after commit before reply** | Fault injection between commit and reply publish | Replay creates no duplicates; manager reaches terminal state after recovery |
| Lost reply | Drop reply or sever reply adapter | Manager does not treat request as succeeded; timeout can be investigated |
| Duplicate request | Redeliver same payload 2–3 times | Single final business outcome per idempotency key |
| Late reply | Return reply after manager timeout/restart | Not credited to another job; correlation handled cleanly |
| Manager crash after send | Kill manager while requests are in-flight | Data after restart has no missing or duplicate business processing |
| Stale reader checkpoint | Kill after worker commit but before manager metadata persist | Restart re-reads from checkpoint; writer deduplicates accurately |
| Permanent data error | Invalid item always fails | Bounded retries, DLQ/quarantine, no infinite loop |
| 2 JobExecutions with same run key | Intentionally trigger collision outside standard workflow | Locking/deployment policy prevents overlapping writes or flags conflict |
| Broker down | Stop broker while manager is sending | Job fails/stops diagnosably; restarts cleanly after broker recovers |
| Data skew | 1% of chunks are much slower | Timeouts/backpressure wide enough; no retry storms |

### Writer Idempotency Integration Test

After configuring reader/processor/writer and schema, construct **a fixed `NormalizedPayment`** and invoke the writer twice in **two separate transactions** against a PostgreSQL test database:

```java
NormalizedPayment item = new NormalizedPayment(
        "settlement-2026-11-25-v1",
        912345L,
        "USD",
        new BigDecimal("98.00"));

Runnable writeOnce = () -> transactionTemplate.executeWithoutResult(
        status -> {
            try {
                writer.write(new Chunk<>(List.of(item)));
            } catch (Exception ex) {
                throw new IllegalStateException("Test writer failed", ex);
            }
        });

writeOnce.run();
writeOnce.run();

Long count = jdbcTemplate.queryForObject("""
    SELECT COUNT(*)
    FROM processed_payment
    WHERE run_key = ? AND payment_id = ?
    """,
    Long.class,
    "settlement-2026-11-25-v1",
    912345L);

assertEquals(1L, count);
```

This is a **test logic template** to place inside a test class providing `writer`, `transactionTemplate`, `jdbcTemplate`, and required imports. The callback wraps checked exceptions from `ItemWriter.write` into runtime exceptions so transactions roll back cleanly. Calling the writer twice and leaving one row proves **destination table idempotency for the same payload**; it does not yet prove end-to-end manager/broker restart. For workers calling APIs or writing outbox records, test those side effects separately.

### End-to-End Test on the Exact JobInstance

1. Prepare an immutable `payment_snapshot` for `snapshotId` and set `runKey`.
2. Launch `remotePaymentJob`, triggering a worker failure in the target window.
3. Capture `JobExecutionId` and broker/sink state evidence; confirm the execution failed or stopped safely.
4. Once the execution is `FAILED`/`STOPPED` and eligible, restart via standard Spring Batch mechanisms; **do not add a new identifying JobParameter**.
5. After the final job is COMPLETED and in-flight work settles, run source/target reconciliation SQL.
6. Compare results against a sequential baseline on the same snapshot (using a separate run key if the two runs are independent).
7. Verify no late replies altered another job and no payments were written with the wrong version.

Never assume a process kill flips `BatchStatus.STARTED` to `FAILED` immediately; maintain operational procedures to confirm the process truly stopped and resolve anomalous statuses via Spring Batch APIs/rules rather than directly editing metadata tables.

## 13. Metrics to Observe Before and After Restart

| Metric | Why It Is Needed |
| --- | --- |
| JobInstanceId / JobExecutionId / StepExecutionId | Separates restart attempts and traces manager history |
| Run key / snapshot ID / transformation version | Reliably links input to the business sink |
| Reader checkpoint and expected item count | Determines how much input the manager read and where restart resumes |
| Requests sent, in-flight, redelivered, DLQ | Shows whether the broker still holds pending work |
| Replies received, timeouts, late/invalid correlation | Investigates mismatches between manager and workers |
| Business committed rows per run key | Source of truth for persisted results |
| Unique conflict count / payload mismatch | Detects legitimate retries vs. mutated input data |
| Worker processing p95/p99, broker lag | Tunes realistic timeouts and concurrency levels |
| Manager and worker DB pool/lock wait/CPU/GC | Distinguishes resource bottlenecks from message delivery issues |

When choosing timeouts, avoid thresholds lower than p99 chunk time plus queue lag and expected recovery time. Conversely, infinite timeouts leave jobs hung and hard to diagnose. Set deadlines, backoff, and alerts aligned with SLAs; never treat timeouts as a rollback mechanism.

### Throughput Cost of Correctness

Unique constraints, inbox/outbox tables, and reconciliation tables add I/O overhead. However, stripping those safeguards for higher benchmark numbers usually just shifts costs into manual data cleanup after duplicates or lost work occur. Measure **end-to-end throughput including retries/restarts/reconciliation**, not just chunks/second on the happy path.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "Worker sent success so it is definitely exactly-once" | No atomic transaction across manager/broker/worker DB | Idempotency and durable reconciliation |
| Deduplicating by `JobExecutionId` | Restart gets a new ID and writes duplicates | Business key per JobInstance/run key |
| Assuming lost reply = worker never ran | Worker may have already committed | Query DB and broker in-flight before replaying |
| Tracking "processed" via worker `ConcurrentHashMap` | Lost on JVM death, not shared across workers | DB unique constraint/inbox |
| Changing chunk size/sort logic on restart | Input gets grouped/re-read differently | Keep snapshot, reader checkpoint, and mapping stable |
| Using `MessageChannelPartitionHandler` for remote chunking | Confuses two distributed models | Use RemoteChunkingManager/Worker builders |
| Letting two managers share an unrouted reply queue | Replies can enter the wrong job | Correlation/routing and isolation |
| Infinite redelivery on invalid payloads | Poison messages cause retry storms | Bounded retries, DLQ, quarantine |
| Worker sends reply before business DB commit | Manager may mark success prematurely | Enforce transaction/ack/reply ordering |
| Purging broker queue when job fails | Risks losing unreconciled requests/replies | Drain/reconcile through controlled procedures |
| Forcing `STARTED` to `FAILED` via SQL | Bogus metadata, risk of two concurrent executions | Verify workers/manager stopped and use operational APIs |
| Not testing failure windows | Happy path passes, production hits duplicates | Inject faults at every boundary |

## 15. Production Deployment Checklist

- [ ] Clearly separate remote **chunking** and remote **partitioning**; the remote chunking manager owns the reader.
- [ ] Manager JobRepository and input snapshot are persisted durably with proper backup and retention.
- [ ] Identifying JobParameters and `runKey/snapshotId` stay unchanged when restarting the same JobInstance.
- [ ] Reader checkpoint has a unique sort key and does not read from an uncontrolled mutating source.
- [ ] Business writer is idempotent per item, backed by unique constraints and a conflict policy for payload/version diffs.
- [ ] Transactions and acknowledgements for request receive, business commit, and reply send are explicitly defined.
- [ ] Broker requests/replies have retention, correlation, timeouts, DLQ, and late-reply handling procedures.
- [ ] No stale manager/worker can overlap on the same run key without locking or reconciliation safeguards.
- [ ] Procedures exist to diagnose `STARTED/FAILED/STOPPED/UNKNOWN` execution states after crashes.
- [ ] Tests cover worker crash **after commit before reply**, lost replies, manager crashes, duplicate deliveries, and restarts.
- [ ] Reconciliation SQL checks for missing/extra business keys before downstream publishing.
- [ ] Metrics track broker lag, request/reply timeouts, conflicts, worker DB commits, and p95/p99 chunk times.
- [ ] Drain/stop procedures and schema-compatible rolling upgrades exist for manager/workers.
- [ ] Tune worker concurrency/batch size only after correctness under failures is verified.

## References

- [Spring Batch 5.2 — Remote Chunking / Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration/sub-elements.html): manager-reader, worker-processor/writer model, `ChunkMessageChannelItemWriter`, and request/reply adapter examples.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): comparing remote chunking and partitioning.
- [Spring Batch 5.2 API — EnableBatchIntegration](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/config/annotation/EnableBatchIntegration.html): configuring `RemoteChunkingManagerStepBuilderFactory` and `RemoteChunkingWorkerBuilder`.
- [Spring Batch 5.2 API — RemoteChunkingManagerStepBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/RemoteChunkingManagerStepBuilder.html): request output channel, reply pollable channel, chunking, and manager Step.
- [Spring Batch 5.2 API — RemoteChunkingWorkerBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/RemoteChunkingWorkerBuilder.html): worker IntegrationFlow, processor, and writer.
- [Spring Batch 5.2 API — ChunkResponse](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/ChunkResponse.html): correlation, status, and StepContribution of worker replies.
- [Spring Batch 5.2 — Batch Domain](https://docs.spring.io/spring-batch/reference/5.2/domain.html): `JobInstance`, `JobExecution`, `StepExecution`, and `ExecutionContext`.
- [Spring Batch 5.2 — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html): restart/checkpoint semantics for readers and steps.

**Key takeaway:** Restarting remote chunks is not just calling `JobOperator` or replaying requests. **Manager checkpoints, broker delivery, worker commits, and replies are not atomic by default**. A recoverable design must rest on **stable input snapshots, persistent business item identities across restarts, idempotent writers, explicit correlation/timeouts, and committed-result reconciliation**. Only after verifying every failure window — especially **worker commit followed by lost reply** — should you scale workers and concurrency to match real resources.
