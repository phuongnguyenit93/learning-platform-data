# Ordering Within a Spring Batch Partition

## 1. Problem Statement: Does a Partition Truly Process in Order?

In Spring Batch, **partitioning** splits a large dataset into independent work units so that multiple worker Steps execute concurrently. This is an effective scaling approach for large data workloads, but **running the right set of records** and **processing them in the right order** are two distinct requirements.

For example, each bank account has a sequence of events:

~~~text
Account A: A#101 (+100) -> A#102 (-30) -> A#103 (+10)
Account B: B#201 (+50)  -> B#202 (-20)

Partition A: reads and processes A#101 -> A#102 -> A#103
Partition B: reads and processes B#201 -> B#202

When running in parallel, the execution schedule could be:
A#101, B#201, B#202, A#102, A#103
~~~

Interleaving between A and B is acceptable if the business logic only requires **each account to be processed in its own order**. However, if A#103 is applied before A#102, the resulting account state may be wrong even though every event is eventually written.

In the **SPRING_BATCH_SCALING_OPERATIONS** module, ordering preservation requirements must be clarified before choosing a multi-threaded step, parallel steps, partitioning, or distributed processing. This lesson focuses on the question:

> **How do we preserve a clearly defined business order inside a partition, even when other partitions run in parallel and the Job has to retry/restart?**

After this lesson, you will know how to:

- Distinguish between **input order**, **processing order**, **completion order**, **commit order**, and **observation order**.
- Determine the ordering scope to protect: job-wide, per-partition, or per-business-key.
- Design appropriate partition keys, deterministically ordered queries, worker Steps, and writers.
- Identify configurations that break ordering, especially concurrency **inside** a worker, asynchronous processing, remote I/O, and retries.
- Verify ordering across crash/restart, late-arriving data, partitions running at skewed speeds, and increased concurrency.

## 2. Defining Exactly What Is Meant by Ordering

### 2.1. Five Different Kinds of Order

| Order Type | Meaning | What Needs Clarification |
|---|---|---|
| **Input order** | In what order the reader returns records | Does the SQL query have a stable ORDER BY; does the file have deterministic reading rules? |
| **Processing order** | In what order the processor starts processing records | Is the Step single-threaded; is there an async processor/executor? |
| **Completion order** | In what order each item/chunk operation finishes | Can operations with different latencies overtake one another? |
| **Commit order** | In what order transactions or side effects are durably confirmed | Are there multiple concurrent transactions or writers? |
| **Observation order** | In what order downstream receives/sees the results | Do the DB query, message broker, API, or file export have their own ordering contract? |

These five concepts are not equivalent.

Suppose a reader returns items **1, 2, 3** in order. If the Step uses a TaskExecutor, and processing 1 takes 300 ms, 2 takes 40 ms, and 3 takes 10 ms, items or chunks can complete/commit out of the 1 → 2 → 3 order. If a writer uses an asynchronous queue, even a Step calling the writer sequentially does not prove that downstream receives items in order.

On the other hand, **relational databases have no default row order**. Executing INSERTs in the order 1 → 2 → 3 does not cause a SELECT statement without an ORDER BY clause to return rows in that sequence.

### 2.2. Choosing the Ordering Scope Before Choosing the Technique

| Scope | Example | Starting Solution |
|---|---|---|
| Job-wide | Every transaction must be emitted in a single global sequence | Single sequential output thread or a sequential gather/sort/publish stage |
| Per-partition | Within a partition, record n must be processed before n+1 | Reader with stable ordering, sequential worker, synchronous writer |
| Per-business-key | All events with the same accountId must follow the exact sequence | Route an entire key to the same partition and process sequentially per key |
| Per-time-window | Records from an earlier day must finish before the next day | Barrier/checkpoint between windows or processing stages |
| Not required | Independent image/file transformations whose outcome does not depend on schedule | Higher concurrency can be used if correctness allows |

**Ordering within a partition** does not imply ordering **across partitions**. If the same business key is split across two concurrently running partitions, each partition may maintain internal order perfectly while the combined event sequence for that key still becomes wrong.

### 2.3. Two Properties to Keep Separate

- **Deterministic input:** Given the same data snapshot and filter conditions, the reader always produces the same item order.
- **Ordered side effects:** The business state changes observed by downstream systems must follow the defined happens-before relationship.

Deterministic input is an **important but insufficient condition** for ordered side effects. For business logic requiring “event k+1 is applied only after k”, you must also design write boundaries, commits, retries, and result observation.

## 3. Ordering Across Spring Batch Execution Levels

~~~mermaid
flowchart TB
    M[Manager Step] --> P[Partitioner]
    P --> A[Partition A - worker Step]
    P --> B[Partition B - worker Step]
    A --> A1[A#101]
    A1 --> A2[A#102]
    A2 --> A3[A#103]
    B --> B1[B#201]
    B1 --> B2[B#202]
    A3 --> F[Reconcile results]
    B2 --> F
~~~

The diagram illustrates **the order to maintain within A and B**; the two branches have no happens-before constraint relative to each other.

### 3.1. Partitioning Differs from Multi-Threaded Step

A manager Step can distribute partitions to multiple worker Steps within the same JVM or across different processes. Under typical configuration, each worker Step runs the chunk-oriented read–process–write loop on its own single thread. Therefore, **different workers running in parallel do not by themselves break ordering within each sequential worker**.

However, if you attach a TaskExecutor to the worker Step, add an async processor/writer, or offload processing calls to an executor inside the processor, **a single partition can also be processed concurrently**. Never infer execution ordering merely from the term “partition”.

| Execution Mode | Ordering Within a Partition | Ordering Across Partitions |
|---|---|---|
| Sequential worker Step, deterministic reader, synchronous writer | Can be preserved within controlled transaction/side-effect boundaries | Not guaranteed |
| Local partitioning, each worker Step sequential | Can be preserved per partition | Not guaranteed |
| Remote partitioning, each worker Step sequential | Can be preserved if worker/broker/side effects have an appropriate contract | Not guaranteed |
| Worker Step with a TaskExecutor processing multiple chunks | Not guaranteed by default | Not guaranteed |
| Async processor/remote I/O that does not preserve completion order | Can reorder completion or side effects | Not guaranteed |
| Remote chunking | Depends on dispatch, workers, result aggregation, and writing | Not automatically guaranteed |

**Note:** Spring Batch manages JobExecution/StepExecution and checkpoints; that is not equivalent to an ordering guarantee across all ItemReaders/ItemWriters, queues, or downstream systems.

### 3.2. Item Order and Chunk Boundaries

In a **sequential chunk-oriented Step**, the reader fetches items and the processor is invoked in the processing loop in read order. The writer receives a **Chunk** of items that were not filtered out. If the writer iterates sequentially over the chunk and completes synchronously, the operations invoked by the writer are ordered within that scope.

Even so:

1. The processor can filter an item by returning null; the written item sequence will **no longer contain all elements**, although the relative order of remaining items can still be preserved.
2. Retry or rollback can cause an item/chunk to be **invoked again**. The sequence of *attempts* is no longer simply 1, 2, 3; the **ultimately committed** data is what the business must reconcile.
3. A writer might dispatch requests in parallel or return before side effects complete; in that case, the order of writer calls does not prove the order in which an external system records them.
4. If the reader reads data that can change across restarts, merely saving a checkpoint does not prove that the order has not changed.

Illustrative example (transactions committed sequentially; no retries):

~~~text
Chunk 1: read [1,2,3] -> process [1,2,3] -> writer [1,2,3] -> COMMIT
Chunk 2: read [4,5,6] -> process [4,5,6] -> writer [4,5,6] -> COMMIT
~~~

If an async writer sends 1, 2, 3 to three concurrent API requests, responses may arrive as **3, 1, 2**. The ItemWriter interface itself does not guarantee that an external API applies side effects in order.

## 4. Designing Partition Keys Aligned with Business Ordering

### 4.1. Assigning All Events of a Key to the Same Partition

Suppose the business requires each **accountId** to be updated in ascending **sequenceNo** order. A simple and verifiable approach is partitioning by accountId (or a hash of accountId):

~~~text
Partition 0: accountId {A, D, G, ...}
Partition 1: accountId {B, E, H, ...}
Partition 2: accountId {C, F, I, ...}
~~~

For each account, only **one partition** processes all of its events within a Job. If a worker handles multiple accounts concurrently within its bucket, the reader needs a stable rule to group and sort by account, for example:

~~~sql
SELECT account_id, sequence_no, event_id, amount_delta
FROM account_events
WHERE partition_bucket = :bucket
  AND sequence_no <= :snapshot_sequence_limit
ORDER BY account_id ASC, sequence_no ASC, event_id ASC;
~~~

This SQL only illustrates the sorting approach. The **snapshot_sequence_limit** condition must be compatible with the data's numbering rules (global limit or per-account limit); do not use a global limit number if sequence numbers only have meaning within each individual account without defining how the watermark is fixed. If the data design has no partition_bucket, you can use a suitable hash expression and ensure the query/index is sufficiently efficient.

**Partitioning by accountId keeps the same key in one partition**, but if a single partition holds millions of events for account A, A can become a straggler. In that case, there are two architectural options:

- Keep strict ordering for account A and accept that A is a sequential branch with throughput limits.
- Split A into multiple barriered stages or use order-independent processing proven by business rules; change the partitioning strategy in a controlled way.

You cannot simultaneously require every event of an account to be applied strictly sequentially and expect dependent events to be processed completely independently across multiple workers without coordination.

### 4.2. Splitting by Sequence Range: Watch Partition Boundaries

Suppose an account is split as follows:

~~~text
Partition P0: A#1 ... A#100
Partition P1: A#101 ... A#200
~~~

Even though P0 processes 1 → 100 and P1 processes 101 → 200, P1 can commit A#101 before P0 finishes A#100. That is a **violation of job-wide per-account ordering**, even though it is **not an ordering violation internal to P0 or P1**.

If the business requires A#100 to finish before A#101, you must add a **barrier** between ranges, coordinate consumers by sequence, or change the partitioning scheme. If you only need commutative aggregation (for example, SUM of deltas where you can prove no order-dependent side effects occur), you can relax the ordering contract to gain parallelism.

### 4.3. Partition Count Does Not Equal Concurrency Level

Partition count is the number of logical work slices; concurrency is the number of slices processed simultaneously. You can create 64 partitions while running only 8 workers concurrently. Increasing the worker count can change completion times **across** partitions; it should not change the order **within** each partition if the sequential design and checkpoints are solid.

During resource analysis, measure throughput/partition, slowest partition duration, CPU, connection pool, database lock waits, and retries. Adding more workers does not fix broken ordering caused by the partition key or a reader lacking ORDER BY.

## 5. Reader: Producing a Deterministic Input Order

### 5.1. No ORDER BY, No Guaranteed SQL Order

Common mistake:

~~~sql
-- No guarantee that rows are returned in primary key order.
SELECT account_id, sequence_no, amount_delta
FROM account_events
WHERE account_id = :accountId;
~~~

An index, execution plan, or test run might happen to return the expected order. That does not constitute an SQL contract.

If sequence_no is **unique per account and immutable**, you can use:

~~~sql
SELECT account_id, sequence_no, event_id, amount_delta
FROM account_events
WHERE account_id = :accountId
  AND sequence_no <= :cutoffSequence
ORDER BY sequence_no ASC;
~~~

At the data layer, appropriate constraints and indexes should be in place, for example in PostgreSQL:

~~~sql
ALTER TABLE account_events
ADD CONSTRAINT uq_account_sequence
UNIQUE (account_id, sequence_no);

CREATE INDEX idx_account_events_order
ON account_events (account_id, sequence_no);
~~~

In practice, PostgreSQL may already use the index created by the UNIQUE constraint for this query; **do not create redundant indexes** if the query plan confirms one is unnecessary. The two SQL statements illustrate independent ideas; adding a separate index should be evaluated against the real schema.

If sorting by a **non-unique** timestamp, a deterministic tie-breaker is needed:

~~~sql
ORDER BY event_time ASC, event_id ASC;
~~~

A timestamp does not by itself establish business causality. If two events share the same timestamp yet require deterministic causal ordering, use a sequence/counter issued by the source under an appropriate contract rather than arbitrarily inferring order from event_id.

### 5.2. Paging, Cursors, and Restart

| Reader / Source | What to Check to Preserve Ordering |
|---|---|
| JdbcCursorItemReader | SQL has ORDER BY, source data is stable, cursor/connection settings are appropriate, ItemStream checkpoints properly |
| JdbcPagingItemReader | Sort key is stable and unique, query does not mutate the dataset during paging/restart |
| Repository/API pagination | API contract for sort/page/cursor; prevents duplicates or gaps when new data is inserted |
| FlatFileItemReader | Fixed line order of the file version; file is not modified/overwritten between runs |
| Kafka/JMS/queue | Ordering contract per partition/session and per consumer processing; retry/redelivery may affect it |
| Custom reader | Deterministic results, resumability, checkpointing, and partition boundaries are tested |

With **offset pagination** on a table undergoing inserts/deletes, pages can duplicate or skip elements even with ORDER BY. With **keyset pagination** on a stable key, the query typically takes the form:

~~~sql
SELECT account_id, sequence_no, event_id, amount_delta
FROM account_events
WHERE account_id = :accountId
  AND sequence_no > :lastSequenceNo
  AND sequence_no <= :cutoffSequence
ORDER BY sequence_no ASC
LIMIT :pageSize;
~~~

The **lastSequenceNo** variable here is the completed watermark according to the checkpoint policy, not a number kept solely in worker RAM. When resuming after a crash, advance the checkpoint only for work that has safely committed. If JobRepository and the business database use different transaction resources, you must combine idempotent writes and reconciliation to handle the **written-but-uncheckpointed** window.

The **cutoffSequence** parameter must be fixed and persisted across restarts. If data can be modified or deleted in the already-read portion, a single cutoff does not create an immutable snapshot; you need a database snapshot, materialized workset, immutable event log, or an equivalent consistency mechanism.

### 5.3. StepScope Reader Example by Account Partition

Illustrative example using Spring Batch 5 APIs, assuming immutable event records, monotonically increasing unique sequence per account, and a partition context containing **accountId** and **cutoffSequence**:

~~~java
import javax.sql.DataSource;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

public record AccountEvent(
        String accountId,
        long sequenceNo,
        long eventId,
        long amountDelta) {}

@Bean
@StepScope
public JdbcCursorItemReader<AccountEvent> accountEventReader(
        DataSource sourceDataSource,
        @Value("#{stepExecutionContext['accountId']}") String accountId,
        @Value("#{stepExecutionContext['cutoffSequence']}") Long cutoffSequence) {

    return new JdbcCursorItemReaderBuilder<AccountEvent>()
        .name("accountEventReader")
        .dataSource(sourceDataSource)
        .sql("""
            SELECT account_id, sequence_no, event_id, amount_delta
            FROM account_events
            WHERE account_id = ?
              AND sequence_no <= ?
            ORDER BY sequence_no ASC
            """)
        .preparedStatementSetter(ps -> {
            ps.setString(1, accountId);
            ps.setLong(2, cutoffSequence);
        })
        .rowMapper((rs, rowNum) -> new AccountEvent(
            rs.getString("account_id"),
            rs.getLong("sequence_no"),
            rs.getLong("event_id"),
            rs.getLong("amount_delta")))
        .fetchSize(500)
        .saveState(true)
        .build();
}
~~~

**Conditions of this example:**

1. Each StepExecution gets its own StepScope reader. Never share a stateful cursor across partitions.
2. Configure the worker Step to read/process/write **sequentially**; do not add a TaskExecutor to the worker.
3. The account's event range and cutoff must be stable; if an account spans multiple partitions simultaneously, account-wide ordering needs additional coordination.
4. saveState(true) enables the reader to persist state via ItemStream; it does **not** automatically make checkpoints atomic with side effects in external systems.
5. The code is a sample configuration snippet; declare the package/class, datasource, Step/Job, and writer appropriate for your actual version.

## 6. Processor and Writer: Where Ordering Is Most Commonly Lost

### 6.1. Pure, Synchronous Processor

For independent items, a pure processor merely transforms input data without holding shared mutable state:

~~~java
public record PreparedEvent(
        String accountId,
        long sequenceNo,
        long eventId,
        long deltaCents) {}

public class EventProcessor
        implements org.springframework.batch.item.ItemProcessor<AccountEvent, PreparedEvent> {

    @Override
    public PreparedEvent process(AccountEvent event) {
        return new PreparedEvent(
            event.accountId(),
            event.sequenceNo(),
            event.eventId(),
            event.amountDelta());
    }
}
~~~

A pure processor reduces thread-safety and restart complexity, but is **not sufficient** to guarantee ordered side effects if the writer or downstream works asynchronously.

If the processor must call an API per item, ask: is the API read-only lookup, or does it perform a business action? If the API has side effects and a timeout occurs after the server already applied the action, retries can cause duplication. Evaluate an idempotency key, sequence guard, or outbox depending on the API contract.

### 6.2. Synchronous Writer Following Chunk Order

A synchronous writer can iterate through elements in the order received:

~~~java
import org.springframework.batch.item.Chunk;
import org.springframework.batch.item.ItemWriter;

public final class OrderedWriter implements ItemWriter<PreparedEvent> {

    private final EventRepository repository;

    public OrderedWriter(EventRepository repository) {
        this.repository = repository;
    }

    @Override
    public void write(Chunk<? extends PreparedEvent> chunk) {
        for (PreparedEvent event : chunk) {
            repository.applyInOrder(event);
        }
    }
}
~~~

**EventRepository** above is an illustrative business contract, not a built-in Spring Batch class. To truly preserve ordering, **applyInOrder** must complete synchronously and enforce proper ordering/transaction semantics; simply looping over a list is insufficient if the repository dispatches asynchronous requests under the hood.

In addition, the writer is called after the processor has filtered out null items. Verify business expectations for filtered items: if every sequence number must be applied, you cannot drop an event and continue without an explicit rule.

### 6.3. Target-Side Sequence Guard: Protecting Against Retries and Out-of-Order Execution

When event order affects business outcomes, enforce an **invariant in the target database**. For instance, an account state table with account_id, balance_cents, last_sequence. If sequences must be contiguous starting from 1:

~~~sql
UPDATE account_state
SET balance_cents = balance_cents + :deltaCents,
    last_sequence = :sequenceNo
WHERE account_id = :accountId
  AND last_sequence = :sequenceNo - 1;
~~~

- **1 row updated:** the valid next event was applied in the current transaction.
- **0 rows updated:** could indicate a duplicate, a sequence gap, a non-existent account, or contention. Do not assume all zero-row outcomes mean success; query the state and idempotency table to classify the cause.
- If the event was already committed in a previous run, retry logic must recognize **the same event_id, same payload/version** as already applied and acknowledge safely without adding the delta again.
- If there is a true sequence gap, halt/wait/route to error handling according to business rules; never silently skip and advance last_sequence to a higher number.

You can add a **processed_events(account_id, event_id, payload_hash, sequence_no)** table with a unique constraint and record rows in the **same transaction** as the state change. If using two databases or calling an external API, you need separate idempotency/reconciliation mechanisms; do not assume cross-system atomicity.

Target-side guards are valuable because even if application configuration is altered (adding a misconfigured worker, redelivering a message), the database rejects out-of-order application instead of silently producing corrupt state.

### 6.4. Write Order vs. Read-Back Order

Even if the writer commits event 1 before 2, consumers must query with ORDER BY whenever exact display ordering is required:

~~~sql
SELECT account_id, sequence_no, amount_delta
FROM account_event_projection
WHERE account_id = :accountId
ORDER BY sequence_no ASC;
~~~

Never use physical table order, auto-increment order across separate transactions, log emission timestamps, or network response arrival times as a proxy for business ordering when they were not designed to reflect causal relationships.

## 7. Is a Sequential Worker Step Enough?

The answer depends on **the contract being protected**. To preserve input order and synchronous processing within a partition, the following conditions typically must all hold true simultaneously:

1. The reader has a **deterministic and stable** order.
2. The partition key is appropriate: items with ordering dependencies stay in the same partition or have defined barriers.
3. The worker Step does not process multiple items/chunks concurrently when strict ordering is required.
4. The processor does not trigger asynchronous side effects that overtake each other.
5. The writer and target system confirm operations synchronously in the required order; transactions and checkpoints are properly understood.
6. Retries/restarts may re-execute work but do not cause duplicates or sequence skipping.
7. Consumers have sequence-aware read/publish rules if observation order is also part of the SLA.

A sequential Step makes condition 3 easy to satisfy, but does not by itself prove 1, 2, 4, 5, 6, or 7.

### 7.1. Baseline Worker Step Configuration

Use a single-threaded chunk-oriented worker Step to minimize non-determinism:

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemWriter;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
public Step orderedWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<AccountEvent> reader,
        ItemProcessor<AccountEvent, PreparedEvent> processor,
        ItemWriter<PreparedEvent> writer) {

    return new StepBuilder("orderedWorkerStep", jobRepository)
        .<AccountEvent, PreparedEvent>chunk(200, transactionManager)
        .reader(reader)
        .processor(processor)
        .writer(writer)
        .build();
}
~~~

There is no TaskExecutor configured **inside** this Step. The manager can still distribute multiple partitions so different worker Steps run concurrently.

The number **200 items/chunk** is merely an example. Too small a chunk increases commit overhead; too large a chunk holds transactions open longer, increases rollback cost, and delays checkpoints. If consumers must observe **each individual event** immediately after application, chunked commits will expose an entire batch at once; re-evaluate the visibility contract rather than assuming each item is published as soon as the processor finishes.

### 7.2. When Concurrency Must Be Used Inside a Partition

If throughput demands force concurrent processing of multiple items within the same partition, identify which steps can run in parallel:

- **Pure, independent computation:** compute transformations concurrently, then gather results into a single output stage **ordered by sequence**.
- **Order-dependent writes:** must still pass through a sequential applier or a verified sequence guard/ordered commit mechanism.
- **Multiple independent keys inside one partition:** route work into per-key lanes, each processing sequentially; however, you must bound queue counts and define per-key restart/checkpointing.
- **Commutative parts of the work:** if business rules prove an operation is order-independent, drop the ordering constraint for that portion and aggregate afterward.

For example, three items require CPU computation taking [300, 40, 10] ms. Transformations may finish as [3, 2, 1], but a **reorder buffer** aggregator must wait for 1 before emitting [1, 2, 3]. This introduces **head-of-line blocking**, consumes RAM, and requires crash-recovery mechanisms for buffered results. Never use an in-memory reorder buffer as the sole checkpoint store.

## 8. Retry and Restart: Preserving Business-Meaningful Execution Order

### 8.1. Considering Call Order Alone Is Insufficient

Consider the following chunk sequence:

~~~text
Chunk [10,11,12]
  attempt 1:
    apply 10 -> apply 11 -> apply 12 -> error at commit/ack
  rollback, or commit state unknown due to multiple systems
  attempt 2:
    apply 10 -> apply 11 -> apply 12
~~~

At the application layer, items may be invoked twice. If the transaction rolls back completely in the target system, re-execution is safe. But if side effects were already committed by another API/DB, the second attempt can duplicate data or write out of order.

Distinguish between:

- **At-most-once attempt:** no repeated calls; events can be lost on crash.
- **At-least-once execution:** calls may repeat; requires idempotency.
- **Exactly-once business effect:** each event is applied once in terms of final business outcome; must be proven via transactions/deduplication/guards, not inferred from how many times the reader emits an item.

These are properties of overall system behavior, **not automatic modes** enabled by flipping a single flag in Spring Batch.

### 8.2. Failure Windows and Mitigation Approaches

| Failure | Ordering Risk | Required Control |
|---|---|---|
| Worker crashes before chunk commit | Chunk is reprocessed; potential duplicate invocations | Proper transaction rollback and checkpointing |
| Target committed but JobRepository checkpoint not yet updated | Replay of same items; duplicate side effects | Idempotency key/sequence guard, reconciliation |
| Async API receives item k+1 before k | Effect order is inverted | Sequential dispatch/ordered consumer or target-side sequence guard |
| Retrying k while k+1 keeps running | k+1 written prematurely | Do not allow overtaking k on strictly sequential write paths |
| Re-reading when data has been inserted/modified | Item sequence differs from before crash | Fixed snapshot or immutable workset |
| Partition reassigned while old worker has not fully stopped | Two workers write to the same key simultaneously | Proper ownership/lease/fencing; transactional guard checks |
| Manager crashes while workers are still running | Hard to synchronize COMPLETED/FAILED state | JobRepository, reconciliation, conditional restart procedures |

**Restartability** does not automatically guarantee target-side ordering. Correctness after restart relies on immutable input conditions and identifiable/deduplicated side effects.

### 8.3. Checkpoints Must Align with Commit Progress

In Spring Batch, StepExecution and ExecutionContext store progress metadata; ItemStreams support checkpointing. However, a **“read up to item 100” counter** is meaningful only if the system can confirm that items up to 100 have completed according to the required contract.

When the target database is separate from JobRepository, check this window:

~~~text
1. Writer commits A#100 to the business database.
2. The process crashes before the corresponding checkpoint is saved.
3. A new worker re-reads A#100.
4. The writer recognizes that A#100 has already been applied and does not add the delta a second time.
5. Only then does it proceed with A#101.
~~~

If step 4 unconditionally skips whenever **sequenceNo <= last_sequence**, a corrupted event sharing the same sequence number but carrying a different payload could also be skipped. Compare the applied key/id and content to avoid masking data conflicts.

### 8.4. Skip/Filter Policies Must Be Valid Under Ordering Constraints

If business data strictly requires sequences 1, 2, 3 without omissions, skipping 2 and applying 3 can violate invariants. Classify cases clearly:

- State-neutral items eligible for filtering: relative order of remaining items can be preserved.
- Mandatory-sequence items that are business no-ops: still mark the sequence as processed per contract.
- Permanently failing items: fail the partition, route to a repair/reconciliation queue, or apply an explicit business rule for skipping and continuing.

Do not enable unlimited skips merely to force a Job to finish; a COMPLETED status that omits a required event can still leave corrupted data.

## 9. Observing Ordering in Production

### 9.1. Technical Metrics and Business Invariants

Measure both performance and correctness:

| Category | Metric / Check | Purpose |
|---|---|---|
| Execution | Job/Step duration, read/write/filter/skip/rollback counts | Identify load conditions, retries, and errors |
| Partition | partitionName, workerId, start/end, records/sec | Detect stragglers and unintended concurrency |
| Sequence | lastAppliedSequence per key, gap/duplicate/out-of-order counts | Detect business ordering violations |
| Writer | transaction duration, commit p95/p99, lock waits, retries | Pinpoint bottlenecks in the sequential write path |
| Downstream | publish lag, receive sequence, consumer offset/ack | Distinguish commit order from observation order |
| Resource | CPU, GC, pending DB connections, queue depth | Evaluate limits when scaling workers |

Metrics containing dynamic accountId, eventId, or partitionName labels can cause **very high cardinality**. Use logs/traces for specific IDs, aggregated metrics by error/Step type or bounded groups, and business-data queries/dashboards for deep investigations.

### 9.2. Structured Logging

For example, each chunk commit can emit a structured record:

~~~text
jobExecutionId=317
stepExecutionId=992
partitionName=account-A
workerInstance=worker-03
firstSequence=101
lastSequence=200
writtenCount=100
commitStatus=success
durationMs=475
~~~

On errors, also log **expectedSequence**, **actualSequence**, **eventId**, exception type, and whether it is retryable. Avoid logging sensitive data, unnecessary payloads, or secrets. Logs are investigative evidence, **not a replacement** for durable progress storage.

### 9.3. Signals Requiring Immediate Attention

- **lastAppliedSequence** for an account jumps from 100 to 102 when the contract forbids gaps.
- “Out of order” event counts spike immediately after adding a TaskExecutor or async API.
- Retries increase on already-committed sequences, accompanied by duplicates or deadlocks.
- One partition finishes far later due to a failure at the head of its chain, even while other workers sit idle.
- End-of-job data checksums match, yet downstream notifications are emitted out of order; this indicates a need to inspect **side effect order**, not just target table rows.

## 10. Trade-Offs Among Ordering, Throughput, and Scaling Architecture

~~~mermaid
flowchart TD
    R[Do items in a partition have ordering dependencies?] -->|No| P[Can run in parallel if idempotent and thread-safe]
    R -->|Yes| S[Is scope per-key or job-wide?]
    S -->|Per key| K[Keep same key in one partition]
    S -->|Job-wide| G[Stage + sort + sequential publish / barrier]
    K --> T[Sequential worker Step or ordered sink]
    G --> T
    T --> V[Measure throughput, DB/API bottlenecks, retry/restart]
    V --> E[Verify ordering invariants]
~~~

| Approach | Advantage | Cost / Risk |
|---|---|---|
| Single-threaded worker per partition | Easy to reason about, low risk of internal reordering | A hot key is bounded by sequential throughput |
| Multiple partitions, each sequential | Scales across independent keys while preserving per-key order | Data skew, no job-wide ordering |
| Async compute then reorder before write | Leverages CPU for independent computation | Buffering, head-of-line blocking, complex restarts |
| Database sequence guard | Blocks invalid updates during retries/concurrency | Per-key lock contention, extra queries/transactions |
| Stage all results then sort/publish | Separates parallel compute from ordered emission | Higher I/O, latency, and staging cost |
| Single thread for the whole Job | Simplest ordering contract | Usually cannot utilize distributed resources |

If most CPU time is spent on independent item transformations, you can parallelize the **compute phase** while keeping the **publish phase ordered**. If the primary bottleneck is sequential writes for a single account, adding more partitions or pods cannot eliminate that account's data dependency; revisit business requirements or the storage model.

**Ordering does not equal thread safety.** A reader/writer synchronized to prevent data races can still receive chunks in a different order. Likewise, ordered processing without idempotency can still double-write upon retry.

## 11. Real-World Scenario: Replicating an Account Event Stream

### 11.1. Requirements

The system receives 6 million events per night across 100,000 accounts. Each account has a **monotonically increasing, unique sequenceNo**, contiguous according to source rules; some accounts have far more events than others. The target must update account_state and emit a confirmation event after commit. SLA: Job completes within 40 minutes.

Initial design:

~~~text
Source account_events
      |
      v
Partitioner by stable hash bucket of accountId
      |
      +---- Worker 1: account A, D, ...
      +---- Worker 2: account B, E, ...
      +---- Worker 3: account C, F, ...
      |
      v
Target account_state + processed_events
      |
      v
Outbox -> publisher -> downstream consumer
~~~

Ordering definition:

- Within **a single account**, account_state must be applied in ascending sequenceNo order without skipping mandatory gaps.
- Different accounts have **no** ordering constraints relative to each other.
- Instead of creating 100,000 StepExecutions for 100,000 accounts, test a reasonable bucket count based on load and metadata overhead; every event for an account must land in the same bucket, and the reader within a bucket sorts by accountId then sequenceNo. Keep the bucket mapping deterministic across restarts.
- The outbox is written in the same transaction as state and idempotency records; the publisher/consumer must preserve per-account ordering, e.g., a queue/partition route keyed by accountId with sequential processing and proper retry handling.
- The end-of-job report is published only after all partitions are verified and completed.

**Note:** An outbox itself closes the message-loss window between commit and publish, but **does not automatically guarantee ordering** if multiple publishers concurrently read outbox rows for the same account and dispatch them in parallel. You must add sequence-ordered selection/publishing policies and protect ack/retry handling.

### 11.2. Verification Experiments

Run against the same data snapshot and compare configurations:

| Configuration | Hypothesis | What to Verify |
|---|---|---|
| 1 active partition, sequential worker | Baseline with easily observable ordering | Sequences, throughput, and p95 commit latency |
| 4 active partitions, sequential workers | Scales when keys are independent | No per-key ordering violations |
| 16 active partitions, sequential workers | Can be faster if DB still has headroom | Lock waits, connection pool, GC, stragglers |
| Add TaskExecutor to each worker | Throughput may rise but breaks commit order | Tests must detect or DB guard must reject out-of-order writes |
| Kill worker mid-chunk | Restart does not corrupt ordering | No lost or duplicate business side effects |
| Kill worker after target commit | Replay can occur | Sequence guard/idempotency eliminates duplicate side effects |
| Source data modified after cutoff is fixed | Order/dataset may change | Must use stable snapshot/workset or fail safely |

Do not use matching total row counts as the sole pass criterion; total balances, final sequences, processed_events, outbound event order, and final states must all be reconciled.

### 11.3. Minimum Ordering Test Suite

For each account in the test dataset, construct a standard sequence:

~~~text
A: (seq=1, +100), (seq=2, -30), (seq=3, +20)
B: (seq=1, +50),  (seq=2, -10)
C: (seq=1, +5)
~~~

Expected results:

~~~text
A: lastSequence=3, balance=90
B: lastSequence=2, balance=40
C: lastSequence=1, balance=5
~~~

Beyond final state, verify logs/audits or the applied_events table to confirm A: **1 → 2 → 3** and B: **1 → 2** per account.

Mandatory failure test cases:

1. **Uneven acceleration:** delay A#2 while speeding up A#3; A#3 must not be applied before A#2 completes.
2. **Same-event retry:** resend A#2 after it has already committed; balance must not decrease by another 30.
3. **Missing sequence:** omit A#2 from the snapshot; the worker must report a gap per policy rather than applying A#3.
4. **Crash replay:** kill the worker after committing A#2 but before checkpointing; on restart, A#1..3 still have exactly one effect per event.
5. **Multiple workers on the same key:** intentionally create overlapping partitions for A to confirm the guard detects and rejects conflicts.
6. **Outbox publisher concurrency:** two publishers attempt to pick up A#2 and A#3; the consumer must not observe A#3's state before A#2 if the contract forbids it.
7. **Late-arriving data:** insert an event with an older timestamp but a newer sequence; process according to canonical sequence definition rather than retroactively splicing into committed history.
8. **Varying worker counts:** compare 2 and 8 workers on an identical snapshot; per-key sequence outcomes and business invariants must remain unchanged.

Every test must validate two outputs: **final state** and **recorded sequence of effects**. Two runs with identical final balances can still differ in event order, notifications sent, or intermediate states that matter to the business.

## 12. Pre-Implementation Design Checklist

- [ ] Documented the ordering contract explicitly: per-key, per-partition, or job-wide.
- [ ] Partition key does not slice across event chains with mandatory happens-before ordering; if it does, barriers/coordination are added.
- [ ] Reader uses ORDER BY with a stable, unique sort key or deterministic tie-breaker.
- [ ] Input has a clear snapshot/watermark/workset whose semantics do not change on restart.
- [ ] Worker Step has no unintended TaskExecutor or async side effects.
- [ ] Stateful Reader/Writer beans are scoped per StepExecution, without shared mutable cursors/buffers.
- [ ] Writer has transactions and sequence/idempotency guards matching business requirements.
- [ ] Retry, rollback, skip, and restart behaviors are defined for both duplicate and missing events.
- [ ] Downstream systems are tested for observation order, not just writer invocation order.
- [ ] Metrics exist for out-of-order, duplicate, gap, lag, rollback, and p95 commit latency.
- [ ] Load tests cover multiple partitions, hot keys, and varying worker counts.
- [ ] Crash tests cover pre-commit/post-commit failures and restarts on a different worker.

## 13. Summary

**Ordering within a partition** is a property that must be designed across **the entire data processing pipeline**, starting from partitioning strategy, reader queries, worker concurrency configuration, processor/writer logic, commits, and continuing through checkpoints and downstream consumers. A sequential worker Step with a deterministically ordered reader is a solid starting point, but it is not sufficient if side effects are asynchronous, retries are non-idempotent, or source data changes across restarts.

The decisive principle is **scoped ordering**: different partitions may interleave normally, while records with ordering dependencies must be placed within the same protected scope or coordinated explicitly. Once this scope is clearly defined, you can choose practical concurrency levels, measure bottlenecks, and scale Spring Batch while preserving Job correctness.

**Documentation to cross-check for your version:** Spring Batch Reference Documentation on Scaling and Parallel Processing, Partitioning, Chunk-Oriented Processing, JobRepository/ExecutionContext, ItemStream, StepScope, and Retry/Restart; documentation for the specific ItemReader/ItemWriter in use; database documentation on ORDER BY, isolation/transactions; and broker documentation on ordering/redelivery. Verify the exact APIs and guarantees of the Spring Batch, Spring Boot, and middleware versions in your project.
