# Assessing Restartability and Idempotency When Scaling Spring Batch

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **restarting the same `JobInstance`**, re-running an already completed job, and creating a new `JobInstance`.
- Identify commit/rollback boundaries, checkpoint states, and side effects that may already have occurred when a chunk, worker, or JVM fails.
- Evaluate write operations for **idempotency** (re-running without creating unintended extra effects), distinguishing DB operations from out-of-transaction APIs, messages, and files.
- Define restart requirements for multi-threaded steps, parallel steps, local/remote partitioning, and remote chunking.
- Design business keys, snapshots, stable partitions, duplicate-safe writers, outboxes, and output reconciliation checks.
- Build a crash/retry/restart test suite grounded in data evidence rather than looking solely at the job's `COMPLETED` status.

## 1. Why Must Restartability and Idempotency Be Assessed Upfront?

In the **SPRING_BATCH_SCALING_OPERATIONS** module, scaling large data jobs can involve multi-threaded steps, parallel steps, partitioning, or distributed workers. The more work that runs concurrently, the more points exist where part of the data has committed while other parts are still running or failing. In that environment, **restarting** is not as simple as clicking "run again"; you must know what work still remains and whether repeating already-executed work is safe.

Suppose a job imports 8 million orders across four partitions. After 40 minutes:

- Partitions A and B finish and persist results to the DB.
- Partition C commits 120 chunks but fails on the next chunk.
- Partition D is mid-processing when the JVM terminates.
- Some items have already sent HTTP calls to an external system.

When the job is re-run, three separate questions arise:

1. **Resume:** Can execution continue from persisted metadata/checkpoints for unfinished steps?
2. **Repeat safety:** If an already-processed item or chunk runs again, does the output preserve the exact business meaning?
3. **Consistency:** Do side effects across multiple systems still represent the same business state?

Simply answering "Spring Batch supports restart" is not enough. Spring Batch manages step state and transactions under framework control well; the application still must ensure stable inputs, safely repeatable writes, and recovery procedures when processes crash or network connections drop.

### Core Terminology

| Concept | Meaning in This Lesson | Verification Question |
| --- | --- | --- |
| **Restartability** | Ability to resume a failed logical run using persisted metadata/state | Can it resume from checkpoints after a crash? |
| **Idempotency** | Repeating the same business command produces no extra unintended effect | Does receiving the same event twice create two orders? |
| **Atomicity** | Changes inside a transaction or commit unit succeed or roll back together | Are the target write and audit write in the same DB transaction? |
| **Durability** | Committed data survives system failures | Do committed records remain intact after a worker crashes? |
| **Exactly-once effect** | The final business effect appears only once despite retries | Are unique keys, deduplication, or transactions protecting it? |
| **At-least-once delivery** | A message or request may be redelivered | Can the worker handle the same key multiple times safely? |

Never conflate "read once," "message delivered once," "code executed once," and **"business effect occurred once."** In distributed systems, code may execute repeatedly while the final state stays accurate thanks to constraints and idempotency.

## 2. Which Restart Do `JobInstance` and `JobExecution` Govern?

Spring Batch distinguishes:

- `Job`: the job definition.
- `JobInstance`: a logical job run, identified by **job name + identifying `JobParameters`**.
- `JobExecution`: one execution attempt of a `JobInstance`; multiple executions can exist when restarting after failures.
- `StepExecution`: a record of one step execution attempt, containing status, read/write/commit/rollback counts, and `ExecutionContext` for recovery.

~~~mermaid
flowchart TD
    J["Job: importOrdersJob"] --> I["JobInstance: businessDate=2026-11-25"]
    I --> E1["JobExecution 1: FAILED"]
    I --> E2["JobExecution 2: STARTED / restart"]
    E1 --> S1["StepExecution: worker:partition0 COMPLETED"]
    E1 --> S2["StepExecution: worker:partition1 FAILED"]
    E2 --> S3["New StepExecution for work needing continuation"]
~~~

A failed or stopped `JobInstance` can be restarted **if the job permits restarts and its state is valid**. An already `COMPLETED` instance normally cannot be launched again with the same identifying parameters; supplying new identifying parameters creates a **new logical job**, not a restart of old checkpoints. Two executions of the **same instance** also cannot run concurrently when sharing a properly configured `JobRepository`.

| Requirement | Approach | Consequence |
| --- | --- | --- |
| Resume day 25 import after a failure | Keep the same job name and identifying `businessDate=2026-11-25` | Restarts the same `JobInstance`, reusing metadata where valid |
| Re-run all day 25 data as a brand-new batch | Supply a **deliberate new run identifier** plus target write rules | Creates a new `JobInstance`; old checkpoints are not inherited |
| Fix already-imported day 25 data | Purpose-built correction/reconciliation workflow | Never arbitrarily bump `run.id` to bypass completed-instance checks |
| Re-submit a launch request while running | Reuse identifying parameters and shared `JobRepository` | Framework rejects duplicate concurrent execution of the same instance |

**Common design bug:** a scheduler attaches a fresh timestamp/UUID as an identifying parameter on every trigger, then assumes retries will "resume the remaining work." In reality, that creates a brand-new `JobInstance`; if the writer is not idempotent, the entire dataset can be written again.

A parameter used solely for request tracing that does not alter the logical job definition can be declared **non-identifying**. Conversely, any value affecting the input dataset or output calculation must be kept stable and managed as part of the run's identity/version.

## 3. Understanding Checkpoints Across Transaction Boundaries

A chunk-oriented step typically processes a batch of items and then commits. For a step configured with `chunk(200, transactionManager)`, a simplified cycle is:

~~~mermaid
sequenceDiagram
    participant W as Worker Step
    participant R as ItemReader
    participant P as Processor
    participant DB as Business DB
    participant M as JobRepository
    W->>DB: Begin chunk transaction
    loop Up to 200 items or EOF
        W->>R: read()
        R-->>W: item
        W->>P: process(item)
    end
    W->>DB: Writer writes items
    W->>M: Persist state/metadata per Batch rules
    W->>DB: Commit chunk transaction
    Note over W,M: Actual atomic scope depends on transaction manager and repository
~~~

This diagram shows the **chunk checkpoint concept**; it does not assert that all configurations of `JobRepository`, reader, and business DB share **one physical transaction**. When using two separate datasources or transaction managers, business data commits and metadata commits can diverge. Test crashing right between those two points.

### What Persists After a Failure?

Suppose partition C runs with `chunk(200)`:

~~~text
chunk 1 .. 120  : COMMITTED
chunk 121       : partially read/processed/written, then errors -> ROLLBACK
partition C     : FAILED
partition A/B   : already COMPLETED
~~~

On restart:

- Already **committed** chunks do not roll back just because the overall job failed.
- The uncommitted chunk may be **read and processed again**.
- An `ItemStream` reader can reopen from persisted state, but only accurately if it participates in the `open/update/close` lifecycle and inputs, ordering, and state keys remain valid.
- Previously completed steps are normally **skipped** on restart by default policy; behavior can differ if `allowStartIfComplete`, flow transitions, or metadata do not match.
- Out-of-transaction side effects (sending email, HTTP calls, publishing messages) may already have fired even though the DB chunk rolled back.

Therefore, **checkpoints determine where to resume**, while **idempotency makes re-executing uncertain segments safe without corrupting data**. The two mechanisms complement each other.

### Readers and State

A reader maintaining a cursor, index, or offset is **stateful**. It needs a stable checkpoint name, deterministic read ordering, and an `ItemStream` lifecycle managed by the framework. With partitioning, a `@StepScope` reader receives boundaries from `stepExecutionContext` so each `StepExecution` maintains isolated state.

If a query reads via `OFFSET` against a table undergoing inserts/deletes, restoring the offset can skip or duplicate rows. When a reader cannot support reliable resume, sometimes the safer strategy is **re-reading the entire unreconciled scope** with an idempotent writer instead of faking an unreliable checkpoint.

## 4. Assessing Business Requirements Before Writing Code

Before choosing `saveState(true)`, retries, or `UPSERT`, lock down these questions:

| Question | Illustrative Answer | Design Impact |
| --- | --- | --- |
| What is the **logical processing unit**? | `(businessDate, orderId)` | Idempotency and reconciliation key |
| Is the input dataset fixed? | Snapshot by `businessDate` and `runVersion` | Prevents drift during restarts |
| Must records be processed in strict order? | Chronological within the same account | Partition by account, deterministic sort |
| Is re-writing acceptable? | Duplicate writes **unacceptable**; identical updates acceptable | Unique constraints, upsert, or deduplication |
| Can side effects roll back? | Same-transaction JDBC: yes; HTTP: no | Outbox / idempotency key / compensation |
| **RPO**: how much lost work is tolerable? | Zero lost committed orders | Durable metadata, reconciliation |
| **RTO**: how fast must recovery finish? | Within 30 minutes after worker failure | Snapshots, checkpoints, automated retry/backfill |
| Which errors should be retried? | Transient deadlocks/timeouts | Bounded retries with backoff |
| Which errors must be quarantined? | Records violating schema | Validation, intentional skips, or error table |
| Who decides when a job is stuck? | Operator verifies old worker is dead before restart | Runbooks and monitoring |

**RPO** (Recovery Point Objective) is acceptable data/work loss; **RTO** (Recovery Time Objective) is target recovery time. In batch processing, tie both to **business outcomes**. A `JobExecution` marked `COMPLETED` that lost 300 orders fails its RPO.

### Choosing Semantics per Output Type

| Output | Typical Requirement | Recommended Mechanism |
| --- | --- | --- |
| Target table, one row per order | No duplicates; re-runs leave valid state | PK/unique `(businessDate, orderId)`, insert-if-absent or conditional upsert |
| Summary/aggregate table | Never add twice on retry | Store partial results by business key then reduce; versioned/transactional updates |
| File export | Never produce two conflicting "final" files | Write temp file per run ID, verify checksum, controlled atomic publish/rename |
| HTTP payment/fulfillment | Never apply monetary effect twice | Server-supported idempotency key; query status on timeouts |
| Message/event | Redelivery allowed without duplicating business state | Outbox + consumer inbox/deduplication |
| Email/notifications | Minimize duplicate sends | Dedupe key / send ledger; explicit policy for ambiguous acks |

Idempotency must be defined on the **final observable effect**. For example, `UPDATE total = total + 100` is not idempotent, whereas `UPSERT total = 100 WHERE version = 3` can be idempotent when properly keyed and conditioned. When data legitimately evolves across versions, incorporate versioning into the logic rather than letting one fixed key block all future updates.

## 5. Proving Idempotency with Concrete Examples

Consider an item with business key `K=(2026-11-25, order-1001)` and payload `P`. Let `F(K,P)` denote the write operation.

The write is idempotent if executing the same request twice produces the exact same **observable effect** on business state:

~~~text
F(K, P); F(K, P)  is equivalent to  F(K, P)
~~~

This does not mean both calls take the same runtime or execute the same SQL count, only that the resulting business state is unchanged. Also consider triggers, audit rows, modified timestamps, and API callbacks: if every upsert fires an email, the **system-wide operation** is not yet idempotent.

### Common Write Patterns

~~~sql
-- Not idempotent if the same item is retried:
UPDATE daily_revenue
SET total_amount = total_amount + :amount
WHERE business_date = :date;
~~~

~~~sql
-- Idempotent for an immutable snapshot: insert a key at most once.
INSERT INTO imported_order(business_date, order_id, payload)
VALUES (:businessDate, :orderId, :payload)
ON CONFLICT (business_date, order_id) DO NOTHING;
~~~

~~~sql
-- Deterministic upsert (PostgreSQL).
-- The WHERE clause avoids unnecessary updates when data is unchanged.
INSERT INTO imported_order(business_date, order_id, payload)
VALUES (:businessDate, :orderId, :payload)
ON CONFLICT (business_date, order_id) DO UPDATE
SET payload = EXCLUDED.payload
WHERE imported_order.payload IS DISTINCT FROM EXCLUDED.payload;
~~~

**Note:** `DO NOTHING` on the same key with a **different payload** can silently mask inconsistent data. Use it only when the snapshot is immutable and reconciliation verifies contents. For data that legitimately mutates across versions, include `version`, source offset, or `updated_at` along with rules preventing stale writes from overwriting newer ones; never simply "turn on upsert" and assume it is safe.

Another pattern for cumulative operations is a **ledger** table with a unique `operation_id`: record an accepted operation first, then compute aggregates from unique operations. Any "check if exists then update" pattern must run inside an atomic transaction/constraint to avoid races between workers.

## 6. Example: Immutable Snapshot, Checkpointed Reader, and Idempotent Writer

Scenario: each day a job imports orders from staging into a target table; data is split by ID ranges across multiple workers. Examples use PostgreSQL syntax and standard **Spring Batch 5.x** APIs. Assume `DataSource`, `JdbcTemplate`, `JobRepository`, and `PlatformTransactionManager` are already configured and business-date mapping is established.

### 6.1. Defining Data with a Business Key

~~~sql
CREATE TABLE staging_order (
    business_date DATE NOT NULL,
    order_id BIGINT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (business_date, order_id)
);

CREATE TABLE imported_order (
    business_date DATE NOT NULL,
    order_id BIGINT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (business_date, order_id)
);
~~~

`staging_order` is a business snapshot **closed** before the manager starts and unchanged throughout execution and restarts. In production systems, include a `snapshot_id` or `run_version` to uniquely identify an immutable dataset; `business_date` alone is insufficient if the same date can be refreshed multiple times.

Partitions receive `startId` and `endExclusive`, following `[startId, endExclusive)`, such as `[1,250001)` and `[250001,500001)`. Partition names and boundaries must remain stable across restarts of the same `JobInstance`.

### 6.2. Step-Scoped Reader Taking Partition Ranges

~~~java
import java.time.LocalDate;
import javax.sql.DataSource;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

record OrderRow(LocalDate businessDate, long orderId, String payload) {}

@Configuration
class OrderReaderConfiguration {

    @Bean
    @StepScope
    JdbcCursorItemReader<OrderRow> orderReader(
            DataSource dataSource,
            @Value("#{jobParameters['businessDate']}") String dateParam,
            @Value("#{stepExecutionContext['startId']}") Long startId,
            @Value("#{stepExecutionContext['endExclusive']}") Long endExclusive) {

        if (dateParam == null || startId == null || endExclusive == null
                || startId >= endExclusive) {
            throw new IllegalArgumentException(
                    "Missing businessDate or partition bounds");
        }

        LocalDate businessDate = LocalDate.parse(dateParam);

        return new JdbcCursorItemReaderBuilder<OrderRow>()
                .name("stableOrderReader")
                .dataSource(dataSource)
                .sql("""
                    SELECT order_id, payload
                    FROM staging_order
                    WHERE business_date = ?
                      AND order_id >= ?
                      AND order_id < ?
                    ORDER BY order_id
                    """)
                .preparedStatementSetter(ps -> {
                    ps.setObject(1, businessDate);
                    ps.setLong(2, startId);
                    ps.setLong(3, endExclusive);
                })
                .rowMapper((rs, rowNum) -> new OrderRow(
                        businessDate,
                        rs.getLong("order_id"),
                        rs.getString("payload")))
                .saveState(true)
                .build();
    }
}
~~~

`@StepScope` creates a distinct reader instance per `StepExecution` and resolves late binding for `stepExecutionContext`; it does **not** create transactions by itself or make a single reader thread-safe if multiple threads share the **same** `StepExecution`. Declaring the concrete return type `JdbcCursorItemReader<OrderRow>` lets Spring Batch detect `ItemStream` to manage `open/update/close` and checkpoints.

### 6.3. Duplicate-Safe Writer Keyed by Business Key

~~~java
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.jdbc.core.JdbcTemplate;

@Bean // Declare method inside a @Configuration class.
ItemWriter<OrderRow> importedOrderWriter(JdbcTemplate jdbc) {
    return chunk -> {
        for (OrderRow order : chunk) {
            jdbc.update("""
                INSERT INTO imported_order(business_date, order_id, payload)
                VALUES (?, ?, ?)
                ON CONFLICT (business_date, order_id) DO NOTHING
                """,
                java.sql.Date.valueOf(order.businessDate()),
                order.orderId(),
                order.payload());
        }
    };
}
~~~

Because the writer holds no mutable counters or cursors, it can be used across workers provided all its dependencies are also thread-safe. `JdbcTemplate` participates in the worker's transaction manager **when configured against the same `DataSource` and transaction settings**. Writes using another connection or external service are not automatically covered by the chunk transaction.

`DO NOTHING` fits the requirement **"immutable snapshot; each business key appears at most once in the target."** Reconcile key counts and payloads after the job; in systems where records mutate across versions, switch to version-checked upserts or dedicated correction flows.

A chunk-oriented worker step can be wired as:

~~~java
@Bean
Step orderWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        JdbcCursorItemReader<OrderRow> orderReader,
        ItemWriter<OrderRow> importedOrderWriter) {

    return new StepBuilder("orderWorkerStep", jobRepository)
            .<OrderRow, OrderRow>chunk(200, transactionManager)
            .reader(orderReader)
            .writer(importedOrderWriter)
            .build();
}
~~~

The step imports come from `org.springframework.batch.core.Step`, `org.springframework.batch.core.repository.JobRepository`, `org.springframework.batch.core.step.builder.StepBuilder`, and `org.springframework.transaction.PlatformTransactionManager`. The manager configures `.partitioner("orderWorkerStep", partitioner).step(orderWorkerStep).gridSize(4).taskExecutor(executor)`. The partitioner only populates `ExecutionContext` for each range; never store readers or connections inside the context.

### 6.4. Post-Completion Reconciliation

Checking `readCount`/`writeCount` in metadata is insufficient because readers may retry and writers may `DO NOTHING` when a key already exists. Reconcile the data directly:

~~~sql
-- Present in source but missing in target (PostgreSQL).
SELECT order_id
FROM staging_order
WHERE business_date = :businessDate
EXCEPT
SELECT order_id
FROM imported_order
WHERE business_date = :businessDate;
~~~

~~~sql
-- Same key but mismatched payload.
SELECT s.order_id
FROM staging_order s
JOIN imported_order t
  ON t.business_date = s.business_date
 AND t.order_id = s.order_id
WHERE s.business_date = :businessDate
  AND t.payload IS DISTINCT FROM s.payload;
~~~

Both queries must return **0 rows** when business rules expect every input to be copied intact. If the target can hold rows from other sources, add a suitably scoped query checking for unexpected extra rows. Also compare checksums/counts per partition to catch boundary bugs.

## 7. Failure Types Requiring Explicit Recovery Plans

| Failure Point | What Changes May Have Occurred? | Required Behavior |
| --- | --- | --- |
| Before chunk starts | No chunk writes yet | Run chunk normally |
| During read/process, before commit | Partial work in memory; external calls may have fired | Roll back internal transaction, bounded retry; dedupe external effects |
| Writer executes DB update then throws before commit | Same-transaction DB writes normally roll back | Reader returns to pre-commit checkpoint; writer must tolerate retries |
| DB commits yet status/ack update fails | Result is durable, though caller may think it failed | Replay may occur; rely on unique keys, outbox/inbox, reconciliation |
| One partition fails after another is `COMPLETED` | Other partition's data is already committed | Restart only the unfinished portion, no full-job rollback |
| Worker loses network connectivity | Job/manager may not know if worker committed | Check metadata, idempotency keys, and source/target state before reassigning |
| JVM dies while `JobExecution` is `STARTED` | Metadata may stay `STARTED` even though process is dead | Runbook verifies no live worker is writing, then recovers state properly |

For retries/skips, there is no rule like "retry every exception." Deadlocks and timeouts may be transient, whereas schema violations or invalid business keys require data remediation. Excessive retry counts can amplify DB/API load and cause SLA misses.

### When Should You Not Skip?

If every order must be processed for financial reconciliation, skipping after errors and letting the job complete can lose business data. Instead, quarantine failed records to an error channel, alert operators, and block publication until missing counts are resolved. `SkipPolicy` and `COMPLETED` status are technical mechanisms; business completion must be defined separately.

## 8. How Distribution and Parallelism Complicate Idempotency

### 8.1. Local Partitioning

Each partition has its own `StepExecution`, bounds from `ExecutionContext`, and independent chunk commits. If A succeeds and B fails, A's committed transactions do not roll back automatically. On restart, A is typically skipped if complete while B recovers from metadata.

**Requirements:** repeatable partition names and datasets, step-scoped readers, writers enforcing unique business keys, proper transactions, and rollback testing per worker.

### 8.2. Parallel Steps

Two independent flows have separate transactions and states. When launched via `split`, the downstream step after join runs per transition rules once branches finish; joining does **not** wrap them into one global transaction.

**Requirements:** flows must not depend on unstable side effects from another flow; shared data needs clear merge/reconciliation contracts. Restarts must account for completed steps alongside unfinished aggregation steps.

### 8.3. Multi-Threaded Step

Safety depends on the multi-threaded step mechanics of your **Spring Batch version**. Never assume all readers/writers are thread-safe or that transactions on the coordinating thread propagate automatically to worker threads. Consult documentation for your exact release, especially checking where processors, readers/writers, and transaction boundaries execute.

**Requirements:** mutable state, checkpoints, reader ordering, writers, and transactions verified under real concurrency. `@StepScope` isolates **per `StepExecution`**, not per thread when multiple threads share one execution.

### 8.4. Remote Partitioning and Remote Chunking

When the manager dispatches work over the network, a request can:

1. Be executed and committed by a worker.
2. Lose its acknowledgment due to a timeout or crash.
3. Be redelivered by the manager/broker.
4. Arrive at another worker, or the exact same worker again.

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Broker
    participant W as Worker
    participant D as Business DB
    M->>Q: Send workKey=K
    Q->>W: Deliver K
    W->>D: Commit effect with key K
    Note over W,M: Lost ACK / timeout
    Q->>W: Redeliver K
    W->>D: Attempt processing K again
    D-->>W: Dedupe/UPSERT, no duplicate effect
    W-->>Q: ACK result
~~~

Never infer an exactly-once effect from message delivery counts. Place stable idempotency keys at the **final receiver**, tune retry/visibility timeouts properly, and reconcile state when ACKs are ambiguous. If an old remote worker might still be alive after a lease expires, you may need **fencing tokens** to stop the stale worker from writing.

## 9. Out-of-DB Side Effects: Outbox, Inbox, and Idempotency Keys

Suppose a chunk must both save an order and publish an `OrderImported` event to a broker.

Risky pattern:

~~~java
// Anti-pattern when atomicity between DB and message is required.
jdbc.update("INSERT INTO imported_order ...");
messageClient.publish("OrderImported", order); // Broker outside DB transaction
// If the chunk rolls back after publish, the message may still reach consumers.
~~~

Never assume a JDBC transaction automatically rolls back a message already sent to a broker or a succeeded HTTP request.

### 9.1. Transactional Outbox

Inside the **same DB transaction**, persist both the business record and the outbox record:

~~~sql
CREATE TABLE order_outbox (
    event_key VARCHAR(150) PRIMARY KEY,
    business_date DATE NOT NULL,
    order_id BIGINT NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    payload TEXT NOT NULL,
    published_at TIMESTAMP NULL
);
~~~

~~~sql
-- Executed in the same transaction as writing imported_order.
INSERT INTO order_outbox(
    event_key, business_date, order_id, event_type, payload
)
VALUES (
    :eventKey, :businessDate, :orderId, 'OrderImported', :payload
)
ON CONFLICT (event_key) DO NOTHING;
~~~

`eventKey` should be generated **deterministically**, such as `OrderImported:2026-11-25:1001:v1`; never generate a fresh UUID on every retry. A separate publisher process reads unpublished outbox rows, emits messages, and marks them published. If the publisher crashes after emitting but before marking, the message may be emitted again; **consumers must implement inbox/deduplication** keyed by `event_key`. An outbox bridges the DB-commit–to–publish gap, but does not by itself prevent broker redelivery.

### 9.2. HTTP/APIs with External Effects

When calling payment or fulfillment APIs, each request needs a **stable idempotency key** and server-side semantics to honor it. If the client times out after the server already processed the call, you cannot treat the request as failed; query status by key or resend with the same key per the API contract. If an API lacks idempotency support, build an explicit ledger/reconciliation table or compensating action.

### 9.3. File Exports

If a job writes directly to the final output file and dies mid-run, a restart may append corruptly or duplicate records. One approach writes to a temporary path keyed by `(businessDate, runVersion)`, records checksums and counts, and then publishes/renames using the atomic semantics of the **actual filesystem or object store**. Never assume every rename/upload operation is atomic across all platforms; verify the storage engine's contract.

## 10. How Restarts Can Fail Even Without Duplicate Rows

Frequently overlooked failure modes:

- **Dropped records:** an offset checkpoint is restored against a source table where rows were inserted/deleted, causing the reader to skip items.
- **Wrong version written:** an unconditional upsert lets a late old event overwrite newer data.
- **Broken ordering:** transactions for the same account run across multiple workers, making final balances depend on timing.
- **Lost events:** the writer persisted the main table, yet the event was never published because the process died before sending.
- **Stuck forever:** `JobExecution` remains `STARTED` after a crash, causing the scheduler to repeatedly reject restarts.
- **Broken re-partitioning:** partition counts/boundaries change between attempts while partition names/checkpoints still reference old state.
- **Repeated side effects:** retrying a chunk sends an email twice or increments an API balance twice.
- **Swallowed errors:** code catches an exception and returns success; Spring Batch commits the chunk even though business work never ran.

Thus, having zero duplicate rows in the primary table **is not enough to declare a restart successful**. Verify **exact key coverage, payloads/versions, ordering, and all side effects**.

## 11. Pre-Architecture Assessment Workflow

### Step 1 — Define "One Logical Run"

Specify job name, identifying parameters, business date, snapshot ID, run version, and when a brand-new run may be created. Distinguish retries/restarts from corrections/rehydration.

### Step 2 — Map Transaction Boundaries and Checkpoints

Document chunk boundaries, transaction manager sources, `ItemStream` readers, `ExecutionContext` update points, metadata tables, external systems, and independently committed operations. Note how much work must re-run after a rollback.

### Step 3 — List All Side Effects

Inspect beyond the primary writer: audit rows, aggregates, files, emails, queues, HTTP calls, cache invalidations, and webhooks can all re-fire on retry.

### Step 4 — Attach Deduplication/Version Keys to Every Effect

Pick suitable business keys and protection scopes:

| Effect | Candidate Key | Must Verify |
| --- | --- | --- |
| Copy an order | `(snapshotId, orderId)` | Snapshot does not mutate across restarts |
| Emit event from order | `(orderId, eventType, sourceVersion)` | Effect never re-emits for the same version |
| Write daily totals | `(businessDate, aggregateVersion)` | Deltas are never added twice |
| Call fulfillment API | `(orderId, fulfillmentAction, version)` | Receiver genuinely enforces idempotency |
| Write report | `(reportDate, reportVersion)` | Never publish two conflicting final copies |

### Step 5 — Design Partition Boundaries and Concurrency

Every unit must cover the source accurately, avoid unintended overlap, and use repeatable names and boundaries. Check shared state, locks, and ordering. For remote execution, define work ownership and timeout reclamation rules.

### Step 6 — Define Failure Policies

Specify retryable exceptions, max attempts, backoff, skippable data errors, job-fail thresholds, worker termination handling, and compensation or re-run rules. Assess RTO/RPO and resource needs when multiple partitions retry simultaneously.

### Step 7 — Define Reconciliation Checks

Never rely solely on `BatchStatus.COMPLETED`. Confirm every required business key is present at the target, checksums/versions match, no duplicate side effects occurred, and required events were published/consumed.

### Step 8 — Run Fault Injection on Representative Data

Deliberately fail the job before, during, and after commits, mid-API call, on lost ACKs, and when another partition has already finished. After each restart, compare results against a clean baseline run.

## 12. Restart and Idempotency Test Matrix

| Scenario | How to Trigger in Staging | Expectation |
| --- | --- | --- |
| Processor error before write | Throw exception for a specific item | Chunk rolls back/fails per policy; no business keys lost |
| JDBC error before commit | Throw exception after several `jdbc.update` calls in a chunk | Same-transaction changes roll back; retry creates no duplicates |
| Crash after several committed chunks | Stop process/worker cleanly or abruptly | Prior commits persist; checkpoints and writer resume cleanly |
| One partition fails, others complete | Fail a single worker | Only unfinished partitions restart per metadata; completed commits untouched |
| Duplicate input message | Deliver the same `event_key` twice | Consumer records exactly one business effect |
| Lost broker ACK | Publish succeeds then simulate timeout | Publisher retries safely; inbox deduplicates |
| API succeeds but client times out | Drop mock response after server commit | Re-sending same idempotency key does not create a second operation |
| Source mutates before restart | Insert/delete items after checkpoint | Alert or snapshot blocks it rather than silently skipping |
| `gridSize` changed on restart | Intentionally alter boundaries | Process detects incompatibility or uses persisted mapping |
| Job metadata `STARTED` but process dead | Simulate ungraceful shutdown | Operator verifies no live writer remains before recovery |
| Retry storm under DB overload | Inject controlled deadlocks/timeouts | Backoff/limits keep job from collapsing the DB |
| Writer sees same key, different payload | Inject conflicting source version data | Conflict detected rather than silently treated as success |

Verify outcomes across both **metadata** (`JobExecution`, `StepExecution`, `ExecutionContext`) and **business data**. In distributed setups, add tracing via `businessKey`/`eventKey` to correlate redeliveries.

## 13. Restart Cost: Tradeoffs with Throughput and Resources

Small chunks limit how much work repeats on failure, yet increase commit and metadata overhead. Large chunks lower per-item overhead but hold transactions open longer, potentially raising RAM usage, lock contention, and rollback volume.

A simple model: when committing every `C` items, work repeated after an unexpected mid-chunk error (assuming no out-of-transaction side effects and accurate reader resume) can be up to roughly `C` items of the uncommitted chunk. Never treat `C/2` as a business guarantee; that is only an average assuming uniform failure placement.

| Choice | Benefit | Restart Risk |
| --- | --- | --- |
| Small chunks, frequent checkpoints | Fewer items in an uncommitted chunk | More commits and metadata; lower potential throughput |
| Large chunks | Lower per-item overhead | Larger rollbacks/rework, longer transactions |
| Many small partitions | Spreads load, localizes retries | Higher metadata/connection/coordination overhead |
| Few large partitions | Less overhead | Single failed partition drags out recovery, skew |
| `saveState(true)` | Fast resume if input is stable | Wrong checkpoint if data shifts or state is unmanaged |
| Re-run from scratch + idempotent writer | Easy to reason about for small/immutable sources | Re-read/re-process cost too high on large datasets |

In remote partitioning, recovery cost also includes detecting dead workers, lease/visibility timeouts, spawning new workers, and transferring state. Setting timeouts too short can leave **two workers concurrently processing the same key** while the old worker is still alive; enforce duplicate-side-effect guards or fencing.

Never increase concurrency just to compensate for restart failures: more workers can trigger more deadlocks/retries and reduce sustained throughput. Monitor rollback counts, retry rates, p95/p99 chunk duration, restart time, stuck job counts, and unique-constraint conflicts.

## 14. Operational Runbook When a Job Fails

A practical runbook should follow this sequence:

1. **Confirm failure scope:** job, `JobInstance`, execution ID, step/partition, batch status, last commit time, active workers.
2. **Verify ownership:** confirm old processes, pods, or remote workers are no longer writing to the same business keys before launching a new execution.
3. **Inspect committed state:** check target tables, ledgers, outboxes, and external services—never infer purely from logs.
4. **Verify restart preconditions:** confirm the snapshot still exists and is immutable, partition mappings remain valid, reader state is usable, and the job is restartable.
5. **Choose action:** restart the same instance when appropriate; run a dedicated correction/rebuild as a new instance under explicit policy when full recomputation is required.
6. **Monitor until completion:** verify resumed chunks/partitions, retry counts, outbox backlog, and SLA margin.
7. **Final reconciliation:** verify complete business keys and versions, zero missing/duplicated side effects, accurate event publication, and publication eligibility.
8. **Record root cause:** update timeouts, indexes, retry policies, idempotency keys, or checkpoints if failures recur.

Never manually edit `BATCH_JOB_EXECUTION` from `STARTED` to `FAILED`, delete metadata to "unlock" a job, or bump `run.id` to force a run before checking old workers. Those shortcuts can create duplicate executions and corrupt restart state; follow operational procedures appropriate to your Spring Batch version and repository.

## 15. Case Study Exercise

A job processes three partitions from a closed snapshot, with 1,000 orders per partition and chunk size 100:

- Partition A: completed 1,000 orders, status `COMPLETED`.
- Partition B: committed 600 orders, failed before committing the next chunk.
- Partition C: committed 500 orders; worker sent 30 HTTP requests to a partner and crashed, with unknown partner receipt status.
- Output DB enforces unique `(businessDate, orderId)`. The partner API accepts an `Idempotency-Key` header.

**Questions:**

1. Why can all 1,000 of A's orders not be rolled back when B fails?
2. When restarting with the same identifying parameters, how are A, B, and C expected to behave according to metadata?
3. Should a new UUID `Idempotency-Key` be generated on each retry of C's HTTP requests?
4. Is the DB unique key alone sufficient to guarantee none of the 30 HTTP side effects duplicated?
5. If the snapshot was modified before restart, what can go wrong even when the unique key blocks duplicates?

**Analysis hints:** A committed independent transactions; restarts normally skip completed steps and resume incomplete steps from valid checkpoints. HTTP requests must reuse **the same deterministic key** across retries plus reconcile status with the partner; DB unique keys do not protect external APIs. Mutating the snapshot can drop records or write stale payloads, so inputs must be frozen or governed by managed versions/watermarks.

## References

- [Spring Batch Reference – Job Restart](https://docs.spring.io/spring-batch/reference/job.html): `JobInstance`, `JobExecution`, and restart semantics.
- [Spring Batch Reference – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): partitioning, workers, and parallelization models.
- [Spring Batch Reference – Item Readers and Writers](https://docs.spring.io/spring-batch/reference/readers-and-writers/index.html): readers, writers, and `ItemStream`.
- [Spring Batch Reference – Batch Processing and Transactions](https://docs.spring.io/spring-batch/reference/transaction-appendix.html): commit, rollback, and retry boundaries.
- [Spring Framework – Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html): transaction managers and propagation levels.

## Key Takeaways

**Restartability determines whether a `JobInstance` can resume from metadata/checkpoints; idempotency ensures re-executed work never corrupts business outcomes.** Both requirements must be evaluated together before scaling Spring Batch. With multi-threaded steps, parallel steps, partitioning, or distributed workers, freeze snapshots and business keys, know which transactions truly commit, design duplicate-safe writers/outboxes/APIs, test crashes right at commit boundaries, and reconcile all outputs before declaring recovery successful.
