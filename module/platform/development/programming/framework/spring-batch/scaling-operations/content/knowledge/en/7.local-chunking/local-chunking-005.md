# Transaction Boundaries of the Chunk Processor in Spring Batch

When building a **chunk-oriented Step**, Spring Batch typically reads multiple items, processes each item with an `ItemProcessor`, and then writes the whole chunk with an `ItemWriter`. In standard synchronous chunk processing, **`process(item)` runs inside the transaction wrapping the chunk**, on the same thread as reading and writing. This does **not** mean each `process()` call has its own transaction, nor does it mean every side effect created by the processor will be rolled back.

Understanding transaction boundaries accurately is essential for scaling Spring Batch to large workloads using multi-threaded steps, parallel steps, partitioning, and distributed workers while preserving correctness on failure. A job that runs faster yet sends duplicate notifications, charges a customer twice, or drops items on restart cannot be considered a successful scaling effort.

This lesson belongs to the **Local Chunking** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. After completing it, you will be able to:

- Identify where a transaction begins and ends within a chunk, distinguishing callbacks from commits.
- Explain why a processor may be invoked again during retry, skip, rollback, or restart.
- Design pure-data processors, writers tolerant of repeated writes, and proper side-effect boundaries.
- Verify thread safety and transactions when multiple chunks or partitions execute concurrently.
- Measure, test, and operate chunk processing in both normal and failure scenarios.

## 1. One Chunk Has One Primary Transaction Boundary

Suppose a Step uses `chunk(100, transactionManager)` with no filtering, skipping, or retrying. One chunk reads 100 items, calls the processor on each item, and passes the 100 results to the writer.

```mermaid
sequenceDiagram
    participant S as Chunk-oriented Step
    participant TM as TransactionManager
    participant R as ItemReader
    participant P as ItemProcessor
    participant W as ItemWriter
    participant DB as Database
    S->>TM: Begin chunk transaction
    loop Up to 100 items (or until EOF)
        S->>R: read()
        R-->>S: item
        S->>P: process(item)
        P-->>S: processed item / null
    end
    S->>W: write(Chunk<output>)
    W->>DB: INSERT / UPDATE / batch statement
    DB-->>W: Write result
    S->>TM: Update checkpoint/metadata as appropriate; commit
    TM-->>S: Commit succeeded
    Note over S,DB: Next chunk uses its own transaction
```

Key distinctions:

1. In a standard chunk cycle, `ItemReader.read()` and `ItemProcessor.process()` are invoked **within the scope of the transactional chunk operation**.
2. The processor is called **per item**, but each call does not get an independent per-item transaction. The entire chunk shares the same primary commit boundary.
3. `ItemWriter.write(...)` receives a chunk of results; when the transaction manager and resources are configured properly, DB writes participate in the chunk's transaction.
4. Commit occurs **after** the writer returns and necessary checkpoint updates are performed. The writer returning does not guarantee data has already committed.
5. When fewer than 100 items remain at EOF, the final chunk can be smaller than 100. If the processor returns `null`, the item is filtered out so the count passed to the writer may be less than the count read.
6. A job spanning multiple chunks executes **multiple transactions**; Spring Batch does not wrap the entire job in a single long-lived transaction by default.

Whether operations are "in the same transaction" depends on the resource, transaction manager configuration, and thread. If the processor calls HTTP endpoints, writes files, or operates on another database outside that transaction, those side effects **do not automatically** roll back when the chunk transaction rolls back.

### Count Example

A chunk reads 100 orders. Of those, 8 orders are filtered (`process()` returns `null`), and 92 orders are passed to the writer.

| Metric | Value in example |
| --- | ---: |
| Read calls returning chunk items | 100 |
| Initial processor calls | 100 |
| Filtered items | 8 |
| Items passed to writer | 92 |
| Writer calls on the simple happy path | 1 |
| Transaction commits for the chunk | 1 |

If the writer fails and the framework performs retries or rollbacks, **actual processor/writer call counts can exceed** the happy-path numbers. Never use callback counts to conclude how many items were committed.

## 2. Distinguishing Four Types of Work Inside `process()`

A real-world processor can do several kinds of work. Their rollback behaviors differ.

| Work inside `process()` | When the chunk rolls back | What to do |
| --- | --- | --- |
| Value transformation, computation on immutable objects | The attempt's results can be discarded; recomputing is usually safe | Prefer deterministic transformations without side effects |
| Reading data via the same configured transaction/resource | Isolation/transaction rules apply; the read already occurred and its latency cannot be "undone" | Monitor queries, timeouts, isolation, and caching |
| Updating DB via a connection participating in the chunk transaction | DB changes normally roll back if the transaction rolls back | Verify actual transaction manager, datasource, and propagation in tests |
| Calling HTTP, sending Kafka/messages, writing files, sending emails, updating external systems | Typically **do not** roll back simply because the DB transaction rolls back | Move side effects to a durable, idempotent, or outbox mechanism |

A `@Transactional` annotation on a service method invoked by the processor **does not create cross-system consistency**. If the service is invoked through a Spring proxy and uses `Propagation.REQUIRED` with the matching transaction manager/resource, it normally joins the active transaction. `REQUIRES_NEW`, on the other hand, starts a separate transaction; its commit can survive even if the outer chunk rolls back.

In distributed systems, no local JDBC transaction automatically covers the database, message broker, and external APIs together. Your design must reflect real resource boundaries.

## 3. Ideal Processor: Deterministic Computation Without Side Effects

The easiest processor to retry is a pure-data processor: accept an item, validate, transform, and return a new item or `null` to filter.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;
import org.springframework.batch.item.ItemProcessor;

public record RawOrder(long id, String tenant, BigDecimal amount) {}
public record ReadyOrder(long id, String tenant, BigDecimal amount) {}

public final class NormalizeOrderProcessor
        implements ItemProcessor<RawOrder, ReadyOrder> {

    @Override
    public ReadyOrder process(RawOrder source) {
        Objects.requireNonNull(source);

        if (source.amount() == null || source.amount().signum() < 0) {
            throw new InvalidOrderException("Invalid amount: " + source.id());
        }
        if (source.amount().signum() == 0) {
            return null; // Filter: do not pass this item to the writer.
        }

        return new ReadyOrder(
                source.id(),
                source.tenant(),
                source.amount().setScale(2, RoundingMode.HALF_UP)
        );
    }
}

public final class InvalidOrderException extends RuntimeException {
    public InvalidOrderException(String message) {
        super(message);
    }
}
```

In a real project, place `public` types in their corresponding Java files; they are grouped together here for illustration.

**Why does this pattern fit chunk transactions?**

- It mutates no shared state, so multiple threads can invoke the processor concurrently if its other dependencies are also safe.
- Re-processing the same `RawOrder` yields the exact same `ReadyOrder`, making framework retries and restarts safe.
- Returning `null` has **filter** semantics, not an error requiring rollback.
- Throwing `InvalidOrderException` for invalid input lets a fault-tolerant Step fail or skip according to policy.

A processor using an `AtomicLong` to count callbacks may be thread-safe for incrementing, yet that total can still increment multiple times for the same item on retry, does not roll back with the DB, and is lost on restart. Never use an in-memory counter as the count of committed items.

## 4. Configuring Transactions with `chunk(..., transactionManager)`

The snippet below uses Spring Batch 5+ Java configuration. To focus on transaction boundaries, assume reader and writer beans are already defined with matching contracts and the transaction manager manages the datasource used by the writer.

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
public Step normalizeOrdersStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<RawOrder> orderReader,
        ItemProcessor<RawOrder, ReadyOrder> orderProcessor,
        ItemWriter<ReadyOrder> orderWriter) {

    return new StepBuilder("normalizeOrdersStep", jobRepository)
            .<RawOrder, ReadyOrder>chunk(100, transactionManager)
            .reader(orderReader)
            .processor(orderProcessor)
            .writer(orderWriter)
            .build();
}
```

Here `chunk(100, transactionManager)` sets the chunk size and supplies the transaction manager for the chunk-oriented Step. **Do not confuse the Step's transaction manager with a "processor transaction manager"**: the processor does not need `@Transactional` to run inside a normal chunk transaction.

When using multiple datasources, distinguish the read source, write target, and `JobRepository`. A local transaction manager typically manages **one specific resource scope**; if the source and target sit on separate resources, checkpoints and target writes may not commit atomically. When cross-system guarantees are required, design idempotency, staging/outbox tables, or appropriate coordination.

### Configuring a Writer with Safe Repeatable Writes

For example, in PostgreSQL with a unique constraint on `(batch_id, order_id)`, the writer can use an upsert. The snippet below assumes `ReadyOrder` includes a `batchId` in a real app or obtains a stable batch ID in the writer layer; to avoid mixing business units, the example uses `(tenant_id, order_id)` as the key for a current-state result table.

```java
import javax.sql.DataSource;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.context.annotation.Bean;

@Bean
public JdbcBatchItemWriter<ReadyOrder> orderWriter(
        DataSource dataSource) {

    return new JdbcBatchItemWriterBuilder<ReadyOrder>()
            .dataSource(dataSource)
            .sql("""
                INSERT INTO normalized_orders (tenant_id, order_id, amount)
                VALUES (?, ?, ?)
                ON CONFLICT (tenant_id, order_id)
                DO UPDATE SET amount = EXCLUDED.amount
                """)
            .itemPreparedStatementSetter((item, ps) -> {
                ps.setString(1, item.tenant());
                ps.setLong(2, item.id());
                ps.setBigDecimal(3, item.amount());
            })
            .build();
}
```

You must create the `(tenant_id, order_id)` unique constraint/index in the database. Upsert prevents duplicate rows in this example, but **does not solve all idempotency problems**: if the domain involves version history, cumulative events, or additive increments, `DO UPDATE` may be unsuitable. For multi-run batches, you often need `batch_id` or a version key inside the business key to preserve history.

A writer sharing the datasource with the configured transaction manager participates in chunk commits and rollbacks via Spring's transaction infrastructure. Verify this with real failure tests rather than assuming it from configuration alone.

## 5. What Happens When the Processor Throws an Exception?

**Without fault tolerance:** an error in `process()` fails the chunk, typically triggering a rollback of the chunk's transaction and leaving the Step failed. DB writes in that transaction are not committed. Previously committed chunks remain persisted.

**With fault tolerance:** Spring Batch can retry or skip according to exception type and configured limits. Exact rollback behavior depends on the exception, where it occurs, and the policy. Do not assume every skip always rolls back the entire chunk or that every retry always replays the exact same callbacks.

```mermaid
flowchart TD
    A["Begin chunk transaction"] --> B["read() → process(item)"]
    B --> C{"Did processor succeed?"}
    C -- "Yes, returned output" --> D["Add output to chunk"]
    C -- "Returned null" --> E["Filter item"]
    C -- "Threw exception" --> F{"Retry/skip policy"}
    F -- "Retryable" --> G["Retry per policy"]
    G --> B
    F -- "Skippable" --> H["Record skip; continue per policy"]
    F -- "Unrecoverable" --> R["Rollback / Step failed"]
    D --> W["Write chunk"]
    E --> N["Read next item"]
    H --> N
    N --> B
    W --> X{"Write & commit succeeded?"}
    X -- "Yes" --> Y["Commit chunk"]
    X -- "No" --> R
```

The diagram outlines logical branches and does not assert internal callback ordering when the framework recovers from a rollback. On writer errors, the framework may need to retry or scan to pinpoint the failing item by re-invoking callbacks; processor invocation counts can differ from the happy path.

### Example Step with Bounded Retry and Skip

```java
import org.springframework.dao.TransientDataAccessException;

// Chained after .reader(...).processor(...).writer(...)
.faultTolerant()
    .retry(TransientDataAccessException.class)
    .retryLimit(3)
    .skip(InvalidOrderException.class)
    .skipLimit(10)
.build();
```

The snippet above is a **StepBuilder continuation** from Section 4's example, not a standalone Java file. `retryLimit(3)` configures the maximum retry attempts under Spring Batch's retry mechanism, which does not universally mean "3 extra retries after the initial attempt" under every interpretation. Verify this behavior against real exceptions, retry policies, and your framework version.

`TransientDataAccessException` represents transient data-access errors classified by Spring; do not assume every DB error is safe to retry. `InvalidOrderException` is merely an illustrative exception for skipping. In production, establish skip/retry budgets per business rules, log clear reasons, and reconcile skipped items.

### Common Scenario Matrix

| Scenario | What can happen | How to verify |
| --- | --- | --- |
| Processor returns `null` | Item is filtered; not passed to writer | `filterCount`, expected output count |
| Processor throws non-retryable, non-skippable error | Chunk fails and rolls back per policy | `BatchStatus`, `rollbackCount`, DB state |
| Processor throws skippable error | Item is skipped; other items proceed under fault tolerance | `processSkipCount`, list of skipped keys |
| Processor throws retryable transient error | `process()` may be called again on the same item | Callback counts, retry logs, final output |
| Writer fails and rolls back chunk | Writer may be retried; processor may need to re-run | Check callback trace and total output |
| Job crashes after several committed chunks | Only incomplete work is reprocessed per checkpoint/restart | Restart test, `ExecutionContext`, target data check |

## 6. Retries and Rollbacks Do Not Undo Everything the Processor Did

### Anti-pattern: Emitting Events Directly Inside the Processor

```java
public ReadyOrder process(RawOrder item) {
    ReadyOrder result = normalize(item);
    notificationClient.send("ORDER_NORMALIZED", item.id());
    return result;
}
```

Suppose item 42 sends its notification successfully, and then the writer hits a deadlock when updating the DB. The chunk transaction rolls back. The framework retries the chunk and re-runs the processor, causing the notification for item 42 to be sent **twice** while only one DB write commits.

This is an **out-of-transaction side-effect bug**, not a thread-count bug. Switching from a multi-threaded step back to a single thread does not fix duplication on retry.

### Better Pattern: Transactional Outbox

If you must emit an event after data is persisted:

1. The processor only produces the result payload and event metadata, without calling external systems directly.
2. Within the same DB transaction as the writer, insert/update the result **and** insert an outbox row with a unique event key.
3. After commit, a separate publisher reads committed outbox rows, dispatches the message, and marks it sent.
4. Because the publisher can redeliver after a crash, consumers must process events **idempotently** by event ID.

```mermaid
sequenceDiagram
    participant B as Batch chunk
    participant D as Database
    participant O as Outbox publisher
    participant M as Message broker
    B->>D: INSERT result + INSERT outbox in the same DB transaction
    alt Commit succeeds
        D-->>B: Commit
        O->>D: Read committed outbox rows
        O->>M: Publish event with eventId
        M-->>O: Ack
        O->>D: Mark outbox row sent
    else Rollback
        D-->>B: Roll back both result and outbox
    end
```

Even an outbox does not guarantee exactly-once delivery out of the box: a crash between broker acknowledgment and marking the outbox sent can cause redelivery. Consumer idempotency remains an essential part of the architecture.

### Why "Call After Commit" Still Needs Care

`@TransactionalEventListener(phase = AFTER_COMMIT)` or transaction synchronization can defer a callback until after the DB commit. However, if the process crashes right after the DB commit and before the callback executes, the event can be lost; if sending succeeds and the process crashes before recording it, another layer's retry can resend it. For business actions requiring durable delivery, an outbox is generally better than an in-memory callback.

## 7. `@Transactional` on the Processor: Is It Needed?

In a standard chunk-oriented Step, `process()` already executes inside the chunk's transaction. Adding `@Transactional` on a service or processor requires a specific reason and an understanding of propagation.

| Propagation | Meaning inside an active chunk transaction | Risks / considerations |
| --- | --- | --- |
| `REQUIRED` (default) | Joins the existing transaction if invoked through a proxy using the matching manager | Does not create per-item commits; must ensure compatible resources |
| `SUPPORTS` | Joins if a transaction already exists | Does not replace the chunk transaction boundary |
| `REQUIRES_NEW` | Suspends the outer transaction and starts a new one | Independently committed side effects can survive a chunk rollback |
| `NOT_SUPPORTED` | Executes non-transactionally for the proxied scope | DB updates/side effects lose chunk atomicity |
| `NESTED` | May use savepoints depending on transaction manager and resource | Not supported by all managers/resources; not a distributed transaction |

Dangerous example:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AuditSideEffectService {
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void persistAudit(long orderId) {
        // Writes to audit table and commits independently.
    }
}
```

If the processor calls `persistAudit(42)` and the chunk writer later fails, the audit row may commit independently while the order result does not exist. On retry, the audit row may be written twice.

Furthermore, Spring transaction annotations typically work via proxies. **Self-invocation within the same class** bypasses the proxy; offloading work to another thread also does not automatically carry over the original thread's bound transaction context. Never slap `@Transactional` on as a "quick fix" for inconsistency without identifying the real transaction manager.

### Observing Transaction Context During Investigation

During development, you can check whether Spring has bound an active transaction to the current thread:

```java
import org.springframework.transaction.support.TransactionSynchronizationManager;

boolean txActive =
        TransactionSynchronizationManager.isActualTransactionActive();
```

Returning `true` only proves Spring sees an active transaction on the current thread. It **does not prove** that HTTP calls, file writes, or another datasource participate in that transaction, nor that it will commit. Use tracing, SQL logs, and rollback tests to verify participating resources.

## 8. How Reader Transactions and Checkpoints Differ

For JDBC or file readers, `read()` may execute inside the **same chunk transaction callback**, yet the source does not necessarily support rolling back read operations.

- **JDBC cursor/paging:** transaction and cursor behavior depend on reader type, driver, datasource, isolation, and connection; checkpoints must reflect data actually processed successfully.
- **File readers:** line cursors advance in memory; a DB rollback does not "rewind the physical file." Spring Batch manages state, buffering, and restart behavior according to the reader's contract.
- **Queue/message readers:** some systems wrap message receipt in a transaction; for readers consuming from transactional queues, Spring Batch provides options like `readerIsTransactionalQueue()` to avoid buffering with broken redelivery semantics. Always match the reader/transaction contract.

Recovery state is managed through `ItemStream` and `ExecutionContext`, while Step/Job metadata is persisted in `JobRepository`. When transaction managers, source/target datasources, and the repository involve separate connections, understand **each system's commit boundary**; do not claim checkpoints and target writes are always atomic in every setup.

### Common Mistake

A processor stores a `lastSeenId` field, updates it per item, and persists it outside the transaction. If the writer rolls back the chunk after `lastSeenId` advances, a restart using that value as an offset can skip uncommitted items. Never use "last ID seen by the processor" as a checkpoint unless explicitly tied to commits and processing order.

With multi-threaded chunks, chunks can finish **out of read order**. Checkpoints based on a shared read position demand extra scrutiny; `@StepScope` does not give each thread separate state within the same `StepExecution`. If restartability cannot be proven, consider partitioning over stable data ranges so each worker has its own `StepExecution`.

## 9. How Concurrency Affects Transactions

### 9.1. Multi-Threaded Step (Local Chunking)

A Step can use a `TaskExecutor` to process multiple chunks concurrently within one JVM. In a concurrency-safe design, each chunk runs within its own context and transaction on its executing thread; **there is no single shared transaction spanning all threads**.

```mermaid
flowchart TB
    S["One StepExecution"] --> A["Chunk A / Thread 1\nTransaction A"]
    S --> B["Chunk B / Thread 2\nTransaction B"]
    S --> C["Chunk C / Thread 3\nTransaction C"]
    A --> DB["Shared Database"]
    B --> DB
    C --> DB
```

Consequences:

- Chunk B may commit before chunk A even though A read earlier.
- Rolling back chunk A does not roll back chunk B or C.
- Reader/processor/writer/listeners of the same StepExecution may be called concurrently; mutable state must be thread-safe.
- A DB lock or unique constraint can trigger lock waits or deadlocks when concurrent transactions touch overlapping data.
- Total open transactions and connections must fit within the database pool's real capacity.
- Never execute non-idempotent side effects in the processor assuming "it's inside the Step transaction."

### 9.2. Parallel Steps and Partitioning

Each worker Step/partition has its own StepExecution and advances chunks with its own transactions. When partitioning by `customer_id` or hash bucket, ensure partitions **do not accidentally write the same data slices** unless business rules permit it; transaction isolation does not fix flawed partitioning logic.

If partition 1 rolls back a chunk, already-committed chunks in partition 2 remain persisted. The manager aggregates worker statuses, yet does not provide a global transaction spanning all partitions. Restarts rely on per-partition state and idempotent writers.

### 9.3. Remote Chunking and Remote Partitioning

When manager and workers run in separate JVMs, the manager's local transaction **does not propagate across the broker** to encompass worker DB transactions. Sending, processing, and acknowledging a chunk message occur across distinct commit points. Network timeouts can leave the manager unsure whether a worker committed.

Therefore you must:

- Distinguish data write transactions from message acknowledgments.
- Tolerate message redelivery, retries, and worker restarts.
- Use stable business keys, request keys, or event IDs for idempotency.
- Track metrics for in-flight requests/chunks, retries, queue backlog, and latency.
- Never claim exactly-once semantics just because local chunk transactions are configured.

## 10. Chunk Size, Locks, Timeouts, and Resource Limits

Chunk size affects commit frequency, items held in RAM, and how long transactions stay open.

| Small chunks | Large chunks |
| --- | --- |
| Frequent commits, shorter per-transaction duration | Fewer commits, can optimize batch writes |
| Higher commit/metadata overhead per item | Holds more items/buffers and connections longer |
| Fewer items reprocessed on rollback | One failure forces many items to reprocess |
| Shorter lock duration, though throughput may be lower | Higher risk of lock contention, transaction log growth, and timeouts |

There is no universally "best" size for every workload. Test multiple configurations on the **same data snapshot**, measuring the entire Step and all involved resources.

Hypothetical example writing 1 million items with no filtering or errors:

- Chunk size 100: roughly 10,000 commits.
- Chunk size 1,000: roughly 1,000 commits.
- If the writer uses JDBC batching, larger chunks may cut round-trips; if DB lock contention or memory pressure rises, overall results can worsen.

**Note:** actual commit counts recorded by the framework can include or be affected by additional processing paths, trailing chunks, recovery, and rollbacks. The figures above are ideal item/chunk estimates, not an exact `commitCount` guarantee.

### Timeouts and Isolation

In some workloads, transaction timeout, isolation, and propagation must match business requirements. Changing isolation affects snapshot consistency and locking; raising timeouts can mask slow queries or deadlocks. To configure transaction attributes on StepBuilder, use the API matching your Spring Batch version and verify with integration tests; never add options based on guesswork.

Scaling from 1 to 8 or 16 workers increases concurrent connections, locks, and active transactions. A pure-data processor does not eliminate writer or database bottlenecks.

## 11. Observing Transactions and Processors Properly

When benchmarking local chunking, collect metrics across layers:

| Category | Key metrics | Purpose |
| --- | --- | --- |
| Step-wide | Wall-clock time, output items/sec throughput | Assess overall workload completion speed |
| Progress | `readCount`, `writeCount`, `filterCount`, per-phase skips | Understand recorded inputs/outputs |
| Transactions | `commitCount`, `rollbackCount`, chunk duration | Reveal commit overhead and error handling |
| Processor | Total callbacks, average and p95/p99 latency | Spot CPU cost, API/DB waits, and abnormal retries |
| Writer | Chunk write count, latency, DB lock/commit latency | Separate callback completion from real commits |
| Threads and pools | Active threads, queue wait, DB connection wait | Pinpoint concurrency bottlenecks |
| Correctness | Missing/duplicate output IDs, checksums/business totals | Ensure scaling does not corrupt data |

**Do not confuse total processor time with Step wall-clock duration:** across 8 threads, 8 processors running concurrently for 10 seconds accumulate roughly 80 seconds of total timer duration even though the Step finishes that stage in 10 seconds. Use wall-clock time for true throughput and cumulative timers to quantify load.

To investigate retries, compare **actual `process()` call counts** against Step recorded counts and target data. Retries/rollbacks can process an item multiple times; filters and skips also affect the difference.

### Signs of Design Flaws

- `afterProcess` emitted an event while `rollbackCount` rises: external side effects may be duplicated.
- `afterWrite` logs "success" before commit and the DB later rolls back: logs do not match committed data.
- `readCount` increases yet target data does not match: check filters, skips, checkpoints, transactions, and writer.
- Adding workers drives up `db_pool_pending` or lock waits: throughput may stagnate even with idle CPU.
- Restarts produce duplicate records: writer lacks idempotency or data/partition boundaries shifted.

## 12. Deliberate Testing for Rollbacks, Retries, and Restarts

Testing the happy path is not enough. Any Step bound for production needs a structured failure test matrix:

| Scenario | How to induce | Expected verification |
| --- | --- | --- |
| Processor returns `null` | Include orders with amount = 0 | Items filtered, outputs valid, no rows created for them |
| Processor throws non-retryable error | Invalid input configured as non-skippable | Chunk fails/rolls back per policy; prior committed chunks stay |
| Processor throws skippable error | Negative amounts with bounded skip config | Only bad items skipped; output counts/keys exact |
| Writer hits transient DB error | Inject transient failure on one write | Retried within limits; ultimately no duplicates or missing rows |
| Failure after external side effect | Send notification then force writer failure | Detects duplicate events; validates idempotency/outbox fix |
| Worker stops before commit | Kill process during controlled failure window | Restart does not miss uncommitted chunks |
| Worker stops after commit | Kill process right before/during state transition | Idempotency keeps data valid when status is uncertain |
| Concurrent chunks | Multi-threaded step with controlled overlapping data | No lost updates, races, or duplicates |
| Restart failed partition | Other partitions committed, one partition failed | Only needed work re-runs per config; final data correct |

### Illustrative SQL Reconciliation

For the example's output, you can check for duplicate keys (if the table lacks a unique constraint), counts per tenant, and total amounts:

```sql
SELECT tenant_id, order_id, COUNT(*) AS duplicate_count
FROM normalized_orders
GROUP BY tenant_id, order_id
HAVING COUNT(*) > 1;

SELECT tenant_id,
       COUNT(*) AS total_orders,
       SUM(amount) AS total_amount
FROM normalized_orders
GROUP BY tenant_id
ORDER BY tenant_id;
```

For tables storing multiple `batch_id`s, filter queries to the batch under test. A unique constraint makes the duplicate query return 0, yet you still must **check for missing/extra keys and wrong values**, since a bad record can overwrite a valid one without creating a duplicate row.

When testing rollbacks, verify **actual DB data state**, not just `StepExecution.rollbackCount` or exceptions in logs.

## 13. Common Mistakes in Chunk Transaction Design

| Mistake | Impact | Fix |
| --- | --- | --- |
| Assuming each `process()` call is a commit | Misjudges rollbacks and retry counts | Document chunk-level transactions; test errors before/after writer |
| Sending HTTP, emails, or messages inside processor | Duplicate side effects despite DB rollback | Decouple side effects; use outbox/idempotency |
| Overusing `@Transactional(REQUIRES_NEW)` in processor | Secondary DB commits ahead of chunk | Choose proper propagation; avoid unintended independent commits |
| Believing `@Transactional` spans every datasource/broker | Wrong atomicity assumptions | Inventory transaction managers and participating resources |
| Processor holding per-item/chunk mutable state | Races under multi-threading; state does not roll back | Design stateless or properly scoped state |
| Reader checkpointing by "last seen item" | Restart skips uncommitted items | Follow `ItemStream`/`ExecutionContext` contracts and test restarts |
| Treating `afterWrite` as guaranteed commit | Reports success before transaction commits | Separate pre-commit callbacks from durable confirmation |
| Unbounded retries on all exceptions | Loops business errors, prolongs transactions, floods targets | Classify retry/skip/fail, cap attempts, and add backoff |
| Huge chunk sizes just to reduce commits | Massive rollbacks, longer locks, high RAM usage | Benchmark throughput, latency, locks, and memory |
| Increasing threads when DB connections are saturated | Timeouts, contention, and lower throughput | Monitor pool waits/DB locks; cap concurrency |
| Trusting `COMPLETED` without data checks | Misses dropped writes or wrong values | Reconcile IDs, checksums, and business totals |

## 14. Production Checklist: Chunk Processor Transactions

- [ ] Identified the transaction managers and resources for reader, processor, writer, and `JobRepository`.
- [ ] Clear on where `process()` executes inside a chunk; never confuse callbacks with commits.
- [ ] Processor is preferably stateless, deterministic, and free of non-rollbackable side effects.
- [ ] If the processor accesses the DB, verified actual transaction propagation and isolation.
- [ ] Avoided `REQUIRES_NEW` or out-of-transaction resources without an explicit consistency design.
- [ ] Retry, skip, and rollback limits are defined per exception and tested with deliberate failures.
- [ ] Reader/`ItemStream`/`ExecutionContext` support checkpointing and restarts under the configured concurrency.
- [ ] Writer is idempotent on re-execution; output enforces unique keys or deduplication.
- [ ] External events/APIs use outbox, idempotency, or reconciliation; never assume exactly-once.
- [ ] Multi-threaded steps/partitioning share no unsafe mutable state.
- [ ] Chunk size, DB connection pool, transaction timeouts, and locks benchmarked under representative load.
- [ ] Measured wall-clock throughput, p95 callback latency, commit/rollback counts, and queue/pool waits.
- [ ] Tested crashes before/after commit, restarts, and full output key/value reconciliation.
- [ ] Runbook documented for repeated chunk failures, when to stop the job, and when to restart.

## 15. Self-Check Questions

1. In a Step with `chunk(100, transactionManager)`, do 100 processor calls correspond to 100 transactions or one primary chunk transaction?
2. Why can a notification sent from `process()` be delivered twice even though the writer commits to the DB only once?
3. How does `@Transactional(propagation = REQUIRES_NEW)` inside a processor differ from `REQUIRED` when a chunk rolls back?
4. When a processor returns `null`, is that item skipped or filtered? Which metric reflects this?
5. Why is `ItemWriteListener.afterWrite` not a guarantee that the transaction has committed?
6. In a multi-threaded step, does rolling back chunk A affect chunk B that just committed? What data invariants should you verify?
7. If a JDBC writer writes to a datasource managed differently from the Step's transaction manager, what must you verify before claiming rollbacks are safe?
8. Raising chunk size from 100 to 1,000 lowers theoretical commit count, yet what can cause real throughput to drop?
9. Propose a test to detect a checkpoint skipping items after a crash between two chunks.
10. When moving from local chunking to remote chunking, which transactions can and cannot span the broker and workers?

**Takeaway:** In standard synchronous chunk processing, `ItemProcessor` executes inside the **chunk's** transaction boundary, with no per-item commit. A DB transaction rolls back only participating resources; external side effects and in-memory mutable state do not automatically revert. To scale Spring Batch safely, keep processors re-executable, writers idempotent, and checkpoints reliable, and verify behavior with retry/restart tests and data reconciliation.
