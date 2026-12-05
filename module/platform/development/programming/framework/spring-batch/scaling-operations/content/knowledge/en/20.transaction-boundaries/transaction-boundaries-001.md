# Local Chunk Transactions in Spring Batch

## 1. Objectives and Context

In the **SPRING_BATCH_SCALING_OPERATIONS** module, we scale Spring Batch for large datasets using multi-threaded steps, parallel steps, partitioning, and distributed models. However, increasing concurrency before understanding transactions easily leads to situations where **a job reports failure while partial data has already been written**, **retries produce duplicate side effects**, or **restarts skip records**.

This lesson belongs to the **Transaction boundary** chapter and focuses on **local chunk transactions**: a chunk processed within the same application/JVM, coordinated by Spring Batch using the transaction manager attached to the step. From there, we analyze what changes when multiple chunks run concurrently locally and when moving to other scaling architectures.

After completing this lesson, you will be able to:

- Identify when a chunk transaction starts, commits, and rolls back; distinguish a chunk transaction from the entire step/job scope.
- Explain the difference between **the transaction boundary in Spring Batch** and **the actual rollback capability of sources/targets**.
- Predict data state after errors, retries, skips, and restarts, even when chunks complete out of order.
- Configure chunk transactions in Spring Batch 5.x, understanding the impact of isolation, timeout, and propagation.
- Measure contention, deadlocks, and commit duration, and choose chunk size/concurrency based on actual resources.

> **Scope:** “Local” here means chunk operations run within a single JVM. It **does not automatically mean** all participating systems are inside a single ACID transaction. A local step can still call APIs, read files, publish messages, or access multiple databases.

## 2. Where Does the Transaction Boundary Lie?

### 2.1. The Unit of Work of a Chunk

For a chunk-oriented step with a commit interval of 100, the conceptual flow is typically as follows:

1. The step opens a transaction via the configured `PlatformTransactionManager`.
2. `ItemReader` retrieves the items for the chunk; `ItemProcessor` processes or filters each item.
3. `ItemWriter` writes the resulting set of the chunk.
4. Eligible `ItemStream` components update checkpoint state, and Spring Batch updates chunk-related metadata.
5. If all required work inside the transaction succeeds, Spring Batch commits; if an error requires rollback, the transaction rolls back and subsequent handling depends on the error policy.

```mermaid
flowchart TB
    A["Begin chunk transaction"] --> B["read() multiple items"]
    B --> C["process() each item"]
    C --> D["write() chunk results"]
    D --> E["Update appropriate state / checkpoint"]
    E --> F{"Succeeded?"}
    F -- "Yes" --> G["COMMIT chunk"]
    F -- "No" --> H["ROLLBACK chunk"]
    G --> I["Next chunk"]
    H --> J["Retry / skip / fail per configuration"]
```

This is the **logical model** of a successful chunk. When fault tolerance is enabled, Spring Batch can re-run operations, isolate error handling, and control rollbacks according to configuration. Calling `read()` inside a transaction also does **not** guarantee that the read operation can be undone for every type of reader.

### 2.2. Chunk Transactions Differ from Job Transactions

Suppose a step processes 1,000 items and is configured with `chunk(100, transactionManager)`, with no items filtered or skipped:

| Unit | Scope | Has its own transaction? |
| --- | --- | --- |
| Job | Coordinates steps from start to finish | No default single DB transaction spanning the entire job |
| Step | Executes a set of chunks and persists progress | No default single transaction spanning all chunks |
| Chunk 1 | Items 1–100 | Yes: transaction T1 |
| Chunk 2 | Items 101–200 | Yes: transaction T2 |
| … | … | … |
| Chunk 10 | Items 901–1,000 | Yes: transaction T10 |

If T1–T4 have committed and T5 rolls back causing the step to fail, the results of T1–T4 **are not automatically undone**. That is the normal design behavior of batch processing. On restart, the system must resume correctly based on committed data and persisted state.

A transaction can contain multiple SQL statements and affect multiple tables **within the same transactional resource**. However, you should not infer that “every call inside read/process/write belongs to a single ACID transaction” if they use independent resources.

### 2.3. Why Commit by Chunk?

Setting the commit interval too small generally increases the number of commits and overhead; setting it too large can prolong lock retention, increase the amount of data to roll back, and raise memory pressure.

Example with 1 million items:

| Chunk size | Approximate number of chunks | Main trade-off |
| ---: | ---: | --- |
| 20 | 50,000 | Short transactions, but commit/metadata overhead can be high |
| 200 | 5,000 | Balanced depending on workload |
| 2,000 | 500 | Fewer commits, but longer transactions and more expensive rollbacks |

These numbers assume no filtering, skipping, or dynamic chunk size changes. **There is no fixed optimal chunk size**: it must be measured against actual data, DB, queries, and concurrency level.

## 3. What Actually Gets Committed/Rolled Back?

The most important question is not “does the writer run inside a chunk?”, but **“does the resource used by the writer participate in the transaction opened by the step?”**

### 3.1. Same Relational Database and Transaction Manager

With a JDBC writer using the same `DataSource`/transaction manager matching the step, SQL writes within the transaction can be committed or rolled back together.

Example: a chunk updates 100 records in a single database:

- 99 updates succeed; the 100th fails, and the error is neither skipped nor retried successfully.
- When the transaction rolls back, the previous 99 updates are also rolled back **if they truly participate in the same transaction**.
- Previously committed chunks remain in the DB.

This is the ideal case for leveraging DB transaction atomicity. If the reader also reads from that DB, re-reading data and managing cursor/checkpoint state still need separate consideration.

### 3.2. Multiple DBs or Mismatched Transaction Managers

A chunk uses `DataSourceTransactionManager` for DB A, while the processor or writer uses a DB B connection not enlisted in transaction A. When T1 rolls back, operations committed separately on DB B **do not necessarily roll back**.

Similarly, `@Transactional(propagation = REQUIRES_NEW)` on a sub-service can open an independent transaction that commits before the outer chunk transaction. If the chunk rolls back afterward, the committed inner transaction remains. `REQUIRES_NEW` is not a “safer” approach for every writer; it changes the commit boundary.

Distributed transactions (e.g., XA/JTA) can coordinate multiple compatible resources, but they significantly increase complexity, infrastructure requirements, and operational overhead. In many pipelines, idempotent design and a transactional outbox are simpler than forcing all systems into a single distributed transaction.

### 3.3. Files, APIs, Messages, and Side Effects Outside the DB Transaction

| Operation | When DB transaction rolls back | Additional design needed |
| --- | --- | --- |
| `JdbcBatchItemWriter` using the same DB transaction | SQL changes within the transaction can roll back | Ensure the same connection source and matching manager are used |
| Direct file writing | Written bytes do not disappear automatically | Write to a temporary file, verify and publish upon completion; cleanup mechanism |
| Calling an HTTP API | Successful requests are not reversed by DB rollback | Idempotency key, controlled retries, reconciliation |
| Sending email/SMS | May have already been sent externally | Queue/outbox, deduplication lock |
| Publishing messages independently | Messages may have already been sent despite DB rollback | Outbox, broker transactions if appropriate, consumer-side deduplication |
| Updating external cache | Cache may reflect uncommitted data | Update after commit or controlled invalidation |

**Example:** A processor calls a billing API, then the writer inserts a report into the DB. The API has already charged the customer, but the writer fails and the DB transaction rolls back. Restarting the chunk may call the API again. This issue cannot be solved merely by increasing retries; it requires business-level idempotency keys, separation of side effects, and a reconciliation mechanism.

## 4. Example Configuration of a Local Chunk in Spring Batch 5.x

The following code illustrates how to define a transaction boundary. The `Order`, `OrderRow` interfaces/types and the reader/processor/writer beans are business components to be implemented separately. The configuration assumes the writer uses a transactional resource compatible with `orderTransactionManager`.

```java
@Configuration
public class OrderBatchStepConfig {

    @Bean
    public Step importOrdersStep(
            JobRepository jobRepository,
            @Qualifier("orderTransactionManager")
            PlatformTransactionManager orderTransactionManager,
            ItemReader<Order> orderReader,
            ItemProcessor<Order, OrderRow> orderProcessor,
            ItemWriter<OrderRow> orderWriter) {

        return new StepBuilder("importOrdersStep", jobRepository)
                .<Order, OrderRow>chunk(200, orderTransactionManager)
                .reader(orderReader)
                .processor(orderProcessor)
                .writer(orderWriter)
                .build();
    }
}
```

In Spring Batch 5.x, `chunk(200, orderTransactionManager)` specifies the transaction manager used for the chunk. This example **does not** enable multiple threads yet; by default, a chunk-oriented step runs chunks sequentially.

If you need to manage transaction timing, you can attach an appropriate `TransactionAttribute`:

```java
DefaultTransactionAttribute txAttribute = new DefaultTransactionAttribute();
txAttribute.setPropagationBehavior(TransactionDefinition.PROPAGATION_REQUIRED);
txAttribute.setIsolationLevel(TransactionDefinition.ISOLATION_DEFAULT);
txAttribute.setTimeout(120); // seconds; illustrative value

Step step = new StepBuilder("importOrdersStep", jobRepository)
        .<Order, OrderRow>chunk(200, orderTransactionManager)
        .reader(orderReader)
        .processor(orderProcessor)
        .writer(orderWriter)
        .transactionAttribute(txAttribute)
        .build();
```

**Understanding the parameters:**

- `PROPAGATION_REQUIRED`: joins an existing transaction or opens a new one if none exists. When calling a service annotated with `@Transactional`, the service's propagation may alter the transaction scope; you must inspect the entire call chain.
- `ISOLATION_DEFAULT`: uses the DB's default isolation level. The appropriate level depends on consistency requirements, concurrent reads, and locking/deadlock behavior.
- `timeout = 120`: limits transaction duration if supported by the transaction manager/resource. It does not mean every SQL query or HTTP call will automatically abort at exactly 120 seconds; timeouts must also be configured on the relevant clients.
- `chunk(200, …)`: sets the number of items read per chunk according to chunk processing policy, **not** the number of concurrent transactions.

You should not wrap the entire `JobLauncher.run(...)` call in a long-running application transaction to “guarantee job-wide atomicity”. Doing so can hold locks for a long time, defeat the purpose of chunk-based commits, and complicate restarts.

## 5. How Do Rollback, Retry, Skip, and Restart Work?

### 5.1. Without Fault Tolerance Configured

Suppose chunk 1 successfully writes 200 items, and chunk 2 processes another 200 items, but the writer encounters an error:

```text
Chunk 1: BEGIN -> read/process/write(200) -> COMMIT
Chunk 2: BEGIN -> read/process/write(200) -> ERROR -> ROLLBACK
Step: FAILED (if the error is not handled further)
```

After the step becomes FAILED, the 200 items from chunk 1 may still reside in the target database. Items in chunk 2 may be reprocessed on restart, depending on the reader and checkpoint mechanism. “Exactly-once” semantics for every side effect **do not emerge automatically** from chunk transactions.

### 5.2. Retry Re-attempts Operations; Rollback Undoes Resources

Spring Batch supports fault-tolerant chunk steps. For example, retrying only transient data access errors:

```java
return new StepBuilder("importOrdersStep", jobRepository)
        .<Order, OrderRow>chunk(200, orderTransactionManager)
        .reader(orderReader)
        .processor(orderProcessor)
        .writer(orderWriter)
        .faultTolerant()
        .retry(TransientDataAccessException.class)
        .retryLimit(3)
        .build();
```

`TransientDataAccessException` is a family of exceptions in Spring DataAccess. Choosing which exception types to retry must match the driver and actual root causes. A retry limit prevents infinite loops when the DB is down or data consistently violates constraints.

In error-handling branches, Spring Batch may roll back and retry items/chunks according to fault-tolerant step rules. Therefore, processors and writers must tolerate **the same logic being invoked multiple times**. Retry does not promise zero duplicate side effects when systems exist outside the transaction.

### 5.3. Skip Does Not Mean Skipping Rollback

If the business logic allows dropping invalid records, a skip policy with appropriate exceptions can be used. However, when the writer fails, the framework may need to roll back and reprocess to isolate the faulty item; skipping does not mean the rest of the initial chunk is always committed as-is.

For financial or integrity-critical data, you must explicitly decide **which errors may be skipped** and how to persist invalid inputs for auditing. Never skip every `Exception` just so the job finishes with `COMPLETED` status.

### 5.4. Restart Requires Both Checkpoint and Idempotency

Spring Batch stores `JobExecution`, `StepExecution`, and `ExecutionContext` via `JobRepository`. For a reader implementing `ItemStream`, read state can be persisted at appropriate checkpoints to allow resuming after failure.

However, two things must be separated:

1. **Accurate checkpoint:** saved state reflects the data source and what was actually committed. Readers using cursors, paginated queries, or mutable variables must satisfy the restart contract.
2. **Safe repeated writes:** if an item is re-executed, a unique key, controlled UPSERT, or idempotency key must prevent business outcomes from being duplicated.

If the metadata repository and business data reside in **two independent transaction systems**, do not assume checkpoint updates and business commits are strictly atomic. You must test crash scenarios right around commit time, especially with sources/targets that have external side effects.

## 6. Transaction Boundaries When Running Multiple Chunks Concurrently

### 6.1. Multi-threaded Step in the Same JVM

When adding a `TaskExecutor`, a step can process multiple chunks across multiple worker threads. **Each chunk still has its own transaction**; there is no single shared transaction across all workers.

```mermaid
flowchart TB
    S["One StepExecution / TaskExecutor"] --> A["Worker A: Chunk A"]
    S --> B["Worker B: Chunk B"]
    S --> C["Worker C: Chunk C"]
    A --> TA["Tx A: BEGIN → COMMIT"]
    B --> TB["Tx B: BEGIN → ROLLBACK"]
    C --> TC["Tx C: BEGIN → COMMIT"]
    TA --> R["Target DB: independent commits"]
    TB --> R
    TC --> R
```

Practical example:

| Time | Worker A | Worker B | Worker C |
| --- | --- | --- | --- |
| t1 | T_A begins | T_B begins | T_C begins |
| t2 | Writes, not yet committed | Hits deadlock | Finishes writing, commits |
| t3 | Commits | Rolls back, retries, or fails | Already completed |

You cannot rely on the order “chunk A before B before C” to deduce commit order. If B fails, A and C, which have already committed, usually **retain their results**.

You must distinguish **chunk-level concurrency** from **thread safety**:

- `TaskExecutor` does not automatically make `ItemReader`, `ItemProcessor`, `ItemWriter`, or `ItemStream` thread-safe.
- A shared reader with a mutable cursor/counter can miss or duplicate reads even if the writer rolls back properly.
- `@StepScope` does not guarantee each worker thread gets an independent reader instance; the scope is managed per step context.
- Concurrency increases the number of open transactions, DB connections consumed, and the likelihood of deadlocks/lock contention.

If independent transactions and checkpoints per ID range/file are required, local partitioning typically offers more controllable state boundaries than a multi-threaded step sharing a single reader.

### 6.2. Parallel Steps and Partitioning

**Parallel steps:** Two independent steps run in parallel; each step manages its own chunks/transactions. Step A's success is not automatically rolled back just because Step B fails. If they update the same tables, locking, race conditions, and write ordering must be considered.

**Local partitioning:** The manager step splits data into partitions. Each partition has its own `StepExecution` and usually its own `ExecutionContext`; worker steps run chunks in their own transactions. This creates clearer data boundaries when partitioning by ID range, time, or file, though partition commits remain independent with no job-wide shared transaction.

**Remote partitioning/remote chunking:** When workers run in separate processes, a worker's transaction typically covers only resources local to that worker. Passing messages through middleware does not automatically turn the manager's and workers' DB transactions into a distributed transaction. System-level delivery semantics, idempotency, retries, acknowledgements, and recovery must be designed explicitly.

## 7. Bottlenecks, Contention, and Isolation

Increasing workers or chunk size can improve throughput for I/O-bound workloads, but it can also lengthen transactions and increase contention.

| Issue | Symptoms | Mitigation |
| --- | --- | --- |
| Transaction holds locks too long | Increased lock wait, reduced throughput | Reduce chunk size, optimize SQL/indexes, limit slow operations inside transactions |
| Deadlocks between workers | Deadlock exceptions, rising rollbacks/retries | Write to tables/rows in consistent order, separate lock ranges, reduce concurrency |
| Connection pool exhaustion | Waiting for connections, timeouts | Review concurrent worker count, pool size, and other queries/jobs sharing the DB |
| Isolation too strict | Read/write blocking, high contention | Evaluate consistency requirements, test an appropriate isolation level and check for anomalies |
| Isolation too weak | Non-repeatable reads/phantoms depending on DB | Stabilize input set, use proper query predicates and business locks |
| Slow API calls inside transaction | Transaction stays open long despite little DB work | Move external calls outside the transaction or use an outbox, configure client timeouts |
| Writing the same business key | Unique violations, mutual overwrites | Partition by key, use unique constraints and deterministic upsert policies |

### Isolation and a Stable Input Set

The DB isolation level determines how concurrent changes are visible; identical isolation level names do not guarantee identical implementations across all DBs.

For example, a step reads the `orders` table page by page and then updates row statuses. If the paged query uses an offset while simultaneously filtering out “processed” rows, the result set can shift, causing missed reads. This is a **query and data-source design bug**, not something solvable by the transaction manager alone.

Ways to mitigate this include using a fixed snapshot/input for the run, stable sort keys, partitioning by ID, or keyset pagination. These must be verified against the specific reader and DB behavior.

### Choosing Timeouts Based on Operational Targets

Transaction timeout should be long enough for a chunk to finish under normal conditions, yet bounded when stuck. Measure p95/p99 chunk latency, monitor abnormally long transactions, and define alerts. A timeout that is too low increases rollbacks/retries; one that is too high holds locks longer during incidents.

## 8. Business Scenario: Daily Revenue Aggregation

**Requirement:** There are 3 million source transaction rows; the batch produces `daily_revenue` keyed by `(business_date, merchant_id)`. It can scale up to 4 workers. When the job is interrupted, the system must restart and the final output must match the source dataset.

### Unsafe Design

- The reader fetches pages from a dataset being modified while the job runs, without a stable ordering.
- The processor calls an external API to update reward points without passing an idempotency key.
- The writer inserts into the report table without a unique constraint.
- Running 4 workers; if a chunk rolls back after the API has returned success, a restart may call the API again.

In this scenario, chunk DB transactions may function properly, yet the overall system state becomes **inconsistent**.

### Verifiable Design

1. Lock down the input scope for `business_date`, ensuring pagination or partitioning does not skip rows if the source table changes.
2. Use a unique business key for the report so rewriting the same input does not generate unexpected extra records. When aggregating totals by group, avoid repeatedly executing `current_total = current_total + amount` without deduplication protection.
3. Let work commit together in the DB within the chunk transaction where appropriate. If API calls or events are needed, write an **outbox record** in the same DB transaction and let another process dispatch it idempotently.
4. Run a 1-worker baseline; verify correctness and restart behavior after fault injection. Then test 2 and 4 workers once reader/writer thread safety is validated or each partition has independent state.
5. Reconcile the key set, total amounts, API/message call counts, rollback rate, transaction duration, deadlocks, and job runtime.

**Fault injection scenario:** Cause worker B to hit a DB timeout before commit while A and C have already committed. Restart the same valid `JobInstance`, then check every business key and sum in `daily_revenue`. The correct result must have **no missing records, no duplicates, and no double counting**, regardless of chunk commit order.

## 9. Choosing a Transaction Model by Architecture

| Scenario | Suitable boundary | Notes |
| --- | --- | --- |
| JDBC read/write single DB, independent items | DB transaction per chunk | Leverages commit/rollback on the same resource; still verify checkpoints |
| Same DB, increasing throughput via multiple threads | Separate transaction per concurrent chunk | Thread-safe reader/writer, connection limits, deadlock avoidance |
| Each ID group/file can be processed independently | Chunk transaction per partition | Separate `StepExecution` and state simplify restart control |
| Multiple independent business branches | Parallel steps, chunk transaction per step | No whole-job rollback |
| DB + HTTP/event calls | DB chunk transaction + outbox/idempotency | APIs/events do not automatically roll back with the DB |
| Multiple DBs requiring strict atomicity | Consider JTA/XA **only if truly needed and supported** | High operational and recovery cost |
| Workers distributed across machines | Worker-local transactions + delivery/retry/idempotency | No built-in distributed ACID by default |

Do not choose an architecture solely from a flow diagram. Start from the requirements: **what must commit together, what can be re-executed, and how much committed partial data is acceptable when a job fails?** These answers determine the right transaction boundary.

## 10. Testing and Operational Observability Checklist

Before increasing concurrency or changing the commit interval, prepare the following verification evidence:

| Verification area | Verifiable criteria |
| --- | --- |
| Commit/rollback | Does an SQL error at the end of a chunk roll back earlier SQL statements in the same transaction? |
| Retry | Are transient errors retried up to the configured limit? Can processor/writer tolerate repeated invocations? |
| Restart | After a crash right near commit time, does rerunning cause missing/duplicate data or repeated side effects? |
| Checkpoint | Do `ExecutionContext` and reader state reflect committed data? |
| Thread safety | With multiple workers, do read/write ordering and shared state cause race conditions? |
| Pool and locks | What are the levels of active connections, connection waits, lock waits, and deadlocks? |
| Performance | How do throughput, p95/p99 chunk duration, and commit/rollback counts change? |
| Business correctness | Do counts, checksums, or business key sets match expected data? |
| Operability | Are there job/step/chunk logs, error alerts, retry thresholds, and recovery runbooks? |

**Small experiment:** Use 10,000 items with a chunk size of 100 on a test DB. Have the writer deliberately throw an exception on the fifth chunk after executing several SQL statements but before commit. Verify that only data from the four committed chunks appears in the DB. Then test retry/restart with an idempotent writer and measure differences when scaling workers from 1 to 4. With concurrency enabled, do not assume the “fifth chunk” by ID is the fifth transaction to fail, as completion order may differ.

When analyzing metrics, `commitCount`/`rollbackCount` in `StepExecution` indicate progress and transaction failures, **and do not replace** reconciling actual results in the DB or target systems.

## 11. Common Misconceptions

**“A job succeeds or fails as a single transaction.”** False in typical chunk-oriented processing. Committed chunks retain their data even if a later chunk causes the step to fail.

**“The processor runs inside a chunk, so everything it does rolls back.”** Not true for APIs, files, emails, or services that open their own independent transactions.

**“Retry will fix duplicate data.”** Retry helps overcome transient errors; if operations are not idempotent, retries can produce duplicate records or side effects.

**“A step running four threads has one transaction processing four chunks.”** Each chunk executes within its own transaction boundary. Other chunks may commit while one chunk rolls back.

**“Larger chunk sizes are always faster.”** Not necessarily. Lock retention, contention, memory usage, and rollback cost can degrade throughput.

**“Adding partitioning guarantees job-wide atomicity.”** Partitioning separates workloads and state; commits for each chunk in each partition remain independent.

## 12. Self-Check Questions

1. A step has 12 chunks; 7 chunks have committed and the 8th chunk fails, causing the step to become FAILED. Are the first seven chunks automatically rolled back? Why?
2. Why can calling a REST API inside a processor cause a business operation to execute twice even when the DB writer uses the same transaction manager as the step?
3. When running a multi-threaded step, what ensures previously committed chunks remain unaffected by another chunk's rollback? What risks remain?
4. If reading data via paginated queries on a concurrently updated table, does merely raising the isolation level always prevent skipped rows?
5. A system needs to write to a DB and emit events to consumers. Where would you place the chunk transaction boundary and how would you handle delivery/retries?

**Hint for question 2:** APIs typically lie outside the chunk's DB transaction. If the API succeeds but the DB writer rolls back, retrying the chunk can issue a second API call. Design idempotency or a transactional outbox according to business requirements.

## 13. Key Takeaways

- A **chunk transaction** is the commit/rollback unit of a chunk-oriented step; a typical job and step contain many independent transactions.
- The transaction manager coordinates only the resources that actually participate in that transaction. Do not equate “code running in a chunk” with “all side effects roll back”.
- Retry, skip, and restart require accurate readers/checkpoints and safe writers/idempotency, especially when APIs, files, or multiple DBs are involved.
- When scaling via multi-threaded steps, parallel steps, or partitioning, transaction boundaries do not merge automatically; the number of concurrent transactions and risk of contention increase.
- Measure transaction duration, locks, connections, rollbacks, and throughput **alongside data correctness** before changing chunk size or worker count.
