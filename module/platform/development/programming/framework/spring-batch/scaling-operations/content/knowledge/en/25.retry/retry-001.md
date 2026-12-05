# Retrying Transient Errors in a Spring Batch Worker

When Spring Batch processes millions of records using a **multi-threaded step**, **partitioning**, or distributed workers, flaky network errors, database deadlocks, and overloaded external services can occur even when the input data is completely valid. **Retry** allows a worker to re-attempt an operation *that is likely to succeed on a subsequent try* without restarting the entire job from the beginning.

Effective retry requires answering four questions simultaneously: **Which errors are recoverable? At what scope should retries occur? How many attempts at most, and how long to wait? How do we ensure retries do not produce duplicate side effects?** These questions are especially important for `SPRING_BATCH_SCALING_OPERATIONS`, because multiple workers retrying simultaneously can turn a transient error into a bottleneck or a system-wide overload incident.

## 1. When Is a Worker Error Worth Retrying?

A **transient** error is one that is likely to resolve itself when environmental conditions change, while the input and processing logic remain correct. Retry is a conditional decision, not a fix for every exception.

| Situation in Worker | Characteristics | Typically Appropriate Action |
| --- | --- | --- |
| Deadlock or lock timeout when writing to the database | Contention between transactions may disappear | Bounded retry with backoff; inspect lock hold duration |
| Brief connection drop, network timeout | Recoverable, but **uncertain whether the server processed the request** | Retry if the operation is idempotent or the result can be verified |
| HTTP `429 Too Many Requests` | Depends on quota or service load | Honor `Retry-After` when present; reduce concurrency, rate-limit requests |
| HTTP `503 Service Unavailable` | Service temporarily unavailable | Backoff, optionally apply a circuit breaker at the integration layer |
| HTTP `400`, malformed schema, validation error | Input is invalid and retrying does not change the data | Do not retry; handle invalid data or fail/skip per business rules |
| Programming bug, misconfiguration, rejected credentials | Error is persistent until fixed | Fail fast, alert; do not mask with retries |
| Insufficient storage space, exhausted fixed quota | Continuous retries are generally ineffective | Fail or pause for intervention; do not increase retry frequency |

Do not classify mechanically based on exception names: the same `SocketTimeoutException` can occur **before** the request reaches the server or **after** the server has already processed it. For operations that write to an external system, you must account for this *indeterminate* outcome.

## 2. Where Does Retry Live in the Batch Scaling Model?

With partitioning, the **manager step** divides the scope of work; each **worker step** executes chunks or tasklets within its partition. Typically, retrying read/process/write errors is configured on the worker, where Spring Batch manages errors and chunk transactions.

```mermaid
flowchart TD
    M[Manager step] --> P[Partitioner splits data]
    P --> H[PartitionHandler distributes work]
    H --> W1[Worker partition A]
    H --> W2[Worker partition B]
    W1 --> C[Chunk transaction]
    C --> R{Is the error retryable?}
    R -- No --> F[Fail or skip per policy]
    R -- Yes --> L{Attempts remaining?}
    L -- Yes --> B[Rollback if needed, backoff]
    B --> C
    L -- Exhausted --> F
    R -- Success --> K[Commit chunk]
```

The diagram illustrates the processing logic; details of rollback, re-read, and state recovery depend on the reader, writer, exception type, and transaction. In a chunk-oriented step, Spring Batch provides **fault tolerance** mechanisms to decide retry/skip. You should not wrap the entire `workerStep.execute(...)` in an unbounded `while` loop yourself, as that bypasses checkpoint information and standard orchestration mechanisms.

### Distinguishing Three Recovery Scopes

| Mechanism | Scope | When to Apply? |
| --- | --- | --- |
| **Retry at item/chunk** | An error while reading, processing, or writing in a worker chunk; Spring Batch manages retry state | Transient error during a single worker step execution |
| **Restart a worker/partition** | Resume or re-run unfinished work based on `StepExecution` and `ExecutionContext` | Worker fails after exhausting retries or the process is stopped |
| **Restart job** | Re-launch the same `JobInstance` using metadata in `JobRepository` | Job fails and unfinished steps/partitions need recovery |

**Retry is not restart:** retry occurs while the worker is still running; restart uses persisted execution metadata after a worker/job fails or is interrupted. A normal retry count is not a global budget spanning across all restarts; you need an additional mechanism to persist the cumulative total if business rules require such a limit.

## 3. Configuring Retry on a Chunk-Oriented Worker Step

The example below uses the **Spring Batch 5.x** Java configuration API, where a worker reads orders, processes them, and writes results. We only retry the transient data access exception family provided by Spring Data Access, with a maximum of three attempts.

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.retry.backoff.BackOffPolicy;
import org.springframework.retry.backoff.ExponentialBackOffPolicy;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class WorkerRetryConfiguration {

    @Bean
    public BackOffPolicy workerBackOffPolicy() {
        ExponentialBackOffPolicy policy = new ExponentialBackOffPolicy();
        policy.setInitialInterval(200L); // 200 ms
        policy.setMultiplier(2.0);
        policy.setMaxInterval(2000L);     // Cap at 2 seconds
        return policy;
    }

    @Bean
    public Step workerStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ItemReader<Order> reader,
            ItemProcessor<Order, ProcessedOrder> processor,
            ItemWriter<ProcessedOrder> writer,
            BackOffPolicy workerBackOffPolicy) {

        return new StepBuilder("workerStep", jobRepository)
                .<Order, ProcessedOrder>chunk(100, transactionManager)
                .reader(reader)
                .processor(processor)
                .writer(writer)
                .faultTolerant()
                .retry(TransientDataAccessException.class)
                .retryLimit(3)
                .backOffPolicy(workerBackOffPolicy)
                .build();
    }
}
```

`Order` and `ProcessedOrder` are application data types; the reader/processor/writer are configured as beans elsewhere in the application. This is an example of building a worker step, not the complete manager/partitioning configuration. Configuring `BackOffPolicy` requires a Spring Retry library compatible with the Spring Batch version in use.

Configuration breakdown:

- `.faultTolerant()` enables fault-handling policies for the chunk.
- `.retry(TransientDataAccessException.class)` allows retrying exceptions belonging to this family, such as lock/deadlock errors that the data access layer translates into transient exceptions.
- `.retryLimit(3)` caps attempts at **at most three tries including the initial attempt**, meaning up to two retries for an eligible error instance.
- `.backOffPolicy(...)` spaces out wait intervals between attempts; in this example, the delay grows exponentially up to a 2-second cap.

Do not automatically retry every `Exception` or `RuntimeException` in production. Doing so can pointlessly repeat invalid data, prolong failures, and add load. If the database/driver throws an exception not yet translated into the `TransientDataAccessException` hierarchy, inspect the actual exception and choose the appropriate policy.

### What Happens When the Writer Fails?

Suppose a chunk contains 100 records. The writer writes part of it and then encounters a deadlock:

1. The chunk's transaction fails and **rolls back the changes belonging to that transaction**.
2. If the exception is classified as retryable and attempts remain, Spring Batch applies the retry/backoff policy and re-attempts processing in the chunk context.
3. Read, process, or write operations may be invoked again. In particular, the writer may see items from the chunk again; you must not assume the writer is only called once per item.
4. If a subsequent attempt succeeds, the chunk can commit; if retries are exhausted, the step fails unless a matching skip policy is configured and skip limit remains.

If the writer writes over HTTP, sends emails, writes to a non-transactional file, or emits messages to another system, rolling back the database transaction **does not undo** those side effects. Therefore, retry **must be paired with idempotency design or clear transaction boundaries**.

## 4. Retry, Skip, and Rollback Are Not Interchangeable

| Mechanism | Purpose | Example |
| --- | --- | --- |
| Retry | Wait for a recoverable incident and try again | Deadlock, temporary timeout |
| Skip | Bypass a business-permitted faulty item and continue processing | Malformed CSV row logged for reconciliation |
| Rollback | Discard uncommitted changes in a transaction | Chunk database write failure |
| Restart | Recover a job/step after it has failed or stopped | Partition A completed, partition B failed |

The exact order of handling depends on the error type and Spring Batch configuration, but a core principle is: **permanent data errors should not be retried multiple times, transient infrastructure errors should not be silently skipped**, and rollback should be defined by real transaction boundaries. For example, if business rules allow skipping invalid input rows:

```java
// Additional snippet in the worker step's faultTolerant() configuration chain:
.skip(org.springframework.batch.item.validator.ValidationException.class)
.skipLimit(10)
```

Do not use `skipLimit` as a threshold to skip mass deadlocks. If the database is failing, continuing to skip items can produce incomplete output while the job still appears to complete. Nor should you default to `noRollback(...)` on data write exceptions to preserve a failing transaction; depending on the transaction manager, certain exceptions force the transaction to roll back.

## 5. Worker Responsibilities When Handling Retries

### 5.1. Designing Idempotent Write Operations

An **idempotent** writer produces the same resulting state when receiving a request that was already successfully applied. This is a critical principle because the system may not know whether the previous call committed at the destination.

Common implementation approaches:

- Use a unique key on output records and an `UPSERT`/`MERGE` mechanism appropriate for the database engine, such as a business key `(order_id, processing_version)`.
- Send a stable **idempotency key** derived from business data to external APIs if the API supports it; the key must not change between retries.
- For messages/events, use an outbox, deduplication, or design an idempotent consumer when required.
- Avoid `balance = balance + amount` on the same transaction that may be resent unless there is a unique transaction ID to prevent double application.

PostgreSQL illustration example:

```sql
INSERT INTO order_summary (order_id, total_amount)
VALUES (:orderId, :totalAmount)
ON CONFLICT (order_id)
DO UPDATE SET total_amount = EXCLUDED.total_amount;
```

The statement above is suitable when the stored result is simply the final value for each `order_id`. It does not automatically protect all other side effects (such as sending notifications or mutating balances). For workflows creating immutable history records, design the business key and write rules accordingly.

### 5.2. Do Not Share Mutable State Across Workers

In a **multi-threaded step** or **local partitioning**, workers may run together in a single JVM. A reader holding a cursor, a writer holding a buffer, custom retry counters, or stateful clients must not be arbitrarily shared across multiple threads.

- Use `@StepScope` when a reader/writer needs to receive its own parameters from each partition's `stepExecutionContext`.
- Keep singleton beans free of mutable state or ensure verified thread safety.
- Do not store retry counts in a `static` variable or a shared worker variable to infer per-item state; use supported retry policy/context mechanisms.
- In remote partitioning, each worker has its own process lifecycle; partition info and checkpoints must reside in recoverable storage, not in the manager's RAM.

Example of a worker receiving a data range generated by a `Partitioner`:

```java
@Bean
@StepScope
public ItemReader<Order> orderReader(
        @Value("#{stepExecutionContext['fromId']}") Long fromId,
        @Value("#{stepExecutionContext['toId']}") Long toId) {
    // Create a dedicated reader for range [fromId, toId].
    // Configure query, resources, and checkpoint mechanism here.
    return createOrderReader(fromId, toId);
}
```

This snippet illustrates using `@StepScope`; `createOrderReader(...)` is an application method you must implement yourself. It shows how retry and partitioning coordinate via `ExecutionContext`, without turning the `Partitioner` into the place that executes retries.

### 5.3. Coordinating Timeouts, Backoff, and Resource Limits

If 20 workers call an API simultaneously and all receive HTTP 503, immediate retries can trigger a **retry storm**: failed requests return all at once, keeping the service congested.

Preventive measures:

1. Cap `retryLimit`; set appropriate `connect timeout` and `read timeout` on HTTP/JDBC clients so a single attempt does not hang indefinitely.
2. Use **exponential backoff** and consider **jitter** (random variation in wait time) so workers do not wake up and send requests simultaneously. `ExponentialBackOffPolicy` in the example only configures increasing intervals; if jitter is needed, choose an implementation policy that supports it or build a suitable policy.
3. Honor `Retry-After` if provided by the service; write an integration layer/policy that reads the header and adjusts wait times rather than assuming a fixed exponential configuration handles this automatically.
4. Reduce concurrency at the `PartitionHandler`/`TaskExecutor` or remote worker coordinator when the database/API is saturated; the number of partitions can exceed the number of concurrently active workers.
5. Check limits of the JDBC connection pool, DB locks, thread pool, HTTP connection pool, queue capacity, and overall system-wide rate limits.

For example, 8 workers with up to 3 attempts per request can generate up to 24 calls from that group of work if every attempt fails. The total does not grow unboundedly, but if hundreds of chunks fail around the same time, the burst of requests hitting the service is still massive. Reducing concurrency and spreading out retry schedules is often more important than increasing `retryLimit`.

## 6. Retry and Restart with Multiple Partitions

Suppose a job has three partitions:

```text
partition-000 [1..1000]     COMPLETED
partition-001 [1001..2000]  FAILED after exhausting retries
partition-002 [2001..3000]  COMPLETED
```

When restarting **the same `JobInstance`**, Spring Batch uses the status of `StepExecution` records in `JobRepository` to decide which partitions need re-processing according to the restart policy. Completed partitions usually do not need to run again; the failed partition can be re-executed from an appropriate checkpoint. However, exact behavior depends on step configuration, stability of partition names, and reader/writer state.

Conditions to guarantee:

- **Stable partition boundaries:** identical names and identical data ranges across restarts; if source data changes, use a snapshot or a mechanism to identify the target record set.
- **Persistent metadata:** `JobRepository` stores execution state; `ExecutionContext` should only hold necessary serializable information. An in-JVM cache cannot replace a persistent checkpoint.
- **Duplicate-resistant output:** a chunk may be invoked again after rollback, restart, or when a remote call outcome is ambiguous. Use idempotent keys and destination state reconciliation.
- **Remote workers can lose connectivity:** the manager might not distinguish whether a worker finished writing or died before reporting results; the distribution protocol and write operations must tolerate re-dispatching work.
- **Retry and restart have separate budgets:** if business rules require at most five API calls across all runs, persist that budget at the business layer rather than relying solely on `.retryLimit(5)`.

With remote partitioning or remote chunking, errors can occur in the **messaging transport** rather than in the item processor/writer. Retries in messaging middleware can redeliver messages independently of Spring Batch chunk retries; examine the messaging system's ack, redelivery, and idempotency policies. Do not stack uncontrolled retries across every layer.

## 7. Observing and Measuring Retry Impact

To tell whether retry is saving the job or masking a bottleneck, monitor at least:

| Signal | Interpretation |
| --- | --- |
| `retry attempts` by exception and worker | Where errors happen, whether they spike simultaneously |
| `successful after retry` | How many operations retry actually rescued |
| `retry exhausted` | Number of operations that ran out of attempts and failed the step |
| Total and average `backoff time` | How much of job duration is spent waiting |
| `chunk commit/rollback counts` | Transaction failure rate and retry overhead |
| Throughput, p95/p99 latency per partition | Partitions slowed by load, contention, or data skew |
| Connection pool wait, DB deadlocks, HTTP 429/503 | Actual bottlenecks in external systems |

Spring Batch provides `StepExecution` and `JobRepository` to inspect step status and aggregate counters like `commitCount`/`rollbackCount`, reads/writes, and skips. **Detailed retry attempt counters by root cause do not automatically appear in full from these counters alone**; you can add a `RetryListener`, structured logging, or client-layer metrics for proper measurement.

Attach `jobExecutionId`, `stepExecutionId`, partition name, record ID/business key (with sensitive data masked), exception type, attempt number, and backoff duration to logs. For remote workers, include a correlation ID to trace the same unit of work across the manager, message broker, and worker.

## 8. Practical Testing Scenarios

Do not merely assert that `.retryLimit(3)` exists in configuration. Meaningful tests include:

| Scenario | Expected Outcome |
| --- | --- |
| Writer throws transient error on first attempt, succeeds on second | Worker completes; attempt count matches limit; data is written effectively once |
| Writer throws transient error continuously past limit | Worker/step fails cleanly; no unintended partial commits |
| Item has invalid validation data | No pointless retries; fails or skips according to defined policy |
| Worker crashes after external system received request but before ack | On re-run, idempotency key prevents duplicate side effects |
| Multiple workers hit 429/503 simultaneously | Request throttling and backoff engage; connection pool or downstream does not saturate |
| Second partition fails, other two partitions completed | Restarting the same `JobInstance` processes only what is needed; final output has no gaps or duplicates |

When testing database errors, ensure the simulated failure occurs within the same transaction so rollback is accurately observed. For non-transactional APIs, proactively simulate timeouts **after** the server has successfully processed the request to test idempotency; this case is easily missed when only mocking failures before sending the request.

## 9. Quick Decision Checklist

Before enabling retry on a worker, ask in order:

1. **Transient or permanent?** If the error cannot self-recover, fail or skip per business rules.
2. **Is retrying safe?** If the operation has side effects, design idempotency/transactions first.
3. **At which layer to retry?** For items/chunks, use worker step fault tolerance; for messages/APIs, coordinate client/middleware policies to avoid multi-layer retry amplification.
4. **Limits and wait times?** Choose attempt counts, timeouts, exponential backoff, and jitter based on SLAs and capacity.
5. **What happens when attempts are exhausted?** Let the step fail cleanly or handle the business error explicitly; ensure restartability and reconciliation.
6. **How do we know retry is working?** Measure errors, rollbacks, wait times, throughput, and downstream health as worker count scales.

> **Remember:** In Spring Batch scaling, retry is a **bounded recovery mechanism at the worker**, not a universal fix for every error. A system operates safely when retrying the right exception types, backing off sensibly, bounding concurrency, writing idempotently, and recovering per partition via `JobRepository`.
