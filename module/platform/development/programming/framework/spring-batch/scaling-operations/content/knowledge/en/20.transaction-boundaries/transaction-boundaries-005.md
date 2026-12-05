# Independent Commits and Consistency

When scaling Spring Batch using **multi-threaded steps, parallel steps, partitioning, or distributed workers**, multiple processing units can open **separate transactions** and commit at different times. One worker may have successfully written 10,000 records while another worker fails after 200 records. The job may then finish in `FAILED` status, yet previously committed transactions **do not automatically roll back**. This is the practical meaning of **independent commits**, and it is why designing for **consistency** must go beyond placing `@Transactional` on a Java method.

This lesson belongs to the **Transaction boundary** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module aims to scale Spring Batch for large data workloads via multi-threaded steps, parallel steps, partitioning, and distributed models while measuring bottlenecks, preserving thread safety, handling retry/restart, operating jobs reliably, and choosing architectures based on real resources. Here, we focus on **actual commit boundaries**, the consequences of **partial success**, how to guarantee **no duplicates and no missing records**, and patterns that expose data only when the entire batch satisfies business criteria.

**The most important rule:** a `JobExecution` is a coordination and status-tracking unit; it **is not by default an ACID transaction spanning all workers, chunks, databases, and message brokers**.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish transaction boundaries across a **chunk**, **worker StepExecution**, **manager step**, **JobRepository**, and external systems.
2. Explain why **a committed chunk/partition does not automatically roll back** when another partition fails.
3. Understand levels of consistency: **no duplicate writes**, **consistent snapshot**, **accurate totals**, **batch-level visibility**, and **cross-system effects**.
4. Design disjoint partitions and **idempotent** writers so retries/restarts are safe.
5. Identify concurrency anomalies when multiple workers read/write simultaneously: **read skew, phantom, lost update, write conflict, deadlock**.
6. Apply the **staging + validation + publish barrier** pattern when consumers must see only complete batches.
7. Use a **transactional outbox** or idempotency keys when workers also emit messages/call APIs outside the DB transaction.
8. Build tests with deliberate faults between commits, killing a worker after DB commit but before reply, and reconciling data.
9. Measure commit latency, rollback counts, lock contention, per-partition progress, and publication conditions.

**Running scenario:** a job normalizes 1,000,000 end-of-day transactions, split into four partitions P0–P3. Each partition reads a non-overlapping source slice, processes in chunks of 200 items, and writes to PostgreSQL. P0, P1, and P2 have committed data; P3 hits a DB error after several chunks. If downstream reads the output table directly while the job is running, users could see **incomplete results**. The system must safely recover P3 and ensure downstream publishes the batch only once all partitions finish and reconciliation passes.

## 2. What Is a Commit Boundary?

A **transaction boundary** defines which operations belong to **the same transaction** and can therefore **commit or roll back together** under the configured transaction manager.

In Spring Batch chunk-oriented processing, a chunk typically looks like:

~~~text
BEGIN transaction
  Read a group of items (with appropriate checkpointing)
  Process each item
  Write the chunk's results
  Update related state per framework mechanics
COMMIT transaction
~~~

This is a **conceptual diagram**. The exact order, scope of reader state and metadata, and `JobRepository` transactions depend on the reader, `PlatformTransactionManager`, resources, and Spring Batch configuration. Do not assume business data and all metadata tables commit atomically if they use **two independent transaction managers or two independent databases**.

### Three Scopes That Must Be Kept Separate

| Scope | What can commit together | What does not participate automatically |
| --- | --- | --- |
| **One chunk** | DB operations sharing the chunk's resource/transaction manager | Other chunks, other partitions, external APIs |
| **One worker StepExecution** | Multiple chunks committing sequentially, each with its own state | No single transaction covering the entire step |
| **One JobExecution** | Aggregates step statuses and orchestration flow | No global rollback for all previously committed chunks |

For example, `chunk(200)` with 1,000 valid items typically creates roughly **five successful data-processing transactions** in a simple model. If an error occurs on chunk 5 after chunks 1–4 committed, chunk 5's rollback **does not undo the four previous commits**.

**`@Transactional` does not turn multiple workers/JVMs into one shared transaction.** Standard Spring transactions are bound to the transaction manager and resources in their execution context; they do not propagate automatically across message brokers, other processes, or the entire `JobExecution`.

## 3. How Do Commits Work Under Partitioning?

~~~mermaid
flowchart TD
    J["JobExecution"] --> M["Manager Step"]
    M --> P["Partitioner + PartitionHandler"]
    P --> A["Worker P0"]
    P --> B["Worker P1"]
    P --> C["Worker P2"]
    A --> A1["chunk A1: COMMIT"]
    A --> A2["chunk A2: COMMIT"]
    B --> B1["chunk B1: COMMIT"]
    B --> B2["chunk B2: ROLLBACK"]
    C --> C1["chunk C1: COMMIT"]
    A1 --> DB[("Business DB")]
    A2 --> DB
    B1 --> DB
    C1 --> DB
    B2 -. "Does not undo other commits" .-> DB
    P --> R["JobRepository: worker state"]
~~~

Each worker processes its assigned slice of data and usually has **a separate transaction per chunk**. `PartitionHandler` coordinates and aggregates results; it does not act as a two-phase-commit transaction coordinator across all chunks.

### Timeline When One Partition Fails

~~~text
T0  Manager creates P0, P1, P2, P3 from a fixed snapshot
T1  P0 chunk 1 COMMIT      P1 chunk 1 COMMIT
T2  P2 chunk 1 COMMIT      P3 chunk 1 COMMIT
T3  P0 chunk 2 COMMIT      P3 chunk 2 COMMIT
T4  P1 chunk 2 COMMIT      P3 chunk 3 ROLLBACK (DB timeout)
T5  P0/P1/P2 are COMPLETED; P3 is FAILED
T6  Manager/job reflects failure status per flow

Result in business DB: chunks committed before T4 still remain.
~~~

In tests, never infer that a `FAILED` job implies an empty output DB. Conversely, never treat `COMPLETED` partitions as proof that the entire batch is ready for publication.

## 4. Scaling Models Have Different Boundaries

| Model | Concurrent unit of work | Commit boundaries to watch | Risks |
| --- | --- | --- | --- |
| **Multi-threaded step** | Multiple chunks inside one `StepExecution` | Chunks can run/commit on different threads | Non-thread-safe reader/writer; commit order assumptions |
| **Parallel steps** | Multiple steps in independent flows | Each step/chunk uses its own transaction | Flow A finishes, flow B fails; A's data remains |
| **Local partitioning** | Multiple worker `StepExecution`s in the same JVM | Each worker's chunks commit independently | Partial success, lock/index contention, restarts |
| **Remote partitioning** | Worker steps across different processes/nodes | Each worker's transactions on reachable resources | Node loss, delayed replies, cross-JVM checkpoints |
| **Remote chunking** | Manager sends chunks; workers process/write | Worker commits independent of request/reply, broker ACK, and manager metadata | Worker committed but reply lost, chunk redelivered |

In remote chunking, the manager typically owns `ItemReader`, while workers receive items via `ChunkRequest` to process/write and send back `ChunkResponse`. In remote partitioning, workers typically read their own slices described by `ExecutionContext`. **Do not conflate the two models** when designing commit boundaries and restartability.

## 5. “Consistency” Must Be Explicitly Defined

The word “consistency” has no single meaning. State exact criteria before picking a solution.

| Goal | Question to answer | Common tools |
| --- | --- | --- |
| **No duplicate records** | Can one business key produce two results on replay? | Unique constraints, idempotency keys |
| **No missing records** | Does every expected record have an output or approved skip reason? | Snapshot + reconciliation |
| **Accurate values** | Do totals and individual rows match business rules? | Deterministic processing, checksums, validation |
| **Same snapshot** | Do workers read the same source version? | Immutable staging, snapshot/version/cutoff |
| **No incomplete data exposed** | Does downstream see half a batch while a partition is still running? | Staging + publish barrier |
| **Business ordering** | Are events for the same account applied in order? | Partition by business key, serialize per key |
| **No repeated external effects** | Are emails, payments, or events sent twice? | Outbox, consumer deduplication/idempotency |

A design can satisfy **no duplicate rows** yet still **miss rows**. It can write all rows yet produce **wrong values** if a processor uses changing exchange rates across retries. It can also end with correct final data while letting reports read an **incomplete result set** mid-job.

Therefore, `BatchStatus.COMPLETED` is an **orchestration signal**, not a substitute for full proof of business consistency.

## 6. Source Snapshot: Every Worker Must Process the Same Logical Dataset

Suppose data is read from an `orders` table receiving continuous inserts/updates. If P0 reads at 09:00, P1 at 09:03, and P2 at 09:08, a predicate `status = 'READY'` can yield different sets as rows change status or new rows are inserted. Non-overlapping ID partition bounds **are not enough** if **the source dataset itself is changing**.

A safe input contract typically includes:

1. A **`batchKey`/snapshotId** identifying the job's dataset.
2. **A finalized record list or cutoff**; cutoff criteria suffice only when the source enforces the corresponding immutability/version contract.
3. **Stable partition mapping** across restarts: `partition0` always carries the same slice/keys.
4. **Pinned reference data/rule versions** if they affect outputs (exchange rates, fee schedules, region mappings).
5. **No modifications to staging data** once workers have started.

PostgreSQL example of a **batch-immutable staging table**:

~~~sql
CREATE TABLE staged_order (
    batch_key       VARCHAR(100) NOT NULL,
    order_id        BIGINT NOT NULL,
    customer_id     BIGINT NOT NULL,
    gross_total     NUMERIC(18, 2) NOT NULL,
    partition_no    INTEGER NOT NULL,
    PRIMARY KEY (batch_key, order_id)
);

CREATE INDEX idx_staged_order_partition
    ON staged_order (batch_key, partition_no, order_id);
~~~

Before starting the manager, a preparation step populates staging from a **defined and verified snapshot/cutoff**. Workers only read `WHERE batch_key = :batchKey AND partition_no = :partitionNo`. `partition_no` must be computed once and persisted, rather than re-hashing with a different partition count on restart.

### Why Is Reading Under `REPEATABLE_READ` Alone Insufficient?

Transaction isolation like `REPEATABLE READ` gives **one transaction** a consistent view within DB-specific semantics. However, four workers run four separate transactions starting at different times and **do not automatically share a job-wide snapshot**. Exporting/importing database snapshots across sessions is a specialized mechanism with strict operational constraints; never assume it appears merely from `@Transactional(isolation=...)`.

Immutable staging or safely re-readable snapshots/versions are usually far easier to operate in multi-hour batch jobs.

## 7. Concurrency Anomalies When Multiple Workers Commit Independently

| Anomaly | Example | Consequence | Mitigation |
| --- | --- | --- | --- |
| **Dirty read** | Reader sees uncommitted transaction data under weak isolation | Reads data that may roll back | Use proper isolation; never read uncommitted |
| **Non-repeatable read** | Same record updated between two reads | Value shifts | Snapshot/staging or locking/versioning |
| **Phantom** | Later query sees extra rows matching predicate | Counts/coverage differ | Fixed snapshot, source verification |
| **Lost update** | Two workers update the same counter/account from stale value | One update is lost | Atomic UPDATE, optimistic locking, partition by owner |
| **Write conflict** | Two partitions write the same business key | Unique violation, deadlock, or overwrite | Non-overlap, constraints, idempotency |
| **Read skew** | P0 reads exchange rate v1, P1 reads v2 | Report totals mix versions | Pin rule/reference data per batch |
| **Deadlock** | Worker A locks X then Y, B locks Y then X | One transaction rolls back | Consistent lock ordering, short transactions, bounded retries |

**Database isolation levels do not replace a correct partitioning algorithm.** If two workers are assigned the same record, raising isolation may force one worker to wait or fail, without fixing the split plan itself. Conversely, ID-disjoint partitions can still update a shared **summary row** and cause contention.

### A SQL Pattern Prone to Lost Updates

~~~text
Worker A reads balance = 100
Worker B reads balance = 100
Worker A writes balance = 110
Worker B writes balance = 120
Result = 120; A's +10 update is lost
~~~

If business rules genuinely require in-DB accumulation:

~~~sql
UPDATE account_balance
SET balance = balance + :delta
WHERE tenant_id = :tenantId
  AND account_id = :accountId;
~~~

Row-level atomic `UPDATE` avoids the **lost update** on addition in many DBs, yet it **is not idempotent on retry**: reapplying the same `delta` adds the amount twice. You must combine it with an **operation ID + dedupe transaction** or **aggregate from staging** and write one deterministic result.

## 8. Each Partition Can Finish at a Different Time

Suppose the manager creates four partitions, each processing multiple chunks:

| Time | P0 | P1 | P2 | P3 | View from business DB |
| --- | --- | --- | --- | --- | --- |
| T1 | chunk 1 commit | chunk 1 commit | reading | reading | Partial results already visible |
| T2 | COMPLETED | chunk 2 commit | chunk 1 commit | chunk 1 commit | Still missing full batch |
| T3 | COMPLETED | COMPLETED | COMPLETED | chunk 2 failed | Three slices complete, one missing |
| T4 | COMPLETED | COMPLETED | COMPLETED | FAILED | Job may be FAILED, partial data exists |
| T5 restart | keeps results | keeps results | keeps results | safely reprocesses | Data converges to complete |

Two observations:

- **Asynchronous completion:** worker `StepExecution` states do not form a single unified commit point.
- **Data visibility:** if downstream queries the output table directly during T1–T4, it may read **less than the entire batch**, even though individual transactions are ACID.

When business rules require **all-or-nothing visibility**, you need a **publication layer** rather than relying on chunk transactions.

## 9. Simple Approach: Idempotent Writer by Business Key

Writers must tolerate chunk reprocessing after rollbacks, worker crashes, or lost manager replies. In PostgreSQL:

~~~sql
CREATE TABLE normalized_order_staging (
    batch_key    VARCHAR(100) NOT NULL,
    order_id     BIGINT NOT NULL,
    partition_no INTEGER NOT NULL,
    net_total    NUMERIC(18, 2) NOT NULL,
    source_hash  VARCHAR(128) NOT NULL,
    PRIMARY KEY (batch_key, order_id)
);
~~~

An idempotent write pattern when **inputs and processing rules are immutable**:

~~~sql
INSERT INTO normalized_order_staging (
    batch_key, order_id, partition_no, net_total, source_hash)
VALUES (
    :batchKey, :orderId, :partitionNo, :netTotal, :sourceHash)
ON CONFLICT (batch_key, order_id)
DO UPDATE SET
    net_total = EXCLUDED.net_total,
    source_hash = EXCLUDED.source_hash,
    partition_no = EXCLUDED.partition_no;
~~~

The key `(batch_key, order_id)` guarantees at most **one result row** per record in a batch. However, `DO UPDATE` can **mask bugs** if the same record was assigned to different partitions by two workers or if calculations changed. Where discrepancies must be detected, adopt a **compare and reject on content mismatch** policy.

### A Stricter Option: Never Silently Overwrite

~~~sql
INSERT INTO normalized_order_staging (
    batch_key, order_id, partition_no, net_total, source_hash)
VALUES (
    :batchKey, :orderId, :partitionNo, :netTotal, :sourceHash)
ON CONFLICT (batch_key, order_id) DO NOTHING;
~~~

Then **reconcile** the existing row's values against the expected `net_total`, `partition_no`, and `source_hash`. `DO NOTHING` **only ignores duplicate inserts**; by itself it can also hide content conflicts without a reconciliation step. With concurrent writers, perform deduplication and validation within race-safe transactions/statements; never use a plain unlocked “SELECT then INSERT”.

### Things You Must Never Use as a Unique Idempotency Key

- `StepExecutionId`: can change when the job restarts; one `StepExecution` covers many items.
- `ChunkRequest.sequence`: a business item can be resent in a different chunk.
- `brokerMessageId`: republishing can generate a new ID.
- `threadName`, `partitionIndex`, or unstable row positions: do not identify a business effect across runs.

Choose keys tied to the actual **logical operation**, such as `(batchKey, transactionId, operationType)` for distinct side effects.

## 10. Spring Batch 5.x: Worker Chunk with Explicit Transaction Manager

A worker step in partitioning typically configures `StepBuilder`, `chunk(size, transactionManager)`, a `@StepScope` reader, a stateless processor, and a duplicate-safe writer.

Java 17+/Spring Batch 5.x example for the staging source from section 6:

~~~java
record OrderInput(long orderId, BigDecimal grossTotal) {}
record OrderOutput(long orderId, BigDecimal netTotal) {}

@Bean
@StepScope
JdbcPagingItemReader<OrderInput> orderReader(
        DataSource dataSource,
        @Value("#{jobParameters['batchKey']}") String batchKey,
        @Value("#{stepExecutionContext['partitionNo']}") Integer partitionNo) {

    return new JdbcPagingItemReaderBuilder<OrderInput>()
            .name("orderReader")
            .dataSource(dataSource)
            .selectClause("SELECT order_id, gross_total")
            .fromClause("FROM staged_order")
            .whereClause("""
                    WHERE batch_key = :batchKey
                      AND partition_no = :partitionNo
                    """)
            .sortKeys(Map.of("order_id", Order.ASCENDING))
            .parameterValues(Map.of(
                    "batchKey", batchKey,
                    "partitionNo", partitionNo))
            .rowMapper((rs, rowNum) -> new OrderInput(
                    rs.getLong("order_id"),
                    rs.getBigDecimal("gross_total")))
            .pageSize(200)
            .saveState(true)
            .build();
}

@Bean
ItemProcessor<OrderInput, OrderOutput> normalizeOrder() {
    return item -> {
        if (item.grossTotal() == null
                || item.grossTotal().signum() < 0) {
            throw new IllegalArgumentException("Invalid amount");
        }
        return new OrderOutput(
                item.orderId(),
                item.grossTotal().setScale(2, RoundingMode.HALF_UP));
    };
}

@Bean
Step orderWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager businessTransactionManager,
        ItemReader<OrderInput> orderReader,
        ItemProcessor<OrderInput, OrderOutput> normalizeOrder,
        ItemWriter<OrderOutput> orderWriter) {

    return new StepBuilder("orderWorkerStep", jobRepository)
            .<OrderInput, OrderOutput>chunk(
                    200, businessTransactionManager)
            .reader(orderReader)
            .processor(normalizeOrder)
            .writer(orderWriter)
            .build();
}
~~~

`orderWriter` is a bean you implement separately using idempotent SQL with `batchKey`/`partitionNo` in the right scope. The example above does not create tables, datasources, `JobRepository`, or manifests itself; it focuses on **passing the transaction manager at the chunk boundary**.

**Wiring note:** each worker `StepExecution` receives its own reader via `@StepScope`, yet singleton processors/writers can still be invoked concurrently by multiple workers. A stateless processor is a good starting point; shared writers must be thread-safe or scoped/designed appropriately. Do not enable multi-threaded steps inside a worker with a stateful reader without dedicated testing.

### Which Transaction Manager Actually Manages Writes?

If the writer uses JDBC datasource A while `businessTransactionManager` only manages datasource B, chunk commit/rollback **may not cover writes to A**. Verify:

1. Which datasource/transaction manager reader, writer, and business SQL use.
2. Whether the writer joins the active transaction via Spring-managed connections.
3. Whether other resources (JPA, JMS, HTTP, Kafka) participate in the transaction.
4. Which DB and transaction manager `JobRepository` uses, and whether metadata is atomic with business writes.

**Do not judge atomicity from annotations or bean names alone.** Inject an error after write and before commit, and inspect actual DB data to verify rollback covers the intended scope.

## 11. Failure Mode: Transaction Fails Yet Prior Commits Remain

Consider a worker processing chunks of 200 items:

~~~text
chunk 1: 200 items -> COMMIT
chunk 2: 200 items -> COMMIT
chunk 3: 200 items -> ROLLBACK due to deadlock
step:   retries chunk 3 if policy permits
~~~

**Chunk retry** can re-read or re-process items depending on reader, checkpoint, caching, and transaction behavior. Never assume the processor is called only once. **Reader state** must match an immutable source dataset; if source ordering shifts, checkpoints can point to different records.

| Error type | Example | Suitable handling |
| --- | --- | --- |
| **Transient** | DB deadlock, temporary timeout | Bounded retry with backoff; verify transaction rollback |
| **Permanent data** | Row missing key, schema violation | Skip per contract or fail; log reason and reconcile |
| **Consistency violation** | Two partitions write same order with different values | **Fail/alert**, do not retry endlessly to overwrite |
| **Infrastructure failure** | Worker/JVM killed | Restart via `JobRepository` + snapshot, replay-safe writer |
| **Ambiguous outcome** | Connection lost when DB might have committed | Check idempotency, reconcile, never blindly mark unwritten |

**Never use `skip(Exception.class)` unconditionally**: it can skip connection errors or invariant violations and report job success with missing data. `retryLimit`, `skipLimit`, and classifiers must align with business rules.

## 12. Independent Commits Do Not Mean All Data Is Ready to Publish

Many systems need results right after each chunk; this is **incremental visibility** and can work if downstream is designed to understand a `PROCESSING` state.

However, for financial reporting or end-of-day closing, downstream may require **batch-complete visibility**: either see all valid results of the batch, or see none of that batch's data.

**Never attempt to hold one giant transaction open for hours across all workers.** Very long transactions retain locks/row versions, starve other DB workloads, and still fail to cover external brokers/APIs without distributed transactions.

A more effective design is usually:

~~~mermaid
flowchart TD
    IN["Locked input snapshot"] --> P["Partition workers"]
    P --> S[("Staging results: chunk-by-chunk commits")]
    S --> V{"All partitions + reconciliation OK?"}
    V -- "Not yet" --> HOLD["Do not publish batch"]
    V -- "Yes" --> PUB["Publish barrier transaction"]
    PUB --> LIVE["Downstream sees only PUBLISHED batches"]
~~~

Each worker still commits independently into staging. **The publication point** solely governs when downstream sees the entire batch under an explicit read contract.

## 13. The Staging + Validation + Publish Barrier Pattern

PostgreSQL table definitions:

~~~sql
CREATE TABLE batch_run (
    batch_key          VARCHAR(100) PRIMARY KEY,
    snapshot_id        VARCHAR(100) NOT NULL,
    expected_partitions INTEGER NOT NULL CHECK (expected_partitions > 0),
    expected_records   BIGINT NOT NULL CHECK (expected_records >= 0),
    state              VARCHAR(20) NOT NULL
                       CHECK (state IN (
                           'PREPARING','PROCESSING','VALIDATING',
                           'PUBLISHED','FAILED')),
    published_at       TIMESTAMPTZ
);

CREATE TABLE batch_partition_result (
    batch_key      VARCHAR(100) NOT NULL,
    partition_key  VARCHAR(80) NOT NULL,
    state          VARCHAR(20) NOT NULL,
    expected_count BIGINT NOT NULL,
    actual_count   BIGINT NOT NULL,
    PRIMARY KEY (batch_key, partition_key)
);

-- normalized_order_staging was created in section 9;
-- every worker writes to it keyed by batch_key.
~~~

**Mandatory contract:**

- Workers **must never modify** staging for a batch already `PUBLISHED`.
- `batch_partition_result` must account for **all** fixed partitions in the manifest, not just currently present rows. Partition completion must be recorded through a verified mechanism; never update to `COMPLETED` **before** all data for that partition is truly durable.
- Verify `expected_records` against the snapshot and approved filter/skip rules; a total COUNT is only one of several checks.
- Publishing must be **serialized per batch** so two publishers cannot decide concurrently or publish prematurely while data is still mutating.

A final step can lock the `batch_run` row and verify state, transitioning to `PUBLISHED` only after validation genuinely passes:

~~~sql
BEGIN;

-- Acts as a publication lock for a single batch.
SELECT state
FROM batch_run
WHERE batch_key = :batchKey
FOR UPDATE;

-- Within the same controlled transaction step, the application verifies:
--   1) state = 'VALIDATING', matching snapshot_id;
--   2) fixed manifest has all expected_partitions;
--   3) every partition is COMPLETED;
--   4) business key set and business values match;
--   5) no writer still has permission to modify outputs.
--
-- Only after all conditions above pass:
UPDATE batch_run
SET state = 'PUBLISHED',
    published_at = CURRENT_TIMESTAMP
WHERE batch_key = :batchKey
  AND state = 'VALIDATING';

COMMIT;
~~~

This is an **outline of a publish transaction**, **not a complete stored procedure**: you must write code checking every invariant, inspecting the UPDATE row count, and handling races and write permissions. **A row lock on `batch_run` alone does not block writers modifying `normalized_order_staging`** unless writers participate in the locking/state protocol. You need a real **publication barrier**: stop/quiesce all workers for the batch and confirm termination, or require writer/claim operations to check state under an appropriate shared transaction protocol.

### Exposing Only Published Batches to Downstream

~~~sql
CREATE VIEW published_normalized_order AS
SELECT r.batch_key, r.order_id, r.net_total
FROM normalized_order_staging AS r
JOIN batch_run AS b ON b.batch_key = r.batch_key
WHERE b.state = 'PUBLISHED';
~~~

Downstream queries only this view/consumer contract, never staging directly. Once state transitions from `VALIDATING` to `PUBLISHED` in a single transaction, readers **starting after commit** see the batch through the view under their isolation mode. A query that started **before commit** may still see the old snapshot; that is normal MVCC semantics.

**Core point:** this achieves **atomic visibility via a publish flag**, **not a global atomic commit of all prior inserts**. If anyone can query staging directly or a writer can still edit rows after publication, this guarantee breaks.

## 14. Invariants Before Transitioning to PUBLISHED

A validation step should check multiple dimensions rather than stopping at `COUNT(*)`.

| Invariant | Check | Rationale |
| --- | --- | --- |
| **Complete partition set** | Fixed manifest vs COMPLETED partitions | No data slice skipped |
| **No active writers** | All workers actually stopped/finished, no stale jobs running | Prevents staging changes after validation |
| **No missing business keys** | `staged_order` left join output on `batchKey,orderId` | Total COUNT can match while keys are wrong |
| **No out-of-snapshot outputs** | Output left join staging | Catches stray/misassigned batch records |
| **Values match rules** | Recompute or reconcile checksums/aggregates | Avoids all rows present with wrong values |
| **Skips/filters per policy** | Error audit table and approved skip set | Never treat unexpected skips as success |
| **Consistent snapshot and rule version** | Job/manifest metadata/input hash | Avoids mixing deployments/reference data |
| **Accurate business totals** | SUMs, groupings by tenant/date/region | Catches total and business-boundary errors |

Reconciliation example across the two staging tables:

~~~sql
-- Source records without an output.
SELECT s.order_id
FROM staged_order AS s
LEFT JOIN normalized_order_staging AS o
  ON o.batch_key = s.batch_key
 AND o.order_id = s.order_id
WHERE s.batch_key = :batchKey
  AND o.order_id IS NULL;

-- Output records not present in the snapshot.
SELECT o.order_id
FROM normalized_order_staging AS o
LEFT JOIN staged_order AS s
  ON s.batch_key = o.batch_key
 AND s.order_id = o.order_id
WHERE o.batch_key = :batchKey
  AND s.order_id IS NULL;

-- Outputs written by a partition other than the manifest owner.
SELECT o.order_id, o.partition_no AS actual_partition,
       s.partition_no AS expected_partition
FROM normalized_order_staging AS o
JOIN staged_order AS s
  ON s.batch_key = o.batch_key
 AND s.order_id = o.order_id
WHERE s.batch_key = :batchKey
  AND o.partition_no <> s.partition_no;
~~~

If valid skips/filters exist, the expected `staged_order` set must be **adjusted using the audit table/approved rules** before concluding data is missing. If one source record validly produces multiple outputs, the business key model must reflect that as well.

## 15. Alternative: Incremental Output with Versions and Watermarks

Not every product needs to wait for the entire batch. For progress dashboards or near-real-time analytics platforms, downstream can accept partial data **if** a contract exists:

- Every output carries `batchKey`, `snapshotId`, `partitionKey`, or equivalent provenance.
- A durable `watermark`/progress tracker identifies completed slices.
- Queries must distinguish `PROVISIONAL` data from `FINAL` data.
- Never use provisional totals for end-of-day financial settlement.
- Replay/deduplication and result correction are supported when a partition retries.

Display example:

~~~text
Batch 2026-11-26
  partition P0 COMPLETED  250,000/250,000
  partition P1 COMPLETED  250,000/250,000
  partition P2 COMPLETED  250,000/250,000
  partition P3 FAILED     180,000/250,000

Current 930,000 records are PARTIAL data.
Do not label batch FINAL.
~~~

**Watermarks also require an explicit contract**: a timestamp stating “processed up to 10:00” does not prove all items before 10:00 were handled if late events or unfinished partitions exist. Watermarks driving publication decisions must reflect actual ownership/coverage.

## 16. Remote Chunking: Broker Commit and Reply Are Not Atomic

In **remote chunking**, the manager reads items and sends `ChunkRequest`. Workers process/write, commit the DB, and return `ChunkResponse`. Milestones can span separate transactions:

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Request broker
    participant W as Worker
    participant D as Business DB
    participant R as Reply broker
    M->>Q: ChunkRequest #42
    Q->>W: Deliver #42
    W->>D: BEGIN / write / COMMIT
    D-->>W: Commit succeeded
    W->>R: Publish ChunkResponse #42
    R->>M: Deliver reply #42
    M->>M: Correlate and record result
~~~

**Four states you must distinguish:**

1. **Broker receives request**: does not prove a worker ran.
2. **Worker DB commit**: data is written in DB, yet broker/manager may not know yet.
3. **Consumer ACK / reply publish**: part of middleware contract, does not inherently include DB commit.
4. **Manager receives and correlates reply**: step progress can aggregate; business reconciliation is still needed when required.

Dangerous scenario:

~~~text
Worker commits successfully.
Worker crashes before sending reply or before request ACK.
Broker may redeliver the chunk.
Another worker rewrites the same business items.
~~~

If the writer is idempotent, replay still yields the right result. If the writer increments/debits/emits events without an operation key, replay can corrupt data. **Correlation IDs match replies; they do not replace idempotency keys for business effects**.

Never claim “end-to-end exactly-once” simply because a broker has durable queues or workers use transactions. End-to-end guarantees must evaluate **source, broker, replies, `JobRepository`, business DB, and external side effects**.

## 17. Remote Partitioning: Worker Disconnects After Commit

In **remote partitioning**, the manager asks a worker to execute a `StepExecution` with an `ExecutionContext`. The worker may commit several chunks and then lose middleware connectivity before reporting status back to the manager.

~~~text
Manager -> partition P7
Worker A runs P7
  chunk 1 COMMIT
  chunk 2 COMMIT
  chunk 3 COMMIT
  worker step finishes
Network error -> reply never reaches manager

Manager sees only timeout / unknown status.
~~~

Do not immediately launch **worker B concurrently on the same P7** while worker A might still be running. That risks two executors writing to the same slice simultaneously. To protect against this:

- Use a **shared, authoritative `JobRepository`**, recording `StepExecution` per Spring Batch protocol.
- Check worker status, heartbeats/leases if supported by the architecture, and DB outputs.
- During recovery, ensure **no stale worker is still allowed to write**, or protect writes with sink-side fencing/versions/unique keys.
- Keep `ExecutionContext` and P7's input snapshot stable across restarts.
- Make writers idempotent by record/operation, not by hostname or dispatch attempt.

**A timeout means “no timely reply received”, not “the worker definitely has not committed”.**

## 18. JobRepository Metadata Does Not Replace Business Transactions

`JobRepository` manages metadata such as `JobExecution`, `StepExecution`, `ExecutionContext`, and read/write/commit/rollback counters. Business data may live in a different DB or the same DB under a different transaction manager/configuration.

| Observed state | What may have happened | What you must NOT conclude |
| --- | --- | --- |
| StepExecution FAILED | One worker failed; earlier chunks may have committed | “Step output DB is definitely empty” |
| StepExecution COMPLETED | Framework finished step per contract | “No business bugs from faulty SQL” |
| JobExecution FAILED | Overall flow failed | “All workers rolled back everything” |
| Broker request ACK | Broker handled delivery per policy | “Worker committed DB and manager got reply” |
| JobExecution COMPLETED | Framework completed job successfully | “All external APIs executed exactly once” |

When the business DB and `JobRepository` use separate datasources, always test the scenario where **one resource commits while the other fails to update metadata**. The system must tolerate replay when metadata lags behind a business commit. Even if the same datasource/transaction manager is used, verify in practice which metadata operations join the same transaction rather than relying on `DataSource` names or general assumptions.

**Never manually update `StepExecution` metadata to `COMPLETED`** to “match” partial DB outputs without reconciling and fully understanding worker state.

## 19. Events and APIs: Transactional Outbox Instead of Direct Calls

A worker may need both to update DB outputs and publish an `OrderNormalized` event to Kafka/RabbitMQ. If code writes to the DB and then calls the broker directly:

~~~text
DB COMMIT succeeds.
Broker publish fails.
Database has results, but downstream receives no event.
~~~

If done in the reverse order:

~~~text
Event publish succeeds.
DB COMMIT fails.
Downstream sees an event for non-existent data.
~~~

**Transactional outbox** mitigates this risk by storing **the business result and outbox record in the same DB transaction**:

~~~sql
CREATE TABLE normalized_order (
    batch_key  VARCHAR(100) NOT NULL,
    order_id   BIGINT NOT NULL,
    net_total  NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (batch_key, order_id)
);

CREATE TABLE outbox_event (
    event_id    VARCHAR(160) PRIMARY KEY,
    batch_key   VARCHAR(100) NOT NULL,
    order_id    BIGINT NOT NULL,
    event_type  VARCHAR(80) NOT NULL,
    payload     JSONB NOT NULL,
    state       VARCHAR(20) NOT NULL DEFAULT 'NEW'
);
~~~

~~~sql
BEGIN;

INSERT INTO normalized_order (batch_key, order_id, net_total)
VALUES (:batchKey, :orderId, :netTotal)
ON CONFLICT (batch_key, order_id)
DO UPDATE SET net_total = EXCLUDED.net_total;

INSERT INTO outbox_event (
    event_id, batch_key, order_id, event_type, payload)
VALUES (
    :eventId, :batchKey, :orderId, 'ORDER_NORMALIZED',
    :jsonPayload)
ON CONFLICT (event_id) DO NOTHING;

COMMIT;
~~~

`eventId` must be a **logical event ID** stable across retries, e.g., `batchKey + "/order/" + orderId + "/normalized"`, assuming each order emits exactly one such event per batch. A separate publisher reads the outbox and emits events; upon confirmed delivery per the broker contract, it marks the sent state according to the appropriate protocol.

**An outbox does not automatically guarantee once-only event consumption.** The publisher can publish and die before marking the outbox row `SENT`, causing the event to be resent. Consumers still need **deduplication/idempotency keys** on `eventId`. If events must be emitted only once the batch is `PUBLISHED`, the publisher must filter/join publication state or generate outbox events **after the publication barrier** by explicit design; never emit provisional results and label them `FINAL`.

## 20. When Do You Need Orchestration/Saga or Distributed Transactions?

If a job must update **multiple independent systems** (billing DB, CRM, inventory, broker), each system has its own transaction. One JVM cannot automatically roll everything back after some systems have committed.

There are three common architectural choices:

1. **Idempotent eventual consistency:** each system accepts retries and reconciliation; suitable when convergence over time is acceptable.
2. **Orchestration/Saga:** an orchestrator manages steps and business **compensations** when a later step fails (e.g., refunding, releasing inventory); compensation **is not ACID rollback** and can itself fail, requiring retries/monitoring.
3. **XA/2PC** if all resources/transaction managers genuinely support it and strict atomicity is mandatory; weigh performance, locking, coordinator failures, broker participation, and operational complexity.

**Do not default to 2PC simply because you want “if the job fails, roll back everything”.** A multi-hour batch with many chunks should not hold a distributed transaction open across its entire runtime. It is usually much easier to design with staging, publish barriers, idempotency, and controlled compensation.

### What Is Eventual Consistency?

If a system ensures all components **converge to a correct business state** after retries, reconciliation, and eventual delivery, that is a form of **eventual consistency**. It does not mean tolerating indefinite data loss: it requires SLAs, retry limits, DLQs/incident handling, metrics, and clear recovery mechanisms.

## 21. Fault-Injection Testing: Look Beyond Status

Tests must use a **fixed snapshot**, a real or production-equivalent DB (such as Testcontainers PostgreSQL), and **failure injection at commit boundaries**.

| Scenario | Injection | Required assertions |
| --- | --- | --- |
| Single chunk fails | Writer throws error before commit | That chunk rolls back; earlier commits remain |
| P3 fails after several chunks | Worker P3 throws after P0–P2 committed | Job reflects failure; partial data is not `PUBLISHED` |
| Retry/restart | Restart same `JobInstance` | No duplicate `(batchKey, orderId)`; complete final output |
| Two workers hit same business key | Controlled deliberate overlap | Conflict detected, not silently overwritten wrongly |
| Reference data changes | Change rate or rule between attempts | Snapshot/rule version prevents mixed outputs |
| Worker loses reply after commit | Block reply/broker after DB commit | Replay is idempotent; no double accumulation |
| Manager loses metadata after commit | Inject metadata error per infra model | Safe recovery/reconciliation; no shared-tx assumption |
| Publication barrier | Hold one partition incomplete | Downstream view hides batch until `PUBLISHED` |
| Outbox duplicate publish | Publish then crash before marking `SENT` | Consumer deduplicates by `eventId` |

### Why Use `CountDownLatch` Instead of `Thread.sleep`?

`Thread.sleep(500)` does not guarantee two transactions actually overlap on CI machines. Use a `CountDownLatch` or barrier to hold a worker at a **known point**:

~~~java
final class CommitBoundaryProbe {
    final CountDownLatch afterFirstCommit =
            new CountDownLatch(1);
    final CountDownLatch allowSecondPartition =
            new CountDownLatch(1);

    void firstPartitionCommitted() {
        // Call only from a hook/verification mechanism AFTER real commit.
        afterFirstCommit.countDown();
    }

    void blockSecondPartition() throws InterruptedException {
        if (!allowSecondPartition.await(
                15, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Timed out in test");
        }
    }
}
~~~

The test runner awaits `afterFirstCommit`, verifies **committed** results exist in the DB, and then makes the second partition fail or holds it prior to publish. Use `finally` to release latches and clean up tasks if the test fails. **Never call `firstPartitionCommitted()` immediately after `writer.write()` while the transaction is still open**, because `write` returning does not prove commit.

A test suite should also assert **rollbackCount**, **commitCount**, output business keys, and `StepExecution` metadata, not just `BatchStatus`.

## 22. Testing Consistency When Two Workers Share a DB

Suppose two workers have disjoint inputs yet both update a shared summary table. A useful test:

1. Have workers A and B both read an initial `account_balance` row.
2. Use a barrier so both prepare writes from the same stale value.
3. With a buggy `SELECT balance` then `UPDATE balance = :newBalance`, demonstrate the lost update risk.
4. Replace with `UPDATE balance = balance + :delta` and test concurrent additions.
5. **Continue by replaying the same operation ID** to show that atomic increment **can still add twice**.
6. Add a unique operation ID dedupe table and write increment + dedupe in **the same transaction**; verify only one addition takes effect.

Example schema for an idempotent effect ledger:

~~~sql
CREATE TABLE applied_operation (
    batch_key       VARCHAR(100) NOT NULL,
    operation_id    VARCHAR(120) NOT NULL,
    account_id      BIGINT NOT NULL,
    delta           NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (batch_key, operation_id)
);
~~~

A proper flow relies on **inserting the unique operation ID** inside the transaction (and rejecting conflicting payloads), updating the balance only when the operation is newly accepted. Both statements must live in **the same DB transaction**:

~~~text
BEGIN
  Check/insert operation ID via unique constraint
  If operation is new and data valid: update balance
  If operation already applied: verify prior values match and do not add again
COMMIT
~~~

Never run `SELECT count(*)` outside the transaction followed by `UPDATE`; two workers can both see “does not exist” and both apply the update. A unique constraint combined with proper transactions/locking is the foundation against races.

## 23. Metrics to Tell Whether Independent Commits Are Safe

| Metric | Operational question | Warning sign |
| --- | --- | --- |
| Per-partition `readCount/writeCount` | Which slice is slow or missing items? | One slice deviates sharply from expectations |
| `commitCount/rollbackCount` | Are there frequent rollbacks/retries? | Rollback spike |
| Commit latency p95/p99 | Can the DB handle the transaction volume? | Climbs as worker pool grows |
| Lock wait/deadlock | Are partitions contending on rows/indexes? | Lock timeouts, deadlocks |
| DB active/waiting connections | Are workers exhausting the pool? | Rising connection waits |
| `duplicate_operation_count` | Are replays frequent? | Sudden spike or value conflicts |
| `batch_publication_state` | Which batches are `FINAL`/`PUBLISHED`? | `VALIDATING` stuck for long |
| `validation_mismatch_count` | Are records missing/duplicated/wrong? | Any unapproved mismatch |
| `stale_worker_attempts` | Is an old worker still writing after restart? | Commits from invalid attempts |
| Outbox backlog/oldest age | Are events failing to reach downstream? | Eventual consistency exceeds SLA |
| Broker redelivery/reply timeout | Are remote outcomes ambiguous? | Retry storms, missing replies |

Never evaluate using `itemsPerSecond` alone. A 16-worker configuration might process items faster yet spike deadlocks, increase replays, and delay batch publication. **Correctness and *entire-pipeline* completion time** are the metrics that matter.

### Separate `processed`, `committed`, and `published`

~~~text
processed  = processor ran on item (may still roll back)
committed  = business DB transaction committed
published  = batch output published to downstream
~~~

These three numbers are different. Never increment a `committed` counter directly when the processor returns or when the writer finishes while the transaction is still open.

## 24. Performance Cost and Choosing Chunk Size

Transaction count rises as chunk size shrinks, meaning commit, lock, and metadata overhead usually increases. Yet overly large chunks cause:

- rollbacks to reprocess more items;
- transactions to hold locks/connections longer;
- larger memory buffers or JDBC batches;
- a single worker error to hurt partition tail latency;
- larger request/reply payloads in remote chunking.

An experiment matrix:

| Scenario | Chunk size | Concurrent workers | What to measure |
| --- | ---: | ---: | --- |
| A | 50 | 2 | Safe baseline, commit overhead |
| B | 200 | 2 | Commit latency and DB pool |
| C | 200 | 4 | Throughput, lock wait, rollbacks |
| D | 500 | 4 | Heap, transaction duration, retry cost |
| E | 200 | 8 | DB saturation, deadlocks, publish barrier delay |

With 1,000,000 source items and a chunk size of 200, the ideal number of successful data chunks is roughly 5,000 across the whole job—**not** 5,000 transactions inside one huge transaction. Actual commit counts may differ due to the final partial chunk, skips/filters, retries, metadata transactions, and reader settings.

**Increasing concurrency does not add consistency.** More workers increase concurrent transactions and lock contention risk; choose concurrency based on CPU, source throughput, DB pool, I/O, latency, and reconciliation/restart capability.

## 25. Runbook When a Job Is `FAILED` Yet the DB Already Has Results

When operators see a failed job while the output table already contains data:

1. **Identify `JobInstance`/`JobExecution`** and list `StepExecution`/partitions by `COMPLETED`/`FAILED`/`STARTED`/`UNKNOWN` status.
2. **Lock batch publication**: downstream must not treat incomplete staging as `FINAL`.
3. **Verify snapshot and manifest**: confirm partition counts, ranges, versions, and identifying `JobParameters` remain unchanged.
4. **Inspect committed transactions**: actual DB rows, commit/rollback counts, and external side effects.
5. **Classify the error**: permanent data, deadlock, DB timeout, worker crash, lost reply, or business mismatch.
6. **Check for stale workers**: ensure no old worker/process can still write to the slice during restart.
7. **Fix the root cause** without arbitrarily altering partition mappings or snapshots for the same `JobInstance`.
8. **Restart safely** via `JobRepository` and idempotency policies; expect some items may be replayed.
9. **Validate thoroughly**: business key sets, values, partition coverage, and metadata state.
10. **Publish** the batch only when validation passes and the publish barrier guarantees no unauthorized writes remain.
11. **Resolve outbox/DLQ** and downstream idempotency before closing the incident.

**Never hastily run `DELETE FROM output WHERE batchKey=...`** while workers might still write or downstream has already consumed external effects; deleting rows cannot roll back sent emails, payments, or messages.

## 26. Common Design Mistakes

| Symptom | Root cause | Fix |
| --- | --- | --- |
| Job `FAILED` yet output remains | Mistaking `JobExecution` for a global transaction | Embrace independent commits, staging/publish, restart |
| One failed partition skews report totals | Downstream reads staging directly | Publication gate or provisional contract |
| Retry doubles monetary totals | Writer uses additive update without dedupe | Business operation ID + transaction/unique constraint |
| Two workers overwrite each other | Overlapping partitions or shared aggregate row | Non-overlap/owner key, optimistic locking/atomic ops |
| Restart reads different data | Mutable source or changing partition mapping | Immutable snapshot/manifest |
| Reader rolls back yet DB output commits | Business write outside expected transaction manager | Verify datasource/transaction manager/resources |
| All rows present yet amounts wrong | Upsert overwrote values; reference data shifted | Rule versioning, hashes, value reconciliation |
| Worker committed yet manager timed out | Lost reply/ACK or broker/network issue | Idempotency, correlation, and outcome verification |
| Publisher emits event twice | Outbox published before marking `SENT` | Consumer dedupe by event ID |
| Batch `PUBLISHED` while worker still writes | Validation lacked writer quiescence/fencing | Publication barrier with explicit lock/permission protocol |
| Adding workers slows the job | DB pool/locks/indexes already saturated | Measure concurrency, reduce/rebalance load |
| Job `COMPLETED` yet external effects missing | Checked only `BatchStatus`, ignored outbox/DLQ | End-to-end reconciliation and convergence SLAs |

## 27. End-of-Lesson Practice Exercise

Build a **four-partition** pipeline from a 20,000-record snapshot, roughly 5,000 records per partition. Workers write `normalized_order_staging` keyed by `(batchKey, orderId)` with chunk size 200. Downstream may read only via `published_normalized_order` once the batch is `PUBLISHED`.

Execute:

1. **Normal run:** run all four partitions concurrently; verify outputs match all keys/values and appear in the view only after publish.
2. **Partial failure:** make P3 fail after its third chunk commits; verify P0–P2 still hold staging outputs, the job is not `COMPLETED`, and the view hides the batch.
3. **Restart:** fix the fault, restart the same `JobInstance`/snapshot; verify zero duplicates and all partitions finish.
4. **Duplicate dispatch:** deliberately assign one order to two workers; the test must catch the overlap or ownership conflict rather than silently overwriting.
5. **Lost reply:** when using a remote flow, block the reply after DB commit and let the chunk redeliver; data remains accurate via business idempotency.
6. **Publish barrier:** hold P2 incomplete; attempting to publish must fail. After P2 finishes and full-batch validation passes, publish succeeds.
7. **Outbox:** emit events from an outbox in a publisher simulating a crash after publish before marking `SENT`; consumer deduplication prevents double side effects.
8. **Benchmark:** test chunk sizes 50/200/500 and 1/2/4/8 workers, recording commit latency, DB waits, throughput, and total time to `PUBLISHED`.

### Pre-Production Checklist

- [ ] Identified actual transaction boundaries of every chunk/worker and involved datasources.
- [ ] Do not expect a `FAILED` `JobExecution` to roll back already-committed chunks/partitions.
- [ ] Snapshot/manifest, business rule version, and partition mapping remain immutable across restarts.
- [ ] Reader state/metadata aligns with transactions and checkpoints; writer is replay-safe.
- [ ] Unique business keys/idempotency keys exist and detect content conflicts rather than hiding them.
- [ ] Tested lock contention, deadlocks, lost updates, retries, and replays after uncertain commit outcomes.
- [ ] Where batch-complete visibility is required, use real staging + validation + publication barrier; downstream never reads staging directly.
- [ ] Old workers lose permission to modify staging after validation/`PUBLISHED`.
- [ ] Broker/API side effects use outbox/dedupe, bounded retries, and reconciliation policies.
- [ ] Fault-injection tests exist between commit–reply/ACK and after partial chunk commits.
- [ ] Metrics track per-partition counts, commits/rollbacks, DB pool, validation mismatches, publish state, and outbox backlog.
- [ ] Runbooks exist for partial success, `UNKNOWN` `StepExecution`, job restarts, and source/target discrepancies.

**Key takeaway:** **independent commits are normal Spring Batch behavior when scaling concurrently and distributedly**. A chunk transaction guarantees atomicity only for the resources actually participating in **that transaction**; it does not roll back commits made by other workers, does not freeze a shared source snapshot across threads, and does not guarantee once-only external effects. Consistent design requires **immutable snapshots, non-overlapping partitions, idempotent writers, reconciliation, publish barriers where needed, and retry/restart mechanics proven through realistic fault testing**.
