# gridSize controls request volume

## 1. Context and learning objectives

In the **PartitionStep** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, a step processing a large dataset is divided into multiple independent slices so workers can process them concurrently. The `gridSize` setting frequently appears when building a manager step. Because its name and examples can cause confusion, three questions must be separated:

1. **How many partitions is the data split into?**
2. **How many partition execution requests does the manager create or dispatch?**
3. **How many workers actually run at the same time?**

These three numbers **are related, yet not necessarily equal**. `gridSize` primarily acts as a **partition grid size hint** passed by the manager to `Partitioner`. If the partitioner uses that hint to create partitions, the number of created or dispatched `StepExecution` instances and requests normally changes accordingly. However, `Partitioner` itself decides the partition count; `PartitionHandler`, the executor, middleware, and workers determine dispatch cadence and effective concurrency.

After this lesson, you will be able to:

- Trace the path from `gridSize` to `Partitioner.partition(gridSize)`, `StepExecutionSplitter`, and `PartitionHandler`.
- Distinguish **partition**, **logical execution request**, **broker message**, and **active worker**.
- Configure and observe `gridSize` in local partitioning or remote partitioning.
- Choose `gridSize` based on data volume, distribution skew, initialization overhead, CPU, I/O, and database pools.
- Evaluate restart scenarios, duplicate requests, uneven partitions, and changes to data-splitting strategies.

> **Key point:** `gridSize(8)` **does not automatically guarantee** eight partitions, eight messages, or eight concurrent workers. Check how many `ExecutionContext` entries `Partitioner` returns, which `StepExecution` instances the splitter selects to run, and how the handler dispatches work.

## 2. Components inside a partition step

### 2.1. Manager and workers

With partitioning, a **manager step** divides work and coordinates execution of **worker steps**. Workers typically share the same `Step` definition, while each partition has its own `StepExecution` and `ExecutionContext`.

| Component | Role | Relationship to `gridSize` |
| --- | --- | --- |
| `PartitionStep` (manager) | Coordinates splitting and executing partitions | Passes partition configuration to splitter/handler |
| `Partitioner` | Returns map of partition name → `ExecutionContext` | Receives `gridSize` parameter to decide how to split; **may use or ignore it** |
| `StepExecutionSplitter` | Prepares or identifies which worker `StepExecution` instances need to run, accounting for metadata/restart | Uses partitioning info to create/recover executions |
| `PartitionHandler` | Dispatches worker `StepExecution` instances for execution and collects results | Depends on local or remote implementation; manages dispatch |
| `TaskExecutor` | Provides parallel execution capability in local partitioning | Active thread count is the real limit, independent of partition count |
| Message broker/remote workers | Transports and executes requests from the manager in a distributed setup | Has its own queues, consumer count, redelivery, and latency |
| `JobRepository` | Persists status, counters, and checkpoints for each `StepExecution` | Enables monitoring and execution decisions on restart |

```mermaid
flowchart TD
    G["Manager Step<br/>gridSize = 4"] --> S["StepExecutionSplitter"]
    S --> P["Partitioner.partition(4)"]
    P --> C0["partition0<br/>ExecutionContext: ID 1..250"]
    P --> C1["partition1<br/>ExecutionContext: ID 251..500"]
    P --> C2["partition2<br/>ExecutionContext: ID 501..750"]
    P --> C3["partition3<br/>ExecutionContext: ID 751..1000"]
    C0 --> H["PartitionHandler"]
    C1 --> H
    C2 --> H
    C3 --> H
    H --> W["Worker executions<br/>per executor / remote worker capacity"]
    W --> JR["JobRepository:<br/>status, count, checkpoint"]
```

The diagram shows the case where the partitioner **chooses to create exactly four partitions**. Creating `StepExecution` instances and selecting which executions need processing belongs to the splitter/metadata mechanism; on restart, the number of partitions dispatched for execution can be smaller than the initial logical partition total.

### 2.2. `gridSize` is a hint, not a hard constraint

The `Partitioner` contract looks like:

```java
public interface Partitioner {
    Map<String, ExecutionContext> partition(int gridSize);
}
```

The framework passes the manager-configured `gridSize` into `partition(...)`. **There is no universal rule forcing `map.size() == gridSize`**. For example:

- A partitioner splitting a 1,000-ID table into four ranges when `gridSize = 4`: yields **4 partitions**.
- A partitioner always creating one partition per region across three regions: even if `gridSize = 8`, yields **3 partitions**.
- A partitioner based on 20 input files: may produce **20 partitions** even though the manager hinted 4.
- A partitioner using ID-range logic when only three valid IDs exist: if avoiding empty partitions, yields **at most 3 partitions**.

That is completely valid. What matters is **how the partitioner implements the hint** and whether the slices have clean boundaries, no overlaps, and complete coverage.

## 3. How does `gridSize` affect request volume?

### 3.1. One partition does not mean one item or one chunk

Suppose there are 1,000 records and the configuration is:

```text
gridSize = 4
Partitioner returns 4 contexts:
  partition0: ID 1..250
  partition1: ID 251..500
  partition2: ID 501..750
  partition3: ID 751..1000
```

The manager has **four partition-level units of work**. Each worker executes multiple chunks within its range, e.g., `chunkSize = 100`. Then:

- Number of **partitions**: 4.
- Number of **logical partition execution requests** on a fresh full run: typically 4.
- Total **chunks** processed: around 12 if each range has 250 records and max chunk size is 100 (three chunks per range), excluding filters, errors, and missing items.
- Concurrent workers: depends on the executor/remote consumers; could be only 2.

**Never infer chunk count directly from `gridSize`.** `gridSize` governs work decomposition at the partition level; `chunkSize` governs item grouping and transactions inside the worker step.

### 3.2. Local partitioning: execution requests are tasks, not messages

With `TaskExecutorPartitionHandler`, the manager submits `StepExecution` instances to an executor inside the same application. If there are four partitions and the pool has only two threads, workers can run in two waves:

```text
                    Time -->
Thread 1:   [partition0] ------ [partition2] ------
Thread 2:   [partition1] ------ [partition3] ------
             2 active          2 active

gridSize = 4
Partition count = 4
Max concurrent worker threads = 2
```

Here there is no broker to count messages. "Request" should be understood as a worker `StepExecution` execution request handed to `PartitionHandler`.

### 3.3. Remote partitioning: requests can be sent over a broker

In remote partitioning, the handler sends execution requests to remote workers, typically as `StepExecutionRequest` messages via Spring Integration messaging. In typical implementations, each worker `StepExecution` requiring execution corresponds to one logical request so the worker knows the step, `JobExecution`, and `StepExecution` involved.

```mermaid
sequenceDiagram
    participant M as Manager PartitionStep
    participant P as Partitioner / Splitter
    participant B as Request broker
    participant W as Remote workers
    participant R as JobRepository
    M->>P: partition(gridSize = 4)
    P-->>M: 4 contexts + executions to run
    loop For each execution to dispatch
        M->>B: StepExecutionRequest
    end
    B->>W: distribute across consumers/queues
    W->>R: update StepExecution
    W-->>M: results via response flow
    M->>R: aggregate manager StepExecution
```

In **a single successful dispatch with no retries**, if the partitioner returns four partitions and all four must run, there are typically four logical requests. However, the **actual message count observed in the broker** can differ because:

- Messages are retried, redelivered, or replayed after transport errors.
- Partitions already `COMPLETED` from a previous run do not need to be re-sent on restart.
- Specific handler/transport mechanisms add control, reply, ack, or metadata messages.
- The system fails midway, so only a subset of requests were published or received.

**Therefore `gridSize` is not a message rate limiter.** It does not automatically set rate limits, queue capacity, consumer count, or backpressure. Those properties must be configured and measured separately at the executor/broker/worker layers.

## 4. Quantities to distinguish when measuring

Notation:

- `G` = `gridSize` value configured on the manager.
- `P` = number of entries in the `Partitioner.partition(G)` map.
- `E` = number of worker `StepExecution` instances actually selected to run in the current execution.
- `Q` = number of logical execution requests dispatched by the handler during the run.
- `C` = number of workers able to run concurrently.
- `D` = actual message deliveries observed in the broker, including retries/redeliveries.

In **a fresh, normal run**, `P = E = Q` can hold. If the partitioner splits by the grid, `P` is usually close to `G`; if the handler emits one message per execution, dispatched requests are also close to `P`.

However:

\[
P \text{ does not have to equal } G,\qquad
E \leq P\ \text{in a normal split},\qquad
C \text{ is determined by execution capacity.}
\]

On restart, `E < P` can occur because some partitions already succeeded. With a retrying broker, `D` can exceed `Q`. Counting messages is not equivalent to counting unique processed partitions.

| Scenario | `G` | `P` (partitioner) | `E` to run | Max `C` | Meaning |
| --- | ---: | ---: | ---: | ---: | --- |
| Cleanly split into four ranges | 4 | 4 | 4 | 2 | Four partitions, two workers running concurrently |
| Split into 16 small ranges | 16 | 16 | 16 | 4 | More requests, yet only four concurrent workers |
| Data only spans three regions | 8 | 3 | 3 | 4 | Partitioner may create fewer partitions than the hint |
| Restart with one failed slice left | 4 | 4 | 1 | 4 | Only the slice needing re-execution is processed |
| Broker redelivery | 4 | 4 | 4 | 2 | Observed deliveries can exceed logical requests |

These values are **illustrative scenarios**, not guarantees across every handler and restart policy.

## 5. Java example: a Partitioner that respects gridSize

The following Spring Batch **5.x** example splits IDs 1 through 1,000 into relatively balanced ranges. With `gridSize(4)`, it produces four partitions; changing to 8 makes each range smaller. This is **a choice made by the `Partitioner` implementation below**, not because Spring Batch slices IDs into ranges by default.

```java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.context.annotation.Bean;

@Bean
Partitioner paymentPartitioner() {
    return gridSize -> {
        if (gridSize <= 0) {
            throw new IllegalArgumentException("gridSize must be positive");
        }

        final long minId = 1L;
        final long maxId = 1_000L;
        final long total = maxId - minId + 1;
        final int partitions = (int) Math.min((long) gridSize, total);

        long base = total / partitions;
        long remainder = total % partitions;
        long from = minId;

        Map<String, ExecutionContext> result = new LinkedHashMap<>();

        for (int index = 0; index < partitions; index++) {
            long size = base + (index < remainder ? 1 : 0);
            long to = from + size - 1;

            ExecutionContext context = new ExecutionContext();
            context.putLong("fromId", from);
            context.putLong("toId", to);

            result.put("partition" + index, context);
            from = to + 1;
        }

        return result;
    };
}
```

In the example:

1. `gridSize` specifies the **target partition count**.
2. `Math.min(gridSize, total)` avoids creating empty partitions when the assumed record count is smaller than the requested partition count.
3. Each `ExecutionContext` stores `fromId` and `toId`, enough for the reader to scan the exact range.
4. Names `partition0`, `partition1`, ... follow a deterministic rule **assuming the grid config and base dataset stay unchanged**.
5. Ranges use **inclusive bounds on both ends** and are non-overlapping.

In production environments, tables can have gapped IDs, skewed data distribution, or continuous mutations. Splitting evenly by ID-range width does not necessarily balance **actual item count** or processing cost. Use statistics, watermarks, or snapshots suited to your business domain.

### Hypothetical outcomes

| `gridSize` | Partitions returned | Average ID range size |
| ---: | ---: | ---: |
| 1 | 1 | 1,000 IDs |
| 2 | 2 | 500 IDs |
| 4 | 4 | 250 IDs |
| 8 | 8 | 125 IDs |
| 16 | 16 | Roughly 62–63 IDs |
| 2,000 | 1,000 | 1 ID/partition, heavy metadata and overhead |

An overly large `gridSize` can cause execution creation, reader/writer initialization, transaction startup, and dispatch overhead to outweigh parallelism gains. Conversely, an overly small `gridSize` can produce oversized partitions and force fast workers to wait on a heavy partition.

## 6. Assembling a local PartitionStep

The next configuration illustrates a `PartitionStep` using a `TaskExecutor` and a **worker chunk step**. Because the goal is studying `gridSize`, the processor/writer are kept simple; `DataSource` and `JobRepository` are assumed to exist in the application.

```java
import java.math.BigDecimal;
import javax.sql.DataSource;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
class PaymentPartitionStepConfiguration {

    record Payment(long id, BigDecimal amount) {}

    @Bean
    @StepScope
    JdbcCursorItemReader<Payment> paymentReader(
            DataSource dataSource,
            @Value("#{stepExecutionContext['fromId']}") Long fromId,
            @Value("#{stepExecutionContext['toId']}") Long toId) {

        return new JdbcCursorItemReaderBuilder<Payment>()
            .name("paymentPartitionReader")
            .dataSource(dataSource)
            .sql("""
                SELECT id, amount
                FROM payment_input
                WHERE id BETWEEN ? AND ?
                ORDER BY id
                """)
            .preparedStatementSetter(ps -> {
                ps.setLong(1, fromId);
                ps.setLong(2, toId);
            })
            .rowMapper((rs, rowNum) ->
                new Payment(
                    rs.getLong("id"),
                    rs.getBigDecimal("amount")))
            .saveState(true)
            .build();
    }

    @Bean
    JdbcBatchItemWriter<Payment> paymentWriter(DataSource dataSource) {
        return new JdbcBatchItemWriterBuilder<Payment>()
            .dataSource(dataSource)
            .sql("""
                INSERT INTO payment_result (id, amount)
                VALUES (:id, :amount)
                """)
            .itemSqlParameterSourceProvider(payment ->
                new MapSqlParameterSource()
                    .addValue("id", payment.id())
                    .addValue("amount", payment.amount()))
            .build();
    }

    @Bean
    Step paymentWorkerStep(
            JobRepository jobRepository,
            PlatformTransactionManager tx,
            JdbcCursorItemReader<Payment> paymentReader,
            JdbcBatchItemWriter<Payment> paymentWriter) {

        return new StepBuilder("paymentWorkerStep", jobRepository)
            .<Payment, Payment>chunk(100, tx)
            .reader(paymentReader)
            .writer(paymentWriter)
            .build();
    }

    @Bean
    TaskExecutor partitionTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(16);
        executor.setThreadNamePrefix("payment-partition-");
        executor.initialize();
        return executor;
    }

    @Bean
    Step paymentManagerStep(
            JobRepository jobRepository,
            @Qualifier("paymentWorkerStep") Step worker,
            Partitioner paymentPartitioner,
            @Qualifier("partitionTaskExecutor") TaskExecutor executor) {

        return new StepBuilder("paymentManagerStep", jobRepository)
            .partitioner("paymentWorkerStep", paymentPartitioner)
            .step(worker)
            .gridSize(8)
            .taskExecutor(executor)
            .build();
    }
}
```

With the configuration above, the partitioner from Section 5 can create **eight `ExecutionContext` entries**, while the executor normally runs at most **four worker tasks concurrently**. `queueCapacity(16)` is the executor's queue capacity, **not 16 additional workers**. `chunk(100, tx)` is the read/write/commit unit inside each worker, **distinct from `gridSize(8)`**.

To form a runnable job, the application also needs a `Job` bean, sample tables, datasource config, and transaction manager. Since the writer uses `INSERT`, place a unique constraint on `payment_result.id`, define safe replay semantics, and test restarts; in production, an upsert suited to your DB engine can be used.

### Why should the reader use `@StepScope`?

Each partition has its own `StepExecution` and `ExecutionContext`. `@StepScope` lets the reader bind the right `fromId`/`toId` when the worker starts, avoiding sharing a stateful cursor across partitions.

**`@StepScope` does not grant a separate reader per thread within the same `StepExecution`.** If you also enable a multi-threaded chunk step inside a partition worker, thread safety must be re-evaluated.

## 7. Remote partitioning: gridSize, requests, and brokers

Remote partitioning retains the `Partitioner` splitting concept, while `PartitionHandler` sends requests over messaging channels to workers in separate processes. Illustrative configuration for Spring Batch Integration **5.2.x**:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.integration.partition.RemotePartitioningManagerStepBuilderFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.messaging.MessageChannel;

@Bean
Step remotePaymentManagerStep(
        RemotePartitioningManagerStepBuilderFactory factory,
        Partitioner paymentPartitioner,
        @Qualifier("partitionRequests") MessageChannel requests,
        @Qualifier("partitionReplies") MessageChannel replies) {

    return factory.get("remotePaymentManagerStep")
        .partitioner("paymentWorkerStep", paymentPartitioner)
        .gridSize(8)
        .outputChannel(requests)
        .inputChannel(replies)
        .build();
}
```

This is a **core snippet targeting the 5.x API branch**; it also needs infrastructure, integration flows, broker adapters, the worker step, and `JobRepository` wiring. Builder APIs can change across Spring Batch branches; check the Javadoc matching your application's version rather than copying verbatim to Spring Batch 6.x without verification.

With the partitioner from Section 5, the manager normally needs to dispatch **eight `StepExecution` instances** on a fresh normal run. However, the broker may only have three consumers and a fourth worker may fail. In that case, only three partitions process concurrently; the rest wait in the queue or follow handler policy.

**Do not confuse sent request count with successfully processed partition count.** A request may be queued, running, failed, redelivered, or not yet reported back to the manager. Measure actual requests, queue depth, wait times, and `StepExecution` status in the repository.

### Optimizing request count in distributed environments

In remote partitioning, creating too many partitions can inflate:

- Request/reply message counts, serialization, and broker overhead.
- `StepExecution` metadata rows and `ExecutionContext` updates.
- Connection, reader/writer, transaction startup, and config loading overhead.
- Volume of state tracking, logs, retries, and failure investigations.

Conversely, if `gridSize` is too small relative to available workers, many workers sit idle; remaining partitions can be oversized and unbalanced. **Increasing `gridSize` increases work granularity**, rather than directly throttling requests per second.

## 8. Choosing gridSize by workload and resources

### 8.1. Comparing split levels

Assume 10 million items, each worker sustaining 2,000 items/s, eight workers available, and a database capable of serving them under ideal conditions:

| `gridSize` | Partitions if partitioner honors hint | Average per partition | Utilization of eight workers |
| ---: | ---: | ---: | --- |
| 2 | 2 | 5 million items | At most two workers get work |
| 8 | 8 | 1.25 million items | Eight workers can run simultaneously |
| 16 | 16 | 625,000 items | Better load balance; each worker handles multiple sequential partitions |
| 64 | 64 | 156,250 items | Higher flexibility under data skew, but greater overhead |
| 10,000 | 10,000 | 1,000 items | Risk that metadata, request, and startup costs outweigh benefits |

These numbers illustrate **ideal partitioning with uniform cost**. Real capacity is constrained by CPU, I/O, DB connection pools, locks, network, actual worker count, and processing logic.

### 8.2. Approximate timing model

Let `P` be the partition count, `C` be concurrent workers, `T_p` be average processing time per partition without resource contention, and `T_o` be total setup/dispatch/management overhead. With relatively balanced partitions:

\[
T_{\text{job}} \approx
\left\lceil\frac{P}{C}\right\rceil T_p + T_o.
\]

Because increasing `P` typically lowers `T_p` while raising `T_o`, performance can exhibit an **optimal point** rather than "bigger `gridSize` is always better." When data is skewed, the slowest slice also dictates when the manager step finishes.

### 8.3. Evidence-based parameter selection workflow

1. Measure a **baseline** with one worker on a representative dataset: item count, read/process/write times, DB lock/connection waits.
2. Choose worker count based on resources: CPU cores, connection pool, I/O, consumer count, API quotas.
3. Try `gridSize` close to worker count, then step it up to check whether skew reduction outweighs overhead.
4. Collect per-partition durations, sent requests, pending requests, broker queue depth, and commit latency.
5. Verify unique output business keys, skip/retry counts, and restart behavior.
6. Keep the configuration with high throughput, acceptable latency, and stable resources; stop increasing if it only grows queues.

If increasing `gridSize` from 8 to 64 leaves throughput virtually flat, stop increasing. Find out whether the database, reader, writer, broker, or CPU has saturated.

## 9. How does restart change request count?

Each partition normally has its own `StepExecution` and `ExecutionContext`. Their state is persisted in `JobRepository`; when restarting **the same `JobInstance`**, Spring Batch can recognize completed partitions and those needing re-execution.

Example first run with four partitions:

| Partition | Status |
| --- | --- |
| `paymentWorkerStep:partition0` | `COMPLETED` |
| `paymentWorkerStep:partition1` | `COMPLETED` |
| `paymentWorkerStep:partition2` | `FAILED` |
| `paymentWorkerStep:partition3` | `COMPLETED` |

When restarting with matching configuration and default policy, `COMPLETED` partitions are typically skipped; the failed partition resumes or re-runs from its checkpoint. Hence:

```text
Initial run: gridSize=4 -> 4 partitions -> typically 4 logical requests
Restart:     gridSize=4 -> 1 remaining partition -> typically 1 logical request
```

This pattern **illustrates typical behavior**; actual request count depends on the splitter, metadata, execution state, and handler. If configured to allow re-running completed steps or if launching a new `JobInstance`, the number of processed work slices can differ.

### Never arbitrarily change partition mapping on restart

Suppose on the first run `partition2` covered IDs 501–750, but after editing `gridSize` or the split formula, `partition2` now covers IDs 401–500. The old checkpoint and outputs of `partition2` may no longer align with the same data.

For safe restarts:

- Keep **partition names stable** within the same `JobInstance`.
- Keep data boundaries/ranges consistent, or ensure stored context is honored properly on restart.
- Preserve snapshots/watermarks when source data can mutate.
- Guard against duplicate writes using business keys, transactions, and idempotency.
- Inspect metadata and target data whenever workers or the broker fail.

**`gridSize` does not replace checkpoints.** Raising the partition count adds more per-slice state to manage; changing the splitting scheme must account for recovering any in-flight jobs.

### Redelivery does not mean a new partition

In remote partitioning, a `StepExecutionRequest` message can be redelivered when the broker or a worker loses connectivity. Redelivery of **the same execution** is not a new partition, yet it can trigger duplicate processing risk if the system lacks concurrency or idempotency controls. Do not count received messages as completed partitions; rely on repository state and business data checks.

## 10. Monitoring requests and StepExecutions with metrics

In Spring Batch metadata, `BATCH_STEP_EXECUTION` stores created executions, `STATUS`, `START_TIME`/`END_TIME`, and read/write/commit/rollback counts. For example:

```sql
SELECT
    STEP_EXECUTION_ID,
    JOB_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    READ_COUNT,
    WRITE_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    START_TIME,
    END_TIME
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = ?
ORDER BY STEP_EXECUTION_ID;
```

In the results, worker partition names normally appear as `paymentWorkerStep:partition0`, `paymentWorkerStep:partition1` ... The manager step also has its own `StepExecution`. To count **partitions**, filter on the worker name rather than counting every step in the job.

When analyzing restarts, one `JobInstance` can have multiple `JobExecution` rows. You can query by `JOB_INSTANCE_ID`:

```sql
SELECT
    je.JOB_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS,
    se.READ_COUNT,
    se.WRITE_COUNT,
    se.START_TIME,
    se.END_TIME
FROM BATCH_STEP_EXECUTION se
JOIN BATCH_JOB_EXECUTION je
    ON je.JOB_EXECUTION_ID = se.JOB_EXECUTION_ID
WHERE je.JOB_INSTANCE_ID = ?
  AND se.STEP_NAME LIKE 'paymentWorkerStep:%'
ORDER BY je.JOB_EXECUTION_ID, se.STEP_NAME;
```

These queries show **recorded executions and processing status**, not directly how many requests were published or redelivered. To measure actual requests, add metrics in `PartitionHandler`, outbound adapters/brokers, and worker listeners.

| Metric | Measurement source | Used to determine |
| --- | --- | --- |
| Partition count in map | Log/metric in `Partitioner` | Did the partitioner actually follow `gridSize`? |
| Selected worker `StepExecution` count | Splitter/`JobRepository` | How many slices need to run in this attempt? |
| Request publish/ack/retry | Handler and messaging adapters | Dispatch rate, transport errors |
| Queue depth, age, DLQ, redelivery | Broker | Are workers keeping up; are requests duplicating? |
| Active workers/threads | Executor or worker infra | What is the actual concurrency? |
| Read/write/skip/commit/rollback counts | `JobRepository` | Processing health and checkpoints |
| Partition duration/p95 | `StepExecution`, APM | Is there partition skew or an overly heavy slice? |
| DB pool pending, lock waits, I/O | Data infrastructure | Bottlenecks outside Spring Batch |

### Warning when aggregating counts

The manager can aggregate counts from partitions via `StepExecutionAggregator`. If a dashboard sums the manager's counts together with all worker counts, it may **double-count**. For business item totals, pick one consistent counting source and reconcile against business keys at the destination.

## 11. Common misconceptions

| Claim | Why it is inaccurate | Accurate mental model |
| --- | --- | --- |
| "`gridSize(8)` creates exactly eight worker threads." | Concurrency is decided by the executor/workers | `gridSize` is a partition-splitting hint |
| "`gridSize(8)` always produces exactly eight messages." | Partitioner may return another count; restart/retry alters requests | Separate partition count, logical requests, and deliveries |
| "Tuning `gridSize` sets a per-second request limit." | Provides no automatic rate limit or backpressure | Configure broker/executor/producer limits separately |
| "`gridSize` is the same as chunk size." | Partitions and chunks operate at different levels | One partition can run many chunks |
| "More partitions always mean higher throughput." | Overhead and resource contention can increase | Measure throughput, latency, and bottlenecks |
| "One succeeded partition means the manager step succeeded." | Other partitions may fail or still be pending | Wait for aggregation across all `StepExecution` slices |
| "Restart always re-sends every request." | `COMPLETED` partitions normally skip re-execution | Relies on metadata and restart policy |
| "Changing `gridSize` on restart is harmless." | Can shift ranges tied to partition keys/checkpoints | Keep identity and boundaries stable |
| "Counting broker messages equals counting written records." | Messages may be queued, failed, or redelivered | Count committed data and verify business keys |

## 12. Practice exercise

**Scenario:** A system must aggregate 12 million transactions. Six remote workers are available, each with its own DB connection; the broker supports competing consumers. The operations team wants to reduce job runtime while avoiding creating thousands of requests and excessive `StepExecution` rows.

Tasks:

1. Implement `Partitioner.partition(gridSize)` splitting the table by ID range or date, keeping partition keys deterministic across restarts.
2. Run with `gridSize=3`: record map size, `StepExecution` count, dispatched requests, active workers, and total duration.
3. Keep six workers and test `gridSize=6`, `12`, `24`. Measure queue depth, wait time, throughput, and slowest partition duration.
4. Intentionally fail one partition and restart the same `JobInstance`. Count logical requests needing execution in the new run and reconcile with metadata.
5. Replay one request message in a test environment; verify zero business duplicate writes and ensure two workers cannot corrupt state for the same partition.
6. Test a partitioner fixed to three tenants while configuring `gridSize=12`. Explain why only three partitions/logical requests occur when all three tenants need processing.
7. Pick the final configuration based on throughput, partition duration skew, DB wait levels, error handling, and restartability; document assumptions about data volume and resources.

**Self-check questions:**

1. Which interface receives `gridSize`, and is it forced to return exactly `gridSize` entries?
2. What is the difference between `gridSize`, `chunkSize`, and `poolSize`?
3. With `gridSize=16`, 16 partitions produced, and a 4-thread pool: what is the maximum concurrent worker count?
4. On restart, why can the number of `StepExecution` instances to run be smaller than `gridSize`?
5. In remote partitioning, should a redelivered message count as a new partition?
6. If raising `gridSize` lengthens queues without raising items/sec, which resources should you measure?
7. Why must partition names and data boundaries remain stable for the same `JobInstance`?

## 13. References

- [Spring Batch Reference — Scaling and Parallel Processing: Partitioning](https://docs.spring.io/spring-batch/reference/scalability.html).
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html).
- [Spring Batch Reference — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html).
- [Spring Batch API — Partitioner](https://docs.spring.io/spring-batch/docs/5.2.0/api/org/springframework/batch/core/partition/support/Partitioner.html).
- [Spring Batch API — TaskExecutorPartitionHandler](https://docs.spring.io/spring-batch/docs/5.2.0/api/org/springframework/batch/core/partition/support/TaskExecutorPartitionHandler.html).

**Key takeaway:** `gridSize` lets the manager **hint work granularity** to `Partitioner`. Actual partition count comes from the returned map, executions needing work also depend on restart state, requests/transport deliveries depend on `PartitionHandler` and the broker, and concurrent workers depend on real resources. Choose `gridSize` from measurements and retry/restart design rather than expecting one number to automatically govern both request count and throughput.
