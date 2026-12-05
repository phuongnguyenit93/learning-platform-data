# Message-driven worker step in Spring Batch Integration

When processing millions of records, a Spring Batch job can split data into multiple **partitions** and assign them to workers on other JVMs or machines. Instead of waiting for a direct Java method call, the worker **receives a message from middleware, identifies the StepExecution to run, executes the step, persists the results, and optionally sends a reply back to the manager**. This is what a *message-driven worker step* means in the **remote partitioning** model.

This lesson is part of the **Spring Batch Integration** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The goal is to understand how a message event triggers a step, the role of `StepExecutionRequestHandler`, configuring `RemotePartitioningWorkerStepBuilder`, protecting data when multiple workers run concurrently, and designing retries/restarts, monitoring, and performance based on real resources. Examples focus on **Spring Batch 5.2.x / Spring Batch Integration**.

## 1. What is a “message-driven” worker step?

In a sequentially running job, the framework calls `Step.execute(...)` inside the job-launching process. In **remote partitioning**, the manager creates `StepExecution` instances for each partition, then sends messages asking remote workers to execute each `StepExecution`.

```mermaid
flowchart LR
    subgraph M["Manager application"]
        J["Job"] --> PM["Partition manager step"]
        PM --> P["Partitioner: create ExecutionContext"]
        P --> SE["Create worker StepExecution"]
        SE --> OUT["Request output channel"]
    end
    OUT --> RQ[("Broker request queue")]
    RQ --> IN["Worker input channel"]
    subgraph W["Worker application"]
        IN --> H["StepExecutionRequestHandler"]
        H --> L["StepLocator + JobExplorer"]
        L --> WS["Worker Step: Reader → Processor → Writer"]
        WS --> RE["StepExecution: status + counters"]
    end
    RE --> RO["Reply output channel"]
    RO --> PQ[("Broker reply queue")]
    PQ --> PM
```

One **message** corresponds to **a request to run one worker `StepExecution`** (one partition), not one item or one chunk. Once triggered, the worker step itself can still be a **chunk-oriented step** processing thousands of items across many small transactions.

Pay attention to four boundaries:

1. **Manager assigns work:** `Partitioner` splits input and creates a separate `ExecutionContext` per partition.
2. **Middleware delivers commands:** transfers `StepExecutionRequest` over message channels/broker to a worker.
3. **Worker executes:** the handler looks up the `StepExecution` and `Step` bean by name, reads the context, and runs over the assigned data range.
4. **Manager aggregates:** receives `StepExecution` results or queries `JobRepository`, computing the final status of the manager step.

Nothing in this diagram automatically guarantees “each item is written exactly once” if the writer produces non-idempotent side effects. Messaging, batch metadata, and business transactions are separate layers of guarantees.

## 2. Do not confuse remote partitioning with remote chunking

Both models pass messages, but **the unit of work and worker responsibilities differ**.

| Criterion | Remote partitioning with message-driven worker step | Remote chunking |
| --- | --- | --- |
| Message sent by manager | `StepExecutionRequest` | `ChunkRequest<T>` |
| Unit of dispatched work | One partition's `StepExecution` | One chunk of multiple items |
| Where source data is read | **Worker** uses `ItemReader` with partition `ExecutionContext` | **Manager** reads and builds chunks |
| Where processor/writer run | Worker step | Worker processing the chunk |
| Primary result | `StepExecution` / partition status metadata | `ChunkResponse` / chunk contribution |
| Key components | `StepExecutionRequestHandler`, `StepLocator`, `JobExplorer` | `ChunkProcessorChunkHandler`, `ChunkMessageChannelItemWriter` |
| Restart | Per-partition `StepExecution` | Per manager step state and chunk protocol |
| Selection criteria | Data splits into independent partitions; workers can read source | Centralized reader makes sense; worker processing/writing is heavy |

**Example:** an invoices table has 8 million rows and can be split into 32 independent ID ranges. Remote partitioning sends around 32 partition execution requests, and each worker reads the IDs in its assigned range. If the manager reads rows and ships 16,000 chunks, that is remote chunking.

Keeping the two models distinct prevents a common mistake: configuring `RemoteChunkingWorkerBuilder` and sending `StepExecutionRequest` into it. The two builders handle **two different payload types** and cannot be mixed arbitrarily.

## 3. What information does StepExecutionRequest carry?

In Spring Batch Integration 5.2, `org.springframework.batch.integration.partition.StepExecutionRequest` is a `Serializable` object with a constructor and identifying fields:

```java
import org.springframework.batch.integration.partition.StepExecutionRequest;

StepExecutionRequest request = new StepExecutionRequest(
        "invoiceWorker",
        1200L, // jobExecutionId
        1307L  // stepExecutionId
);

System.out.println(request.getStepName());        // invoiceWorker
System.out.println(request.getJobExecutionId());  // 1200
System.out.println(request.getStepExecutionId()); // 1307
```

These three fields serve two fundamental operations:

- `stepName`: the handler resolves the **exact `Step` definition** to execute via `StepLocator`. The name must match the worker step bean provided in that process.
- `jobExecutionId` and `stepExecutionId`: the handler uses `JobExplorer`/`JobRepository` to look up the execution metadata created by the manager, including the partition's `ExecutionContext`.

The message **does not need to carry all the input data**. The `ExecutionContext` already saved in `JobRepository` can store `minId`, `maxIdExclusive`, customer codes, or file paths needed by the worker. However, the worker must have access to both the metadata store **and the referenced data resources**.

Example logical contents in the repository:

```text
JobExecution ID:    1200
StepExecution ID:   1307
Step name:          invoiceWorker:partition07
ExecutionContext:
  minId:            700001
  maxIdExclusive:   800001
```

The step bean name looked up by `StepLocator` is `invoiceWorker`; the partitioned execution name may have a suffix like `:partition07`. **Do not take the suffixed `StepExecution` name and look up a bean with that exact literal string.** The framework separates the step definition from partitioned executions.

```mermaid
sequenceDiagram
    participant M as Manager
    participant JR as JobRepository
    participant MQ as Broker
    participant W as Worker Handler
    participant S as Worker Step
    M->>JR: Create StepExecution and ExecutionContext
    M->>MQ: StepExecutionRequest(stepName, jobExecId, stepExecId)
    MQ->>W: Deliver request
    W->>JR: Look up StepExecution / context
    W->>W: Resolve Step bean via StepLocator
    W->>S: execute(StepExecution)
    S->>JR: Commit/checkpoint, update status
    S-->>W: Resulting StepExecution
    W-->>MQ: Reply StepExecution (if used)
    MQ-->>M: Reply or manager polls repository
```

## 4. Worker-side components and core responsibilities

| Component | Function | Failure when misconfigured |
| --- | --- | --- |
| Inbound `MessageChannel` | Receives `StepExecutionRequest` from the broker adapter | No messages; wrong destination; wrong payload |
| `RemotePartitioningWorkerStepBuilder` | Builds the worker step and registers the request-handling flow | No endpoint receiving requests or missing dependency configuration |
| `StepExecutionRequestHandler` | Accepts request, resolves execution/step, and runs the step | Execution lookup failure, step not found |
| `StepLocator` | Looks up `Step` by name; defaults can use `BeanFactoryStepLocator` | `stepName` does not match worker bean |
| `JobExplorer` | Reads execution metadata created by the manager | Cannot access shared repository |
| `JobRepository` | Persists step status, checkpoints, and execution outcomes | Stale status visibility, broken restarts |
| `@StepScope` reader/writer | Creates objects bound to `stepExecutionContext` per execution | Partitions read overlapping data |
| Outbound `MessageChannel` | Sends replies to the manager in reply aggregation mode | Manager waits indefinitely for replies even after step finishes |

In a multi-process deployment, workers must see **the same Spring Batch metadata system** as the manager, or equivalent infrastructure consistently accessible by their `JobExplorer`/`JobRepository`. Do not create isolated `BATCH_*` databases per worker and assume the manager's request IDs can be looked up everywhere.

Beyond metadata, workers must connect to the source DB, file store, or input API referenced by `ExecutionContext`. Even when messaging succeeds, a worker cannot process anything without access to the data resources.

## 5. Configuring a worker step via RemotePartitioningWorkerStepBuilder

In Spring Batch 5.2, `@EnableBatchIntegration` provides `RemotePartitioningWorkerStepBuilderFactory`. The factory sets up the Spring Batch Integration components needed to configure a worker; you focus on declaring the step name, request/reply channels, and chunk logic.

The following example is for the **worker application**. Beans `invoicePartitionReader`, `invoiceProcessor`, `invoiceWriter`, and batch/database infrastructure are declared in subsequent configurations.

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.integration.config.annotation.EnableBatchIntegration;
import org.springframework.batch.integration.partition.RemotePartitioningWorkerStepBuilderFactory;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemWriter;
import org.springframework.batch.item.database.JdbcPagingItemReader;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.channel.DirectChannel;
import org.springframework.messaging.MessageChannel;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
@EnableBatchIntegration
public class InvoiceWorkerStepConfiguration {

    @Bean
    MessageChannel workerRequests() {
        return new DirectChannel();
    }

    @Bean
    MessageChannel workerReplies() {
        return new DirectChannel();
    }

    @Bean
    Step invoiceWorker(
            RemotePartitioningWorkerStepBuilderFactory workerFactory,
            PlatformTransactionManager transactionManager,
            @Qualifier("invoicePartitionReader")
                    JdbcPagingItemReader<Invoice> reader,
            @Qualifier("invoiceProcessor")
                    ItemProcessor<Invoice, Invoice> processor,
            @Qualifier("invoiceWriter")
                    ItemWriter<Invoice> writer,
            @Qualifier("workerRequests") MessageChannel requests,
            @Qualifier("workerReplies") MessageChannel replies) {

        return workerFactory.get("invoiceWorker")
                .inputChannel(requests)
                .outputChannel(replies)
                .<Invoice, Invoice>chunk(200, transactionManager)
                .reader(reader)
                .processor(processor)
                .writer(writer)
                .build();
    }
}
```

Key points to remember:

1. `get("invoiceWorker")` defines **the step name** that the manager must reference when partitioning.
2. `inputChannel(requests)` receives requests **to run `StepExecution`**; `outputChannel(replies)` sends results back to the manager if reply aggregation is chosen.
3. `chunk(200, transactionManager)` is the chunk size **inside each partition**, not the number of partitions or messages sent by the manager.
4. Reader/processor/writer are the worker's data-processing components. `RemotePartitioningWorkerStepBuilder` itself handles wiring messages to step execution.
5. The two `DirectChannel`s only connect **inside the application**. To receive requests from the manager machine and send replies back to it, you must add Spring Integration AMQP/JMS adapters along with a broker, serializer, ACKs, and routing.

**Do not copy this snippet verbatim into production:** it omits the `Invoice` model definition, `JobRepository` configuration, data source, broker queues, converters, and application bootstrap. `Invoice` can be `record Invoice(long id, BigDecimal amount) {}` in a separate Java file; the processing beans must be added on the worker.

## 6. Partition-scoped reader with @StepScope

The worker must read **only the exact data range** assigned by the manager. For example, the manager creates:

```text
partition00: minId=0,      maxIdExclusive=100000
partition01: minId=100000, maxIdExclusive=200000
partition02: minId=200000, maxIdExclusive=300000
```

Ranges use the half-open convention `[minId, maxIdExclusive)` so adjacent partitions do not overlap at boundaries. The reader must pull `minId` and `maxIdExclusive` from the **current partition's** `StepExecutionContext`, not from a singleton field shared across all workers.

Example with Spring Batch 5.2, JDBC paging, and a stable primary key:

```java
import java.util.Map;
import javax.sql.DataSource;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcPagingItemReader;
import org.springframework.batch.item.database.Order;
import org.springframework.batch.item.database.builder.JdbcPagingItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class InvoicePartitionReaderConfiguration {

    @Bean
    @StepScope
    JdbcPagingItemReader<Invoice> invoicePartitionReader(
            DataSource dataSource,
            @Value("#{stepExecutionContext['minId']}") Long minId,
            @Value("#{stepExecutionContext['maxIdExclusive']}")
                    Long maxIdExclusive) {

        if (minId == null || maxIdExclusive == null
                || minId >= maxIdExclusive) {
            throw new IllegalArgumentException("Invalid ID range");
        }

        return new JdbcPagingItemReaderBuilder<Invoice>()
                .name("invoicePartitionReader")
                .dataSource(dataSource)
                .selectClause("SELECT id, amount")
                .fromClause("FROM invoices")
                .whereClause(
                        "WHERE id >= :minId AND id < :maxIdExclusive")
                .parameterValues(Map.of(
                        "minId", minId,
                        "maxIdExclusive", maxIdExclusive))
                .sortKeys(Map.of("id", Order.ASCENDING))
                .rowMapper((rs, rowNum) ->
                        new Invoice(
                                rs.getLong("id"),
                                rs.getBigDecimal("amount")))
                .pageSize(200)
                .build();
    }
}
```

**Important conditions:**

- `@StepScope` creates a reader instance per `StepExecution`, preventing partitions from sharing mutable state on the same reader.
- ID predicates must match exactly how `Partitioner` populates the context; use consistent boundary conventions and test empty ranges or sparse/non-contiguous IDs.
- `ORDER BY` on a stable/unique key is required for paging and restarts. Never rely on default DB row order.
- If source data can be inserted/updated/deleted while the job runs, you need a snapshot/cutoff or appropriate isolation strategy so paging and restarts stay accurate.
- With multiple worker processes, every instance must have access to the same data source; DB pool sizing must account for **total connections across the entire cluster**.

There is no need to carry individual invoices inside `StepExecutionRequest` in remote partitioning: the worker reads data directly from the source after obtaining its ID range.

## 7. Processor and writer: thread safety alone does not solve transactions

A stateless processor and JDBC writer can be reused when configured properly, yet concurrent remote workers can still contend on the same table, indexes, connection pool, or external API.

Simple processing example for `Invoice(id, amount)`:

```java
import java.math.RoundingMode;
import javax.sql.DataSource;

import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.beans.factory.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;

@Configuration
class InvoiceBusinessConfiguration {

    @Bean("invoiceProcessor")
    ItemProcessor<Invoice, Invoice> invoiceProcessor() {
        return invoice -> new Invoice(
                invoice.id(),
                invoice.amount().setScale(2, RoundingMode.HALF_UP));
    }

    @Bean("invoiceWriter")
    JdbcBatchItemWriter<Invoice> invoiceWriter(DataSource dataSource) {
        return new JdbcBatchItemWriterBuilder<Invoice>()
                .dataSource(dataSource)
                .sql("""
                        UPDATE invoices
                           SET normalized_amount = :amount
                         WHERE id = :id
                        """)
                .itemSqlParameterSourceProvider(item ->
                        new MapSqlParameterSource()
                                .addValue("id", item.id())
                                .addValue("amount", item.amount()))
                .build();
    }
}
```

The example assumes a DB table `invoices(id, amount, normalized_amount)` where `id` is a unique key. The `UPDATE` sets a deterministically computed value by ID, so it can be re-executed without accumulating updates like `balance = balance + :delta`. Still, that **does not automatically guarantee** correctness if the source table mutates, partitions overlap, or currency rules are unsuitable.

If the writer emits events, transfers funds, calls REST APIs, or exports files, you must design **idempotency keys** or a transactional outbox/equivalent strategy. `JobRepository` tracks batch state; it cannot roll back a side effect already committed in an external system merely by changing `StepExecution` from `FAILED` to `STARTED`.

## 8. Manager creating StepExecution and sending requests

To see where the worker sits in the full system, the manager typically uses `RemotePartitioningManagerStepBuilder` (or its factory):

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.integration.partition.RemotePartitioningManagerStepBuilderFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.messaging.MessageChannel;

@Bean
Step invoiceManager(
        RemotePartitioningManagerStepBuilderFactory managerFactory,
        @Qualifier("invoiceIdPartitioner") Partitioner partitioner,
        @Qualifier("managerRequests") MessageChannel requests,
        @Qualifier("managerReplies") MessageChannel replies) {

    return managerFactory.get("invoiceManager")
            .partitioner("invoiceWorker", partitioner)
            .gridSize(16)
            .outputChannel(requests)
            .inputChannel(replies)
            .build();
}
```

This snippet is a configuration method **on the manager application** (placed inside a `@Configuration` class with `@EnableBatchIntegration` and corresponding beans). It does not need to exist in the worker application.

`.partitioner("invoiceWorker", partitioner)` declares the **logical worker step name**. `gridSize(16)` is a hint for how many partitions to split into, not 16 actual JVMs or consumers running. The number of partitions created depends on `Partitioner`; actual concurrency depends on broker consumers, worker processes, thread pools, and resources.

### Metadata initialization sequence

The manager creates the `JobExecution` for the run, generates `StepExecution` instances from `Partitioner`, saves contexts, and dispatches requests. Workers receive requests **after the lookup metadata already exists**. If a deployed worker app cannot connect to the shared repository, `StepExecutionRequestHandler` cannot load the `StepExecution` for the sent IDs.

When the manager uses reply aggregation, workers send resulting `StepExecution` instances back to the manager over a channel. The manager aggregates `BatchStatus`, `ExitStatus`, and counters. When choosing repository polling mode, the manager inspects results in `JobRepository` instead of waiting for per-partition replies.

## 9. Two ways to confirm worker outcomes: replies vs. repository polling

| Mode | What does the manager wait on? | What must the worker do? | Advantages | What must be controlled |
| --- | --- | --- | --- | --- |
| Reply aggregation | `StepExecution`s sent over the reply channel | Emit reply to the right manager | Event-driven feedback; reduces frequent polling | Correlation, reply routing, dropped/duplicate replies, serializers |
| Repository polling | Reads worker `StepExecution` status via `JobExplorer` | Update repository properly; replies can be omitted | Less reliance on reply messaging | Poll interval/timeout, metadata DB load, detecting stuck workers |

In Spring Batch Integration 5.x, if the worker builder omits `outputChannel`, it can use `NullChannel` when the manager has selected repository polling. **Do not omit the reply channel if the manager is still configured to wait for results via reply aggregation.**

### When to choose which?

- With broker infrastructure that already has clean request/reply routing, reply aggregation is convenient for timely completion detection.
- When running many workers and worrying about reply channel durability, repository polling is worth considering; however, the metadata DB bears extra queries.
- Either mode still requires timeouts, stuck-worker detection, retry/restart handling, and rules preventing duplicate side effects.

An operational question to answer before increasing concurrency: if a worker **commits successfully** but its reply is lost, can the manager detect that from `JobRepository` and finish properly? The answer depends on the aggregation mode in use.

## 10. Broker adapters, serializers, and the reply path

`DirectChannel` in Section 5's example **does not cross the network**. Production configuration also requires Spring Integration inbound/outbound adapters for RabbitMQ, JMS, or compatible middleware.

```mermaid
flowchart LR
    M["Manager requests channel"] --> MO["AMQP/JMS outbound adapter"]
    MO --> BQ[("request destination")]
    BQ --> WI["Worker inbound adapter"]
    WI --> WC["workerRequests channel"]
    WC --> H["StepExecutionRequestHandler"]
    H --> WR["workerReplies channel"]
    WR --> WO["Worker outbound adapter"]
    WO --> BR[("reply destination")]
    BR --> MI["Manager inbound adapter"]
    MI --> MR["Manager replies channel"]
```

**Middleware characteristics to verify:**

1. Request messages are delivered to **one eligible consumer**, rather than broadcast to every worker.
2. `StepExecutionRequest` is serialized and deserialized with the exact type; if using a custom JSON DTO, bridge it to reconstruct `stepName` and all IDs. Do not feed a raw `Map` directly into `StepExecutionRequestHandler`.
3. Reply `StepExecution`s (if used) return to the right manager; preserve correlation and route properly when multiple managers exist.
4. Define ACK/NACK timing relative to **DB commit, `JobRepository` update, and reply publication**. Do not assume these three happen in one transaction.
5. Converter errors or “poison” messages must have bounded retries, backoff, and dead-letter/quarantine rather than infinite requeues.
6. Protect publish/consume permissions and object deserialization: never accept arbitrary Java serialized objects from untrusted sources.

Choosing a durable broker lowers the risk of losing requests on failures, but **does not automatically guarantee exactly-once side effects**. Even when Spring Batch metadata prevents re-running an already-completed `StepExecution`, failure windows around DB commits, external APIs, and message ACKs still require testing.

## 11. What happens when two workers receive the same request?

In an at-least-once system, a request can be redelivered if a consumer dies before ACKing. For example:

```text
T1 Manager created StepExecution ID=1307, status STARTING
T2 Broker delivers request to Worker A
T3 Worker A starts running StepExecution
T4 Worker A writes several chunks, updates checkpoint
T5 Worker A loses connection before ACK
T6 Broker redelivers the same request to Worker B
```

You must examine what state `StepExecution` is in and whether the worker handler is permitted to run it at T6. `JobExplorer`/`JobRepository` provides metadata to evaluate, yet you should not **assume contention can never happen** when two processes observe an in-progress request. In particular, external services outside the DB may already have received side effects not yet reflected in checkpoints.

Countermeasures:

- Choose a consumer topology ensuring **each message goes to one consumer per delivery**, avoiding fanout across multiple queues.
- Keep request IDs, step names, and `ExecutionContext` stable across redeliveries.
- Ensure workers never share stateful readers/writers across `StepExecution`s; use `@StepScope` for context-dependent beans.
- Maintain durable transactions and checkpoints alongside business-layer keys/idempotency.
- Test killing workers before commit, after commit, and before reply/ACK; reconcile actual records and side effects.
- Never manually update `BATCH_STEP_EXECUTION.STATUS` via SQL to “unlock” a stuck execution; use controlled restart/recovery procedures.

In a remote partitioning environment, the `COMPLETED` status of finished `StepExecution` instances usually allows the manager **not to re-dispatch those partitions** when restarting the same `JobInstance`. Still, the final outcome depends on whether `Partitioner` preserves stable partition names/ranges and on the job's restart policy.

## 12. Restarts and stability requirements

Partitions can finish at different times. If 15 out of 16 partitions are `COMPLETED` while the last one is `FAILED`, a proper restart prioritizes re-running **only the unfinished work** instead of reprocessing everything.

| Component | Must remain stable across restarts | If changed arbitrarily |
| --- | --- | --- |
| `JobInstance` | Identifying `JobParameters` and source snapshot/cutoff | Restart becomes a new job reading different data |
| Worker `Step` | Logical name `invoiceWorker` | Handler cannot find step bean; metadata mismatches |
| Partition keys | E.g. `partition00`, `partition01`, ... | Already-completed partitions are not recognized |
| `ExecutionContext` | ID bounds, file/resource, input version | Worker processes the wrong range |
| Reader checkpoint | Stable page/position and sort key | Missed or duplicated items |
| Writer side effects | Business keys/idempotency | Duplicates on worker/crash |
| Request/reply routing | Correlation and owning manager | Stale replies arrive at the wrong execution |

### Realistic recovery scenario

1. Manager starts `JobExecution A` and creates 16 partitions.
2. Workers complete 12 partitions, 3 are in progress, 1 fails with a DB error.
3. Manager dies. Some workers may continue and write status to the repository depending on process lifecycle.
4. Operator inspects final job/step status and evaluates running or stuck executions.
5. Once the system is in a safe restartable state, relaunch **the same `JobInstance`** using the matching identifying parameters.
6. Verify which partitions actually re-ran, and reconcile output and any leftover/stale messages.

This **does not mean** any “orphaned” `STARTED` execution is automatically safe to restart right after a crash: you need a procedure to determine whether workers are still alive and how the framework handles unfinished states. Never create concurrent duplicate job executions by tampering with metadata.

## 13. Managing worker counts and resources

In remote partitioning, there are **logical partition count** and **concurrently executing partition count**. These two numbers are distinct.

Suppose:

```text
Logical partitions (P):            64
Worker processes:                   4
Concurrent consumers/process:       2
Nominal concurrency (W):            8
```

At most roughly `min(P, W) = 8` partitions can run simultaneously if no other bottleneck applies. `gridSize=64` does not spin up 64 processes, does not force the broker to run 64 consumers, and does not prove the DB can serve 64 concurrent queries.

| Resource | Saturation signal | Typical decision to consider |
| --- | --- | --- |
| Worker CPU | High CPU, context switching/GC | Lower concurrency or scale CPU appropriately |
| JDBC pool | Rising pending connections, long acquire times | Check total cluster connections; don't just raise pool size blindly |
| Database | Lock waits, I/O, slow queries, high CPU | Optimize indexes/queries, partition ranges, transactions |
| Broker | Request queue backlog, growing unacked/message age | Tune consumer/prefetch counts, verify ACKs and retries |
| Metadata DB | Contention on `BATCH_*` as many partitions commit | Measure state persistence/repository polling and size DB |
| Remote API | 429s/timeouts, retry storms | Rate limiting, backoff, idempotency |

If partitions vary widely in cost, idle workers may wait on one “long-tail” partition; adjusting **partition granularity** (with the same logic and input) is often more effective than simply adding workers. Conversely, making partitions too tiny increases `StepExecution`, messaging, and metadata overhead.

## 14. Monitoring StepExecution from JobRepository

With remote partitioning, each partition has its own `StepExecution`. You can query:

```sql
SELECT STEP_EXECUTION_ID,
       STEP_NAME,
       STATUS,
       EXIT_CODE,
       READ_COUNT,
       WRITE_COUNT,
       COMMIT_COUNT,
       ROLLBACK_COUNT,
       START_TIME,
       END_TIME
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
```

Illustrative output:

```text
invoiceWorker:partition00  COMPLETED  READ=10000 WRITE=10000
invoiceWorker:partition01  COMPLETED  READ=9800  WRITE=9800
invoiceWorker:partition02  FAILED     READ=4600  WRITE=4200
invoiceWorker:partition03  STARTED    READ=7200  WRITE=7000
```

Actual names and counts depend on `Partitioner`, chunk, retry, and skip configurations. **Never treat `WRITE_COUNT` as sole proof** of committed business side effects if the writer calls APIs, emits events, or writes outside the transaction. Reconcile business IDs, checksums, or input snapshots.

Every worker log line should include `jobExecutionId`, `stepExecutionId`, `stepName`, `partitionKey` (derived from context/execution name if present), worker process name, and processing duration. On dashboards, track:

- Partition `COMPLETED/FAILED/STARTED` counts per `JobExecution`.
- Per-partition duration and p95/p99 partition duration.
- Request queue depth, unacked/redelivery counts, and reply latency (if using replies).
- DB active/pending connections, CPU, GC, and lock waits.
- Retry/rollback rates and missing/duplicate business keys after job completion.

**Do not use each `stepExecutionId` as a long-term metric label:** that creates high-cardinality time series explosion; keep fine-grained IDs in logs/traces and aggregate metrics by job/worker pool/status.

## 15. Common mistakes when configuring a message-driven worker step

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Broker has requests but workers never run | Inbound adapter points to wrong queue, no consumers created | Check consumer count, request channel wiring |
| Worker reports Step not found | `StepLocator` does not know `invoiceWorker` or name mismatches | Compare `StepExecutionRequest.stepName` with worker step bean |
| Handler reports StepExecution not found | Worker accesses a different repository/metadata not yet visible | Check `jobExecutionId`, `stepExecutionId`, and DB connection |
| Worker runs but reads the entire table | Reader does not use `stepExecutionContext` or lacks `@StepScope` | Log partition bounds, actual SQL, bean scope |
| Two workers write duplicate data | Overlapping partitions or duplicate messages/restarts | Check partition keys, ID ranges, idempotency |
| Manager waits forever even though worker is `COMPLETED` | Broken reply channel routing or misconfigured polling | Check reply vs. polling choice, broker, and repository |
| Worker finishes but reply fails to deserialize | Mismatched converter/headers/versions | Check serialization, payload types, and DLQ |
| Adding workers lowers throughput | DB/pool/broker saturated | Measure CPU, connection waits, queue depth, locks |
| Restart re-runs already-completed partitions | Changed partition names, different job parameters, policy forces re-run | Compare old and new JobInstance/StepExecution |
| Step `FAILED` yet external API received the call | Non-transactional side effect | Idempotency keys/outbox, reconciliation |
| Queue accumulates failed messages | Unbounded retry/requeue, poison messages | Retry caps, DLQ, schema errors, and runbook |

## 16. Integration testing and failure injection

A lab setup should include **a real broker**, a shared repository, a manager, and at least two worker processes. Do not just wire two `DirectChannel`s in one JVM and conclude correctness under disconnects and restarts.

1. **Baseline:** split 1,000 invoices into 10 non-overlapping partitions; run 1 worker and verify all 1,000 records.
2. **Parallel workers:** scale to 2 then 4 consumers keeping input and partitioning identical; measure throughput, CPU, and connection waits.
3. **Verify StepLocator:** send a request with a bad stepName in a test environment; ensure the system fails cleanly without running another step.
4. **Verify context:** check minId/maxIdExclusive on every `StepExecution`, and use SQL to verify zero missing/duplicate primary keys.
5. **Mid-run DB failure:** force one partition to fail after several chunk commits; observe metadata, retries, and restart.
6. **Worker crash before commit:** ensure checkpoints/restarts do not lose records.
7. **Worker crash after business commit before reply/ACK:** verify redelivery/idempotency and final step status.
8. **Manager crash:** inspect completed partitions, pending/running partitions, and when restarting the same `JobInstance` is safe.
9. **Reply route down:** if using reply aggregation, temporarily block outbound replies and observe `JobRepository` state and manager waiting behavior.
10. **High load:** increase partition count and consumer count **in separate experiments**, identifying saturation points for broker, DB, and metadata.

### Mandatory invariants

```text
Input unique business IDs    = 1,000
Output business IDs expected = 1,000
Missing IDs                  = 0
Duplicate business effects   = 0
Unexpected partition overlap = 0
Manager job status           = COMPLETED (after successful recovery)
```

Checking `StepExecution` and metadata is a **necessary condition**, but business records and external non-DB effects are the ultimate source of truth for a batch job.

## 17. When should you choose a message-driven worker step?

| Question | If the answer is “yes” | Architecture direction |
| --- | --- | --- |
| Can data be split into independent ranges by PK, tenant, file, or shard? | Yes | Remote partitioning is a candidate |
| Can workers directly access the data source and shared metadata? | Yes | A message-driven worker step fits well |
| Can only one manager read the source while workers just process items from it? | Yes | Consider remote chunking |
| Are multiple business steps independent, each processing a different dataset? | Yes | Parallel steps or separate jobs may be simpler |
| Are database resources already saturated before scaling workers? | Yes | Optimize DB/queries/partitions first; more workers may backfire |
| Are strict external side-effect consistency, retries, and restarts required? | Yes | Design idempotency/transactions before raising concurrency |

**Messaging is only an orchestration tool.** Worker correctness still depends on input splitting, transactions, checkpoints, thread safety, and resource limits. Sometimes local partitioning with `TaskExecutor` already meets your SLA and is simpler to operate than a broker and remote workers.

## 18. Self-check exercises

**Question 1.** The manager emits one `StepExecutionRequest`. Does the worker receive 10,000 items inside that message?

**Answer:** No. The request carries step and execution identifiers; the worker retrieves `ExecutionContext`, reads data within the partition range, and processes chunks inside the step.

**Question 2.** A worker process uses an isolated repository that does not contain `StepExecution ID=1307`. Will a message from the manager with that ID run?

**Answer:** Not under standard configuration. The worker needs access to the metadata created by the manager in a compatible `JobRepository`/`JobExplorer`.

**Question 3.** There are 64 logical partitions, 4 worker processes, each with one consumer. Can we guarantee 64 partitions run concurrently?

**Answer:** No. Nominal concurrency is only around 4 partitions at a time, depending further on broker behavior and infrastructure limits.

**Question 4.** The manager is configured to receive replies, but the worker omits `outputChannel`. Is the manager guaranteed to finish properly?

**Answer:** No. If the manager uses reply aggregation, a proper reply path must be provided; only when the manager uses repository polling can worker replies be omitted under the corresponding configuration.

**Question 5.** One partition is `COMPLETED`, and the broker redelivers that partition's `StepExecutionRequest`. Does this mean every side effect must run again?

**Answer:** No. The framework uses execution metadata to control processing/restarts and does not blindly re-run completed steps. Nevertheless, you must still test redeliveries, race states, and writer idempotency—especially for systems outside the DB.

**Question 6.** The `@StepScope` reader has parameters `minId` and `maxIdExclusive`, while `Partitioner` uses keys `minValue`/`maxValue`. What happens?

**Answer:** The reader will not receive the expected parameters and may fail during bean creation or read the wrong range. Keys in `ExecutionContext` and SpEL expressions must match exactly.

## 19. Reference documentation

- [Spring Batch 5.2 — Remote Partitioning in Spring Batch Integration](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration/sub-elements.html): manager, worker, reply aggregation, and repository polling.
- [Spring Batch 5.2 — Scaling and Parallel Processing / Partitioning](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): partitioner, partition handler, restarts, and worker step.
- [Spring Batch 5.2 API — RemotePartitioningWorkerStepBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/partition/RemotePartitioningWorkerStepBuilder.html): builder `inputChannel`, `outputChannel`, `stepLocator`.
- [Spring Batch 5.2 API — EnableBatchIntegration](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/config/annotation/EnableBatchIntegration.html): builder factories for remote partitioning and remote chunking.
- [Spring Batch 5.2 API — StepExecutionRequest](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/partition/StepExecutionRequest.html): `stepName`, `jobExecutionId`, `stepExecutionId`.
- [Spring Batch 5.2 API — StepExecutionRequestHandler](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/partition/StepExecutionRequestHandler.html): handles requests and returns `StepExecution`.
- [Spring Batch 5.2 API — MessageChannelPartitionHandler](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/partition/MessageChannelPartitionHandler.html): manager side sending requests and collecting results.
- [Spring Batch — ItemReader/ItemWriter](https://docs.spring.io/spring-batch/reference/readers-and-writers.html): readers/writers and checkpointing concerns.

**Takeaway:** A *message-driven worker step* is **a remote partitioning worker step triggered by `StepExecutionRequest`**. The manager creates `StepExecution` instances and contexts; the worker uses `StepExecutionRequestHandler`/`StepLocator` to resolve the step, execute its assigned range, and return or persist status. To scale safely, **keep step and partition names stable, split data without overlaps, use `@StepScope` properly, wire broker requests/replies or polling consistently, and test retries/restarts alongside business correctness**.
