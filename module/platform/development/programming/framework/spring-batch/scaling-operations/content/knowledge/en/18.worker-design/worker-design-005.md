# Workers Committing Independently by Transaction in Spring Batch

## 1. The Problem: Who Actually Commits in Distributed Processing?

When Spring Batch processes a `Step` within a single JVM, we usually see a familiar loop: **read a chunk → process → write → commit**. But once the manager dispatches work to workers on other machines, there is no longer a single local transaction spanning every operation.

For example, the manager reads 100 orders and sends a `ChunkRequest` over JMS. Worker A receives the request, computes results, and writes to its database. Suppose the manager uses transaction `Tx-M` and the worker uses transaction `Tx-W`:

- `Tx-M` governs work on the manager: reading, step status, and sending requests per the configured messaging infrastructure.
- `Tx-W` governs data mutations performed by the worker in its database.
- Broker ACKs and `ChunkResponse` messages occur at separate points and are not automatically enrolled into `Tx-M` or `Tx-W`.

**Workers committing independently by transaction** means each worker has an explicit commit/rollback boundary for its assigned unit of work. The manager cannot rely solely on rolling back its own transaction to automatically undo a transaction already committed on another worker. Even when both sides share the same physical database, transactions opened in **two separate processes/sessions** are still not the same transaction by default.

This lesson belongs to the **Worker Design** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The module covers scaling Spring Batch for large data workloads via multi-threaded steps, parallel steps, partitioning, and distributed processing; measuring bottlenecks, protecting thread safety, handling retry/restart, operating jobs, and choosing architectures based on real resources. Understanding exact commit boundaries is essential to scaling without duplicating or losing business effects.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish transactions across the **manager step**, **remote chunk worker**, **remote partition worker**, **JMS listener**, and **JobRepository**.
2. Configure a worker writer that commits multiple items in **a single DB transaction** using `TransactionTemplate`, independent of the manager's transaction.
3. Use unique constraints and operation keys to guarantee **idempotent business effects** when requests are redelivered.
4. Analyze failure windows before/after DB commit, before/after ACK, and when replies are lost.
5. Design rollback/retry/restart handling and test correctness across multiple workers.

> **Illustrative versions:** Spring Batch **5.2.x**, Spring Batch Integration, Spring Integration **6.x**, Spring Framework **6.x**, Java 17+, and `jakarta.jms`. SQL idempotency examples in the hands-on section use **PostgreSQL**. Spring Batch 6.x introduces some builder/API differences; avoid mixing code across major versions.

## 2. Distinguishing Transaction Boundaries

```mermaid
sequenceDiagram
    autonumber
    participant M as Manager Step
    participant Q as JMS Request Queue
    participant W as Worker
    participant DB as Worker Database
    participant R as JMS Reply Queue
    M->>M: Tx-M reads/batches chunk and sends request
    M->>Q: ChunkRequest
    Note over M,Q: Request sent does not mean worker committed
    Q->>W: Deliver request (one delivery)
    W->>DB: Tx-W BEGIN
    W->>DB: Process/write multiple items
    W->>DB: Tx-W COMMIT
    DB-->>W: Data durably persisted
    W->>R: ChunkResponse(success)
    Note over Q,W: JMS request ACK/commit per container config
    R->>M: Deliver ChunkResponse
    Note over R,M: JMS reply ACK/commit is independent
    M->>M: Aggregate StepContribution and metadata
```

This diagram illustrates a **happy-path logical flow**, not a strict ACK ordering guarantee across all adapters. In practice, JMS session transactions, DB transactions, and reply publishing may complete at different moments. How the listener handles exceptions determines whether the broker redelivers the request.

| Boundary | Commit/Rollback Unit | Managed By | Limitation |
| --- | --- | --- | --- |
| Manager transaction | Local activity of the manager step | Manager-side `PlatformTransactionManager` | Does not roll back DB writes committed by a worker |
| **Worker DB transaction** | SQL/data writes within the worker's transaction | `DataSourceTransactionManager`, `JdbcTransactionManager`, or compatible TX manager | Does not commit/roll back JMS delivery or non-DB systems |
| JMS request ACK/session transaction | Request delivery from broker to worker | Broker + listener container/session | ACK does not prove exactly-once business effects |
| JMS reply ACK/session transaction | Reply delivery from broker to manager | Broker + reply listener | ACK does not prove the manager durably aggregated the reply |
| `JobRepository` metadata transaction | `StepExecution`, `ExecutionContext`, checkpoints | Job repository and its transaction manager | May not be atomic with worker DB if using separate resources |

### 2.1. ACID Is Local, Not Cross-JVM by Default

For a **properly configured single database transaction**, all SQL statements participating in that transaction either commit together or roll back together. However, Spring's `@Transactional` or `TransactionTemplate` bound to one transaction manager **does not automatically create a distributed transaction** spanning two databases, a broker, and a remote API.

If a worker touches two databases or both writes to a DB and sends messages, the ACID guarantees of a `DataSourceTransactionManager` apply only to the resource it manages. For atomic commits across multiple resources, JTA/XA can be considered when drivers/brokers support it and operational cost is acceptable; many systems instead choose **at-least-once delivery + idempotency + outbox/inbox + reconciliation**.

### 2.2. When Is “One Chunk = One Commit” True?

In a **chunk-oriented worker step** (such as remote partitioning), Spring Batch `StepBuilder...chunk(size, transactionManager)` places a transaction boundary around each chunk executed by the worker step. Behavior depends on how the reader/writer participate in the transaction, skip/retry/rollback rules, and checkpoints.

In **remote chunking**, Spring Batch 5.2's `RemoteChunkingWorkerBuilder` builds an `IntegrationFlow` and `ChunkProcessorChunkHandler`, yet **provides no dedicated `transactionManager(...)` method**. Therefore, you cannot assume a single DB transaction wraps the entire chunk just by calling `.itemWriter(...)`: you must explicitly configure transaction boundaries in the worker (for example, `TransactionTemplate` inside the writer when the processor is pure, or a transactional wrapper/service covering both processing and writing).

If the processor already called an API or wrote to a DB **before** the writer opened its transaction, the writer's transaction **cannot roll back** those prior side effects. The design rule in the upcoming example is: **keep the processor pure; perform all data-mutating SQL inside the writer transaction**.

## 3. Differences Between Remote Chunking and Remote Partitioning

| Aspect | Remote Chunking Worker | Remote Partitioning Worker |
| --- | --- | --- |
| What does the manager send? | `ChunkRequest<T>` containing pre-read items | Request to run a `StepExecution`/partition with `ExecutionContext` |
| Who reads primary data? | Manager | Worker step typically reads its assigned range itself |
| What does the worker run? | Message handler invoking `ItemProcessor`/`ItemWriter` | A full Spring Batch worker `Step` |
| Business transaction boundary | Must be ensured in handler/writer or flow | Managed by the worker step/chunk's transaction manager |
| Worker-side metadata | Usually no separate `JobRepository` step per chunk | Has a worker `StepExecution` linked to `JobRepository` |
| Key retry scenarios | Broker redelivery, handler errors, lost replies | Step/chunk rollback, skip/retry, and worker step restart |
| Scope never to exceed | Only items inside the request | Only data within `ExecutionContext`/manifest |

Both models exhibit **independent worker-side commits** governed by each worker's resources and configuration; the manager is the coordinator. Never treat a manager's `COMPLETED` status as proof that every **external side effect** occurred only once: reconcile against actual business state.

## 4. Four Invariants for Designing Worker Transactions

A reliable worker must satisfy:

**Invariant A — All-or-nothing inside the worker's transaction:** for the same chunk in our example and the same DB, either every valid change commits or none of that chunk's changes commit. If you opt for per-item commits instead of per-chunk commits, explicitly document that different contract and handle partial success.

**Invariant B — Idempotency:** re-receiving the same logical operation never applies the business effect a second time. “Running logic twice” may be acceptable; “charging twice” usually is not.

**Invariant C — Confinement:** workers process only items inside the assigned request/partition and never query extra out-of-scope items when idle or after failures.

**Invariant D — Outcome observability:** final outcomes can be determined from the DB state or operation ledger, not solely from JMS ACKs or a “processed” log line.

These invariants cover different concerns: transactions protect **atomicity**, idempotency protects **replay safety**, confinement protects **scope**, and observability enables **recovery and reconciliation**.

### 4.1. What Rollback Cannot Undo

Suppose a worker executes:

```text
1. Write two rows in a DB transaction.
2. Send an email directly.
3. Write a third row.
4. Third row fails -> DB transaction rolls back.
```

The two DB rows roll back, yet the sent email **cannot be recalled**. Likewise, REST API calls do not participate in DB transactions. When non-DB side effects exist, use a **transactional outbox**, API idempotency keys, or an explicit orchestration/reconciliation design rather than expecting local rollback to undo the outside world.

### 4.2. Input Sources Must Stay Immutable Across Retry/Restart

If a worker receives a `ChunkRequest` containing IDs, keep the underlying data meaning for those IDs stable or bind to an appropriate version/snapshot. For partition workers, `ExecutionContext` carrying tenant/range/file versions must remain identical on restart. Never let workers recompute `MIN/MAX`, widen ranges, or read “new” files to make up for rolled-back work.

## 5. Practice: One Transaction per Chunk in a Remote Worker

This example uses **PostgreSQL**, **Spring Batch 5.2**, and **Spring Integration JMS**. The manager sends a deterministic `ChunkRequest<OrderCommand>` containing multiple commands; the worker persists normalized results to the DB.

Requirements:

- Each chunk is **committed as a whole or rolled back as a whole** by the worker for the SQL statements in the example.
- The same command may arrive multiple times, yet the business result is applied only once per **operation key**.
- A command for tenant A must never write into tenant B.
- If the 75th command in a chunk fails, the preceding 74 commands must also not commit in that attempt.

### 5.1. Creating a Schema with a Unique Operation Key

```sql
-- PostgreSQL. The tables below reside on the same DataSource
-- and use the same worker transaction manager.
CREATE TABLE processed_operation (
    batch_key VARCHAR(100) NOT NULL,
    tenant_id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,
    operation VARCHAR(40) NOT NULL,
    PRIMARY KEY (batch_key, tenant_id, order_id, operation)
);

CREATE TABLE normalized_order (
    tenant_id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,
    normalized_value VARCHAR(200) NOT NULL,
    PRIMARY KEY (tenant_id, order_id)
);
```

**Both tables must share the same DB transaction** in this example. `processed_operation` is the unique proof of logical operation `(batch_key, tenant_id, order_id, operation)`; `normalized_order` holds the outcome. If a result write fails, rolling back the transaction rolls back both the marker and the output data.

`batch_key` must be a **stable business key** across retries/restarts. If business rules require “each order may be charged only once ever,” a key tied to a **single batch run** is insufficient: a new batch run with a new `batch_key` could re-execute the operation. In that case, use an operation ID whose business meaning is independent of job runs.

### 5.2. Request DTO

```java
import java.io.Serializable;

public record OrderCommand(
        String batchKey,
        long tenantId,
        long orderId,
        String normalizedValue
) implements Serializable {}
```

In this example, the manager reads or builds `OrderCommand`s from a pinned input list. Workers never scan the database to invent extra commands when receiving a chunk. Payloads must share the exact schema/version across manager and workers; if using Java serialization during prototyping, restrict allowed classes and avoid deserializing untrusted payloads. Production systems should use an explicitly versioned codec.

### 5.3. Independent Writer Transaction via `TransactionTemplate`

```java
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

import javax.sql.DataSource;

@Configuration
public class WorkerDbConfig {

    @Bean("workerDbTransactionManager")
    public PlatformTransactionManager workerDbTransactionManager(
            DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }

    @Bean
    public ItemWriter<OrderCommand> transactionalOrderWriter(
            JdbcTemplate jdbc,
            @Qualifier("workerDbTransactionManager")
            PlatformTransactionManager transactionManager) {

        TransactionTemplate tx = new TransactionTemplate(transactionManager);

        return chunk -> tx.executeWithoutResult(status -> {
            for (OrderCommand command : chunk.getItems()) {
                if (command.batchKey() == null
                        || command.batchKey().isBlank()
                        || command.tenantId() <= 0
                        || command.orderId() <= 0
                        || command.normalizedValue() == null
                        || command.normalizedValue().isBlank()) {
                    throw new IllegalArgumentException(
                            "Invalid order command; reject entire chunk");
                }

                // PostgreSQL: claiming the operation must run in the same
                // DB transaction as the business update.
                int inserted = jdbc.update("""
                        INSERT INTO processed_operation
                            (batch_key, tenant_id, order_id, operation)
                        VALUES (?, ?, ?, 'NORMALIZE')
                        ON CONFLICT
                            (batch_key, tenant_id, order_id, operation)
                        DO NOTHING
                        """,
                        command.batchKey(),
                        command.tenantId(),
                        command.orderId());

                if (inserted == 1) {
                    jdbc.update("""
                            INSERT INTO normalized_order
                                (tenant_id, order_id, normalized_value)
                            VALUES (?, ?, ?)
                            ON CONFLICT (tenant_id, order_id)
                            DO UPDATE SET
                                normalized_value =
                                    EXCLUDED.normalized_value
                            """,
                            command.tenantId(),
                            command.orderId(),
                            command.normalizedValue());
                }
                // inserted == 0 means the logical operation
                // was already claimed/committed in another transaction.
                // Do not reapply the business effect.
            }
        });
    }
}
```

**Atomicity:** `TransactionTemplate` begins and commits a DB transaction around the **entire loop**. `JdbcTemplate` must share the **same `DataSource`** as the transaction manager. If the 75th row throws `DataAccessException` or validation throws `IllegalArgumentException`, the transaction template rolls back both markers and data mutations for all preceding items in the chunk.

**Idempotency:** the unique constraint protects workers racing on the same operation key. If the broker redelivers a request after a prior worker committed, `INSERT ... ON CONFLICT DO NOTHING` returns 0 for existing keys, so the code **skips re-writing** the business output. Never use an in-RAM `HashSet` for deduplication: memory vanishes on worker restarts and does not coordinate across instances.

**Scope of guarantees:** this example applies only to data within the **same PostgreSQL transaction**, with a side-effect-free processor. If a processor calls an API or the writer emits an event directly before commit, non-DB side effects still risk duplication or loss. When events must be emitted upon commit, use a **transactional outbox**: insert the event into an outbox table in the same DB transaction, then publish via a separate dispatcher with idempotent downstream consumers.

**Do not infer exact inserted row counts from `ChunkResponse`:** a worker might receive 100 items where 20 operations already committed in a prior attempt and get skipped. `StepContribution`/`WRITE_COUNT` recorded by the framework/processor does not automatically equal newly inserted rows in `normalized_order`. To count “new inserts,” record a dedicated metric or ledger entry inside the transaction.

### 5.4. What Happens When Two Workers Receive the Same Request?

Suppose workers A and B simultaneously attempt to insert `(batch-01, tenant=7, order=900, NORMALIZE)`:

1. The unique constraint forces both transactions to contend on **the exact same logical operation**.
2. One transaction inserts successfully; the other waits or hits a conflict depending on transaction timing.
3. Once the winning transaction commits, the other insert executes `ON CONFLICT DO NOTHING` and skips writing the output again.
4. If the first transaction rolls back, the waiting transaction proceeds to claim and write the result.

Guaranteeing “only one worker commits the effect” comes from the **database constraint**, not from assuming the broker will never redeliver a message.

### 5.5. Caveat When One Chunk Contains Multiple Operations with the Same Key

If a single chunk repeats two `OrderCommand`s sharing `(batchKey, tenantId, orderId, NORMALIZE)` with different `normalizedValue`s, the loop applies the first and ignores the second. That may not match business rules! Before going to production, clarify:

- Are duplicate logical operations **valid retries** that must carry identical payloads, or malformed data?
- When the same key carries a conflicting payload, should the job **fail fast** instead of treating it as already processed?
- Should items be deduplicated/normalized at the manager before dispatching chunks?

For strict requirements, store a `payloadHash` or version in the ledger and compare on conflict; mismatches should raise an error/audit record for human review rather than being silently ignored.

## 6. Wiring the Transactional Writer into a Remote Chunking Worker

In Spring Batch 5.2, `RemoteChunkingWorkerBuilder` constructs an `IntegrationFlow` backed by `ChunkProcessorChunkHandler`. Below is a worker setup wired to JMS: all worker instances share the **request queue** and scale independently.

```java
import jakarta.jms.ConnectionFactory;
import org.springframework.batch.integration.chunk.RemoteChunkingWorkerBuilder;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.channel.DirectChannel;
import org.springframework.integration.config.EnableIntegration;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.integration.jms.dsl.Jms;

@Configuration
@EnableIntegration
public class TransactionalChunkWorkerConfig {
    private static final String REQUESTS = "batch.orders.requests";
    private static final String REPLIES = "batch.orders.replies";

    @Bean
    public DirectChannel inboundChunks() {
        return new DirectChannel();
    }

    @Bean
    public DirectChannel outboundReplies() {
        return new DirectChannel();
    }

    @Bean
    public IntegrationFlow brokerToWorker(
            ConnectionFactory connectionFactory,
            @Qualifier("inboundChunks") DirectChannel chunks) {
        return IntegrationFlow
                .from(Jms.messageDrivenChannelAdapter(connectionFactory)
                        .destination(REQUESTS))
                .channel(chunks)
                .get();
    }

    @Bean
    public IntegrationFlow processingFlow(
            @Qualifier("inboundChunks") DirectChannel chunks,
            @Qualifier("outboundReplies") DirectChannel replies,
            @Qualifier("transactionalOrderWriter")
            ItemWriter<OrderCommand> writer) {
        return new RemoteChunkingWorkerBuilder<OrderCommand, OrderCommand>()
                .itemWriter(writer)
                .inputChannel(chunks)
                .outputChannel(replies)
                .build();
    }

    @Bean
    public IntegrationFlow workerToBroker(
            ConnectionFactory connectionFactory,
            @Qualifier("outboundReplies") DirectChannel replies) {
        return IntegrationFlow.from(replies)
                .handle(Jms.outboundAdapter(connectionFactory)
                        .destination(REPLIES))
                .get();
    }
}
```

`processingFlow` uses the **local writer transaction** from Section 5.3. The worker handler sends a `ChunkResponse` based on processing outcome. On the manager side, `ChunkMessageChannelItemWriter` sends `ChunkRequest<OrderCommand>` to `batch.orders.requests` and receives replies from `batch.orders.replies`. Both sides must agree on schemas/serialization, destinations, message headers, and error policies.

**Important:** this code illustrates only the bidirectional plumbing; it does not yet configure broker persistence, consumer transactions/ACKs, DLQs, durable replies, routing across multiple managers, or recovery. Never assume `TransactionTemplate` puts JMS ACKs/replies inside the same DB transaction.

### 6.1. Timeline of a Successful Request

```text
Manager Step:
    create ChunkRequest #17 -> publish to broker

Worker A:
    receive #17
    -> TransactionTemplate: BEGIN DB
    -> INSERT processed_operation + INSERT/UPDATE normalized_order
    -> COMMIT DB  [business milestone is durable]
    -> handler creates/sends ChunkResponse #17
    -> JMS request ACK per listener transaction/configuration

Manager Step:
    receive ChunkResponse #17
    -> aggregate StepContribution/metadata
```

This is a conceptual timeline: **the relative order of reply publishing versus request ACK is not fixed by default** across all adapters/containers. The invariant is that the worker's DB commit **cannot automatically roll back** if the manager later times out or crashes.

### 6.2. When Does a Transaction Need to Span Both Processor and Writer?

The writer-transaction pattern fits when:

- The processor performs only pure calculations, validation, and in-memory DTO normalization.
- All relevant writes/side effects live in the writer against the same DB resource.
- A replay produces the same logical operation ID and identical output (or mismatches are caught).

If the processor **writes audit records, makes HTTP calls, or updates a DB** before the writer runs, design a boundary spanning both or move those side effects into the writer/service. You can use `@Transactional` on a **public** service invoked through a Spring proxy from the handler; do not expect `@Transactional` on a private method or self-invocation to activate a proxy. External side effects still require idempotency/outbox because the annotation governs only resources managed by the transaction manager.

## 7. In Remote Partitioning: The Worker Step Commits Chunks Itself

Remote partitioning differs from remote chunking in that the manager assigns **a partition** (typically an `ExecutionContext` holding an ID range, file, or tenant) for a worker to run as a `Step`. The worker reads its assigned source slice, processes/writes, and commits each chunk.

In Spring Batch 5.x, wiring a transaction manager on the **worker step**:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;

// Inside the worker application's @Configuration class.
// scopedReader and scopedWriter must be declared separately,
// retrieving tenant/range from stepExecutionContext via @StepScope.
@Bean
public Step partitionWorkerStep(
        JobRepository jobRepository,
        @Qualifier("workerDbTransactionManager")
        PlatformTransactionManager workerDbTx,
        @Qualifier("scopedReader") ItemReader<OrderCommand> scopedReader,
        @Qualifier("scopedWriter") ItemWriter<OrderCommand> scopedWriter) {

    return new StepBuilder("partitionWorkerStep", jobRepository)
            .<OrderCommand, OrderCommand>chunk(100, workerDbTx)
            .reader(scopedReader)
            .writer(scopedWriter)
            .build();
}
```

Here `scopedWriter` is a standard SQL writer using `JdbcTemplate` **without opening a separate `REQUIRES_NEW` transaction**; the transaction is supplied by `StepBuilder.chunk(100, workerDbTx)`. Reader and writer must enforce the assigned scope, for example:

```sql
SELECT tenant_id, order_id, normalized_value
FROM pending_orders
WHERE tenant_id = :tenantId
  AND order_id >= :startInclusive
  AND order_id < :endExclusive
ORDER BY order_id;
```

The manager cannot roll back chunks already committed by a worker merely because the manager process loses connectivity. Each worker step owns its `StepExecution` and work metadata; step outcomes are managed via partitioning mechanics. Consistency between the **worker business DB** and **JobRepository** depends on resources and transaction managers:

- If metadata and business data share **the same transactional resource** and genuinely participate in one local transaction, certain operations can commit together.
- If `JobRepository` lives in a different DB or uses a different transaction manager, data commits and checkpoint/metadata commits **are not automatically atomic**; crashing between those points may require replay.
- In all cases, the **manager process's** transaction manager never merges automatically with transactions running inside worker processes.

Never “fix” skewed metadata by manually marking a partition `COMPLETED` without inspecting side effects. Rely on restart contracts, idempotency, and reconciliation.

### 7.1. Warning on `REQUIRES_NEW` and Nested Transactions

Suppose a worker step processes a chunk inside transaction `Tx-C`, while the writer calls a `@Transactional(propagation = REQUIRES_NEW)` service to commit each item:

```text
Tx-C BEGIN
  item 1 -> REQUIRES_NEW commits to DB
  item 2 -> REQUIRES_NEW commits to DB
  item 3 -> exception
Tx-C ROLLBACK
```

Already-committed independent inner transactions **do not roll back** when `Tx-C` rolls back. As a result, a failed chunk leaves durable side effects from items 1–2. That may be intentional in a partial-commit system, yet it is **no longer chunk-level all-or-nothing**.

Similarly, `@Transactional(noRollbackFor = ...)`, swallowed exceptions, or errors converted into success responses can cause the TX to commit even when business outcomes are incomplete. Explicitly document and test rollback rules; never assume every exception rolls back under every configuration.

### 7.2. Worker Transactions Are Not Cross-Partition Transactions

If worker A processes partition `[1, 5001)` and worker B processes `[5001, 10001)`, each worker/step has its own transactions. Worker B's successful commits **are not automatically rolled back** if worker A fails. The manager may mark the job failed or trigger a restart of the failed partition, while completed partitions typically do not re-run according to metadata.

Consequently, data and side effects must tolerate **partial progress across partitions**. If business rules demand “entire job or nothing,” batch partitioning with local per-chunk commits **does not provide job-wide atomicity out of the box**. You can achieve that via staging tables + validation + atomic final publish, versioned datasets, or a dedicated compensating workflow.

## 8. Failure Matrix for Independent Worker Commits

This is the most critical section for separating whether a worker **committed**, **ACKed**, and **notified the manager**.

| Failure Moment | Possible DB State | What Broker/Manager Sees | Action Required |
| --- | --- | --- | --- |
| Manager reads/batches chunk; request not yet persisted by broker | No worker assigned; no worker DB commit | Request may be lost depending on send/commit boundary | Verify producer persistence and reader checkpoint/restart |
| Broker stores request; worker has not received it | DB untouched | Message sits pending in queue | Ensure broker durability, worker health, and suitable TTL |
| Worker receives request, dies **before opening DB TX** | No DB writes | Request may redeliver | Bounded retries; do not mint a new operation ID |
| Worker writes 70/100 items, dies **before DB commit** | If in a single DB TX, all 70 writes roll back | Request may redeliver | Verify the transaction truly wraps the writer |
| Worker **commits DB**, dies before JMS ACK/reply | All 100 effects may be durable | Broker may redeliver; manager still waits | Idempotency keys and reconciliation |
| Worker publishes reply, yet request ACK fails | DB may be committed; reply may exist | Same request may reach another worker | DB-level dedup; handle/reconcile duplicate replies |
| Manager inbound JMS ACKs reply, then crashes before reading RAM channel | Worker DB committed | Reply left broker without manager aggregation | Durable reply path or audit/ledger recovery |
| Manager fails on timeout while worker is still running | Worker may commit late | Step/JobExecution fails; late reply arrives | Check outcomes before retry; handle stale replies |
| Partition worker commits DB; metadata update fails | Business DB holds side effects | Repository may schedule work for re-run | Align transactions where feasible; idempotency on restart |

### 8.1. Counterexample to “Rolling Back Manager Rolls Back Workers”

```text
T1  Manager starts Tx-M, sends ChunkRequest #23.
T2  Worker A receives #23, starts Tx-W.
T3  Worker A processes 100 items and COMMITs Tx-W.
T4  Network between broker and manager drops; reply never arrives.
T5  Manager hits timeout, rolls back/fails the current processing step.
T6  Worker DB still retains the results of those 100 items.
T7  If manager resends #23, side effects may repeat.
```

There is no way for a local rollback on the manager to reach back to T3 and undo the worker's committed transaction. You need **idempotent retries** or an explicit compensation/reconciliation workflow.

### 8.2. Request ACK and Reply Are Two Distinct Signals

In remote chunking over JMS:

- **JMS request ACK/session commit** tells the broker that one request **delivery** completed per listener semantics; it does not prove both business DB and reply succeeded.
- **`ChunkResponse`** reports the Spring Batch Integration processing result (success/failure, sequence, contribution).
- **JMS reply ACK/session commit** tells the broker that one reply **delivery** was consumed; it does not prove the manager durably updated `StepExecution`.

In some flows, the handler may **wrap errors into a failure `ChunkResponse`** so the request message is ACKed because the flow completed normally. In other flows, an exception propagates to the JMS listener, rolling back the session so the broker redelivers the request. Never observe a single failure and assume the broker will automatically retry. Inspect how `ChunkProcessorChunkHandler`, error channels, and listener containers interact in your application version.

### 8.3. Scenario: “Worker Commits, Then Reply Never Arrives”

```mermaid
flowchart TD
    A["Worker receives ChunkRequest"] --> B["BEGIN DB TX"]
    B --> C["Write operation marker + business rows"]
    C --> D{"DB transaction commits?"}
    D -->|"No"| E["Rollback; request can retry"]
    D -->|"Yes"| F["Business effect is durable"]
    F --> G{"Reply publish succeeds?"}
    G -->|"Yes"| H["Manager correlates ChunkResponse"]
    G -->|"No/crash"| I["Manager unaware of outcome"]
    I --> J["Reconcile via operation key"]
    J --> K["Idempotent replay or reply recovery"]
```

On the right branch, **never default to “resend the chunk and treat it as undone.”** Determine whether the business operation already committed; if replayed, the writer must prevent duplicate side effects. The same issue occurs if replies land in an in-RAM `QueueChannel` and are lost after ACK.

## 9. Multi-Resource Transactions: Design Options

| Solution | Mechanism | Best When | Tradeoffs to Accept |
| --- | --- | --- | --- |
| **Single DB TX + idempotent worker** | Commit data and operation markers in one DB | Main side effects live in one DB | Broker may redeliver; reply reconciliation needed |
| **Transactional outbox** | Write data + event intent in one DB TX; dispatcher publishes later | Must update DB and emit events together | Events may publish twice; consumers must dedup |
| **Transactional inbox/dedup** | Record completed operations/requests alongside business writes | At-least-once messaging, multiple workers | Key management, retention, and replay policies |
| **XA/JTA** | Coordinator manages multi-resource XA commits | Strict multi-resource atomicity with supported infra | High complexity, timeouts, recovery, and ops cost |
| **Staging + publish** | Workers write to isolated staging/version; publish on job completion | Readers must never see partial job data | Requires validation, promote/rollback, and version management |
| **Compensating workflow** | Issue compensating actions for committed side effects | System-wide atomic rollback is impossible | Compensations can also fail; needs audits and idempotency |

### 9.1. Outbox Does Not Mean Exactly-Once Publishing

Example when a worker finishes a chunk:

```sql
BEGIN;
INSERT INTO processed_operation (...) VALUES (...);
UPDATE business_table SET ... WHERE ...;
INSERT INTO outbox_event (event_id, payload, status)
VALUES (:eventId, :payload, 'NEW');
COMMIT;
```

These three writes share **one DB transaction** when using the same connection/resource. A dispatcher reads `outbox_event` and publishes events to the broker. If the dispatcher publishes successfully and crashes before marking the row sent, the event may be republished. Hence consumers still require idempotency by `eventId`; outbox closes the gap of **committing business DB without recording intent to publish**, rather than eliminating duplicate delivery altogether.

### 9.2. Never Open Per-Item Transactions When Chunk-Level Commit Is Required

A code smell:

```java
for (OrderCommand command : chunk.getItems()) {
    // If each call opens a separate REQUIRES_NEW transaction:
    service.processAndCommit(command);
}
```

If the 80th item fails, the preceding 79 transactions have already committed and **cannot be rolled back as a chunk** by an outer transaction. That may be valid when business logic permits partial commits, yet it changes status tracking, replay, compensation, and metrics. For **chunk-scoped transactional commits**, use one explicit transaction covering all SQL operations that must be atomic, or justify why per-item commits were chosen.

## 10. Testing Commit, Rollback, and Duplicates on PostgreSQL

Never inspect only `ChunkResponse.isSuccessful()` or log lines to conclude worker transactions work. Write **integration tests that query DB state after commit/rollback**.

### 10.1. Testing That Duplicate Deliveries Do Not Reapply Business Effects

The snippets below assume tests have run migrations creating the two tables from Section 5, wired `transactionalOrderWriter` and `JdbcTemplate`, and isolated test data per case. Each `batchKey` is unique per test to avoid cross-test interference.

```java
import org.junit.jupiter.api.Test;
import org.springframework.batch.item.Chunk;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.jdbc.core.JdbcTemplate;

import static org.junit.jupiter.api.Assertions.assertEquals;

class WorkerCommitIntegrationTest {
    @Autowired
    @Qualifier("transactionalOrderWriter")
    private ItemWriter<OrderCommand> writer;

    @Autowired
    private JdbcTemplate jdbc;

    @Test
    void replaySameChunkDoesNotCreateAnotherOperation() throws Exception {
        OrderCommand command =
                new OrderCommand("tx-test-repeat", 7L, 9001L, "NORMALIZED");

        writer.write(Chunk.of(command)); // First delivery
        writer.write(Chunk.of(command)); // Simulates message redelivery

        Integer operationCount = jdbc.queryForObject(
                "SELECT COUNT(*) FROM processed_operation " +
                "WHERE batch_key = ? AND tenant_id = ? AND order_id = ?",
                Integer.class,
                "tx-test-repeat", 7L, 9001L);

        Integer resultCount = jdbc.queryForObject(
                "SELECT COUNT(*) FROM normalized_order " +
                "WHERE tenant_id = ? AND order_id = ?",
                Integer.class,
                7L, 9001L);

        assertEquals(1, operationCount);
        assertEquals(1, resultCount);
    }
}
```

This test proves only that a **logical operation** is not reapplied in the sample DB. If the system makes HTTP calls or sends emails outside the transaction, separate tests must assert external side-effect counts—you cannot infer them from two `COUNT(*)` queries.

### 10.2. Testing That a Mid-Chunk Error Rolls Back **All** SQL

Because `normalized_value` is `VARCHAR(200)` in PostgreSQL, a 201-character string triggers a constraint/data error and fails the transaction. Use a different `batchKey` from the previous test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.batch.item.Chunk;
import org.springframework.dao.DataAccessException;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void failureInSecondItemRollsBackFirstItemToo() {
    OrderCommand good =
            new OrderCommand("tx-test-rollback", 7L, 9002L, "OK");
    OrderCommand tooLong =
            new OrderCommand("tx-test-rollback", 7L, 9003L, "x".repeat(201));

    assertThrows(DataAccessException.class,
            () -> writer.write(Chunk.of(good, tooLong)));

    Integer committedOperations = jdbc.queryForObject(
            "SELECT COUNT(*) FROM processed_operation " +
            "WHERE batch_key = ?",
            Integer.class,
            "tx-test-rollback");

    Integer committedOutputs = jdbc.queryForObject(
            "SELECT COUNT(*) FROM normalized_order " +
            "WHERE tenant_id = ? AND order_id IN (?, ?)",
            Integer.class,
            7L, 9002L, 9003L);

    assertEquals(0, committedOperations);
    assertEquals(0, committedOutputs);
}
```

This is a **test method** meant to live inside the same test class/fixture as Section 10.1, not a standalone Java file. Do not wrap the test itself in an auto-rolling-back test framework transaction if you want to verify actual writer commits from another connection; manage test fixtures and transactions intentionally.

### 10.3. Testing Contention Between Two Worker Instances

Run two identical requests across **two separate connections/transactions** (e.g., two worker JVMs or threads with separate transaction contexts) racing to claim the same operation key. Expected behavior:

- Exactly one marker row is committed for the logical operation.
- Exactly one meaningful business effect is persisted.
- No unhandled deadlocks or infinite retries occur on concurrent insert conflicts.
- If one worker fails/rolls back before commit, the other worker can still commit cleanly.

**Note:** calling `writer.write(...)` twice sequentially **does not prove** concurrency safety. You need a test with overlapping transactions to exercise constraints and timeout policies.

### 10.4. Testing Precision-Timed Crashes

| Test Case | Simulation | Passing Criterion |
| --- | --- | --- |
| Crash before worker DB commit | Kill worker while transaction is uncommitted | No markers/outputs remain from the aborted attempt |
| Crash after DB commit, before reply | Inject failure right after writer succeeds, before reply publish | Broker may redeliver; DB keeps exactly one logical operation |
| Broker redelivers same request | Controlled session rollback or disconnect | Another worker processes it without duplicating side effects |
| Reply sits on broker, manager crashes | Stop manager before reply receive/aggregation | Recoverable/reconcilable without false success |
| Reply ACKed into RAM, manager crashes | Stop after inbound adapter, before polling/processing | Production design recovers or reconciles safely |
| Partition worker commits DB, metadata commit fails | Block `JobRepository` update after business write | Restart does not duplicate logical effects |
| Two requests share operation with differing payloads | Send different `normalizedValue` with same operation key | Mismatch detected/audited rather than silently accepted |
| Single item fails mid-chunk of 100 items | Throw DB exception at 75th item | Entire DB TX rolls back; zero unintended partial commits |

Run failure injection only in isolated test/staging environments with dedicated data and brokers—never kill production workers “to test” without an incident plan.

## 11. Diagnostics Across Metadata, Broker, and DB

### 11.1. Three Metric Layers Must Align in *Meaning*, Not Necessarily in Raw Count

| Layer | Sample Metrics | Interpretation |
| --- | --- | --- |
| **Transport** | requests delivered, acknowledged, redelivered, DLQ | Delivery/ACK counts; not equivalent to unique business operations |
| **Worker DB** | transaction commits, rollbacks, unique operation keys | Evidence of durably persisted mutations |
| **Batch manager** | `READ_COUNT`, `WRITE_COUNT`, `COMMIT_COUNT`, `StepExecution.STATUS` | Framework-level job/step tracking |

For example, given 100 logical operations, if one worker commits the entire chunk yet the reply is lost, the broker redelivers the request and a second worker receives 100 items:

```text
Logical operations       : 100
Broker deliveries        : 2 (same ChunkRequest, two attempts)
Items delivered to worker: 200 (100 x 2)
New DB operation markers : 100
Duplicate operations     : 100 (skipped by the second writer)
```

These numbers are illustrative; they differ in raw value yet remain completely consistent. The goal is **100 unique business operations** committed, not forcing `deliveries=1`.

### 11.2. SQL to Detect Duplicate Markers and Orphaned Data

The unique constraint on `processed_operation` prevents **two duplicate marker rows for the same key**, yet you should still audit orphaned rows caused by legacy bugs, out-of-transaction writes, or other systems:

```sql
-- Result written without a corresponding marker
-- (e.g., checking a specific batch).
SELECT r.tenant_id, r.order_id
FROM normalized_order r
LEFT JOIN processed_operation p
  ON p.tenant_id = r.tenant_id
 AND p.order_id = r.order_id
 AND p.operation = 'NORMALIZE'
 AND p.batch_key = :batchKey
WHERE p.order_id IS NULL;
```

**Interpret carefully:** `normalized_order` rows might have been created by a **different batch** than the queried `:batchKey`. In that case, rows returned are not necessarily errors; for exact reconciliation, store the owning batch/operation ID on the target table or use an audit table with strong linkage. Never run the query above to auto-delete rows without verified ownership rules.

To count committed logical operations:

```sql
SELECT batch_key,
       COUNT(*) AS committed_logical_operations
FROM processed_operation
WHERE batch_key = :batchKey
GROUP BY batch_key;
```

### 11.3. Spring Batch Metadata

```sql
SELECT STEP_NAME, STATUS, READ_COUNT, WRITE_COUNT,
       COMMIT_COUNT, ROLLBACK_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_NAME;
```

In **remote partitioning**, each worker step has its own `StepExecution` and checkpoints. In **remote chunking**, the manager aggregates contributions from `ChunkResponse`s and typically does not create a new worker `StepExecution` row per request. Never treat this single table as complete proof of business DB transactions when metadata and business databases commit across independent boundaries.

### 11.4. Minimal Logging/Tracing

```text
jobInstanceId=501
jobExecutionId=902
chunkSequence=17
workerInstance=worker-b
logicalBatchKey=batch-2026-11-26
requestAttempt=2
dbTransactionOutcome=COMMITTED
newLogicalOperations=0
duplicatesSuppressed=100
replyPublished=true
elapsedMs=...
```

These are **recommended business log fields**, not all built-in Spring Batch fields. Never log raw payloads, tokens, passwords, or PII. Timestamps between workers and manager can drift due to clock skew; use trace IDs and measure per-hop duration rather than subtracting timestamps across unsynchronized hosts.

## 12. Performance: How Do Independent Transactions Affect Throughput?

Let:

- `C`: items per chunk;
- `T_w(C)`: worker processing/commit duration per chunk (seconds);
- `N`: number of actively busy workers;
- `R_m`: manager item production rate (items/sec);
- `R_b`: broker/network capacity after serialization (items/sec);
- `R_d`: DB/downstream capacity (items/sec).

Simple theoretical ceiling:

\[
R_{\mathrm{job}} \lesssim
\min\left(R_m,\ \frac{N\times C}{T_w(C)},\ R_b,\ R_d\right)
\]

With eight workers, each completing two 100-item chunks/sec, worker capacity is roughly **1,600 items/sec**. Yet if the DB can sustain only 900 items/sec, adding more workers will not push past the DB ceiling; connection wait or lock contention may even worsen.

### 12.1. Overly Long Transactions

If a chunk holds 10,000 items, workers may hold locks for a long time, generate heavy redo/WAL logs, and raise timeout/deadlock risk. When item 9,999 fails, the entire chunk rolls back—costing far more recovery time than smaller chunks.

### 12.2. Overly Short Transactions

If a chunk holds a single item, transaction begin/commit overhead, network round-trips, and broker messaging dominate total runtime. Increasing chunk size moderately improves throughput, provided you measure serialized message sizes and p95/p99 latencies—not just item counts.

### 12.3. Adding Workers Raises DB Concurrency

With 20 workers each running 10 concurrent consumers against a DB connection pool capped at 50 connections, 200 concurrent transactions cannot all make progress. Measure **DB connection waits, lock waits, deadlocks, commit latency, and broker queue backlog**; size worker concurrency and pools to real infrastructure capacity rather than CPU core counts alone.

### 12.4. Risks of Too Low or Too High an Isolation Level

`READ_COMMITTED` combined with unique constraints typically suffices for key-based idempotent inserts in our PostgreSQL example. However, complex business rules depending on **multiple rows and aggregate conditions** may require explicit locks, optimistic versioning, `SERIALIZABLE`, or data-model changes. `SERIALIZABLE` introduces serialization failures requiring proper **full-transaction** retries, and still does not eliminate message redelivery or non-DB side effects.

Match isolation levels to concrete business invariants rather than blindly picking “the highest level” and expecting broker and manager to stay magically synchronized.

## 13. Common Anti-Patterns

### 13.1. “If the Manager Rolls Back, Every Worker Rolls Back”

**False:** a worker in another process already committed a local DB transaction. Without a cross-resource/JVM transaction coordinator, rolling back the manager cannot undo that commit. Sound designs tolerate partial progress using idempotent replay and reconciliation.

### 13.2. “Putting `@Transactional` on Every Method Is Enough”

**False:** annotations depend on Spring AOP proxies/self-invocation, which transaction manager is selected, propagation, exception rollback rules, and participating resources. If a writer is called by a handler while `@Transactional` sits on a private method or self-invocation, the transaction may not apply as expected.

The fix is defining **one clear transaction owner** for the worker's business DB using a properly proxied service or `TransactionTemplate`, then verifying by intentionally throwing on the last item of a chunk and inspecting the DB.

### 13.3. “Broker ACK Proves Data Committed”

**False:** ACK speaks only to delivery. A handler might ACK after catching/swallowing an error, or the DB might commit before the broker receives ACK. Track the **DB operation ledger** and business replies independently of ACKs.

### 13.4. “Worker Sending a Success Response Means Exactly-Once Processing”

**False:** `ChunkResponse` reports what the handler observed; the response can be lost after worker commit, or the request can redeliver before ACK. Success responses do not replace idempotency, unique constraints, and failover testing.

### 13.5. “Write the Marker First, Then Do the Business Write in Another Transaction”

**False:**

```text
Tx 1: INSERT processed_operation -> COMMIT
Tx 2: UPDATE business_table      -> crash before COMMIT
```

When the request redelivers, the marker already exists, so the worker may **skip a business operation that never finished**. Marker and business effect must commit together when using this deduplication pattern. If they live in separate systems, a dedicated consistency workflow is required.

### 13.6. “One Global In-Memory Set Prevents Duplicates”

**False:** a process crash wipes the Set, and multiple worker instances cannot safely share local memory. Durable DB unique constraints/ledgers provide far stronger protection for same-resource side effects.

### 13.7. “Mint a New Operation Key on Every Request Delivery”

**False:** a retried or redelivered request receives a brand-new key, defeating deduplication. Keys must bind to the **logical unit of work** and remain stable across retries and restarts per business rules.

### 13.8. “Catch All Exceptions and Return Success So the Job Continues”

**False:** suppresses failure signals and can commit the JMS request despite a DB rollback. Classify transient vs. permanent errors, send failure responses or throw exceptions per worker/broker policy, and ensure the manager observes failures. If skipping is desired, define explicit skip policies and audits.

### 13.9. “Rolling Back Worker Chunks Makes the Whole Job Atomic”

**False:** other chunks/partitions may already have committed. A failed job **does not mean the target system is untouched**. Use staging/versioned publishing if downstream readers must see only complete datasets.

### 13.10. “Add More Workers to Fix Every Throughput Problem”

**False:** the DB may already be the bottleneck. Adding workers worsens contention, deadlocks, and timeouts, driving retry rates higher. Measure DB commit latency, `connection wait`, broker backlog, and throughput before scaling.

## 14. Pre-Production Checklist for Independent Worker Commits

- [ ] A clear **transaction owner** is defined for the worker DB, with resources managed by the transaction manager.
- [ ] For remote chunking, workers do not assume the builder provides a DB transaction; writer/service transactions are configured explicitly.
- [ ] For remote partitioning, the worker step's `StepBuilder.chunk(size, transactionManager)` uses the proper transaction manager and scoped reader/writer.
- [ ] Processors introduce no unintended out-of-transaction side effects; non-DB APIs/events use idempotency/outbox where needed.
- [ ] Chunks requiring all-or-nothing semantics have been tested by failing the final item and verifying full DB rollback.
- [ ] Operation keys are **stable business keys**, unique and invariant across broker redelivery or job restarts.
- [ ] Dedup markers and business writes commit in **the same DB transaction** with real unique constraints.
- [ ] Two workers racing on the same operation key have been tested across two separate connections/transactions.
- [ ] No unintended `REQUIRES_NEW` exists on the write path when chunk atomicity is required.
- [ ] Input/partition scopes are pinned stably; workers never pull data outside `ChunkRequest`/`ExecutionContext`.
- [ ] Broker uses persistent delivery, bounded redelivery/backoff, DLQ, quotas, and monitoring.
- [ ] Listener ACK/rollback and error-channel propagation are verified against a real broker.
- [ ] Reply destinations/correlation support multiple managers, with durable replies/reconciliation for manager crashes.
- [ ] Manager timeouts are never treated as proof a worker didn't commit; all replays are guarded.
- [ ] `JobRepository` and business DB have explicit consistency handling if governed by separate transaction managers.
- [ ] Crashes before/after worker DB commit, before/after JMS ACK, lost replies, and `JobInstance` restarts have been tested.
- [ ] `chunkSize`, worker count, DB pool, lock waits, and p95 transaction durations are benchmarked under realistic load.
- [ ] Audits track logical operations, request/delivery attempts, worker DB commits, and manager outcomes.
- [ ] Procedures exist to reconcile committed records, unacked requests, and stale replies before replay/cleanup.

## 15. Conclusion

**Workers committing independently by transaction** is more than a JDBC setting—it is an architectural principle: **each worker owns the commit boundary of the data it processes**, while the manager orchestrates and aggregates results. A manager transaction never automatically stretches across JVMs, brokers, and worker databases.

In **remote chunking**, the worker application must explicitly wrap processing/writing in the proper transaction; Spring Batch 5.2's `RemoteChunkingWorkerBuilder` only wires the integration handler/flow. In **remote partitioning**, the worker step governs chunk transactions via its own `PlatformTransactionManager`. Both models must account for cases where the worker committed yet the manager doesn't know, or where a worker must replay because the broker never received an ACK.

To build a system that scales while preserving data correctness, combine **explicit local transactions, logical-work idempotency, strict scope boundaries, durable messaging, reply recovery, and reconciliation**. Only then should you increase worker counts, chunk sizes, or consumer concurrency based on observed bottlenecks.

### References

- [Spring Batch 5.2 — Scaling and Parallel Processing / Remote Chunking](https://docs.spring.io/spring-batch/reference/5.2/scalability.html).
- [Spring Batch 5.2 API — RemoteChunkingWorkerBuilder](https://docs.spring.io/spring-batch/docs/5.2.3/api/org/springframework/batch/integration/chunk/RemoteChunkingWorkerBuilder.html) — worker integration flow, processor/writer.
- [Spring Batch 5.2 API — ChunkProcessorChunkHandler](https://docs.spring.io/spring-batch/docs/5.2.3/api/org/springframework/batch/integration/chunk/ChunkProcessorChunkHandler.html) — handler and reply/rollback behavior.
- [Spring Batch Reference — Spring Batch Integration: Externalizing Batch Execution](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration/externalizing-execution.html).
- [Spring Batch Reference — Configuring a Chunk-Oriented Step](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/configuring.html) — transaction manager, commit interval, and JobRepository.
- [Spring Framework Reference — Programmatic Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html) — `TransactionTemplate` and transaction callbacks.
- [Spring Integration Reference — JMS Support](https://docs.spring.io/spring-integration/reference/jms.html) — listener container, ACK/error handling, and adapters.
- [PostgreSQL Reference — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html) — unique-conflict handling for operation ledgers.
