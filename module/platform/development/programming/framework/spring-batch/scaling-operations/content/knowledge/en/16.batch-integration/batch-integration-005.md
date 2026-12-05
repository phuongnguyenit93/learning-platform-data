# StepExecutionRequestHandler in Spring Batch Integration

In **remote partitioning**, the manager splits the workload into partitions and assigns each partition to a worker in another JVM or machine. Rather than sending thousands of items in every message, the manager sends a **`StepExecutionRequest` containing the identifying details of an already-created `StepExecution`**. On the worker side, `StepExecutionRequestHandler` is the component connecting that message to Spring Batch's `Step` execution lifecycle.

This lesson belongs to the **Spring Batch Integration** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The focus is on how the handler resolves the right step, loads its execution context, executes it, and returns results; then extends to thread safety, retry/restart, broker delivery, bottleneck measurement, and ensuring data accuracy for large workloads. The APIs below follow **Spring Batch Integration 5.2.x**; when upgrading to another major version, re-verify method signatures and configuration.

## 1. Primary role: turning a message into a step execution

`StepExecutionRequestHandler` belongs to package `org.springframework.batch.integration.partition`. It is a **message endpoint** with a primary method:

```java
StepExecution handle(StepExecutionRequest request);
```

The handler is not an `ItemReader`, `ItemProcessor`, `ItemWriter`, or message broker. It is a coordinator that receives a request to execute **an existing `StepExecution`**, retrieves the corresponding object from metadata, and invokes the `Step` configured on the worker.

```mermaid
flowchart LR
    subgraph Manager["Manager application"]
        P["Partitioner"] --> SE["Create StepExecution + ExecutionContext"]
        SE --> O["Send StepExecutionRequest"]
    end
    O --> Q[("Request queue")]
    Q --> I["Worker inbound channel"]
    subgraph Worker["Worker application"]
        I --> H["StepExecutionRequestHandler.handle(...)"]
        H --> J["JobExplorer: look up StepExecution"]
        H --> L["StepLocator: look up Step bean"]
        J --> X["Step.execute(StepExecution)"]
        L --> X
        X --> R["Updated StepExecution"]
    end
    R --> RO["Reply channel (if used)"]
    RO --> QR[("Reply queue")]
    QR --> Manager
```

**One request corresponds to one partition execution**, not one chunk. The worker step can still process consecutive chunks in separate transactions. Input reading and checkpointing occur **inside the worker step**; the manager only partitions data and coordinates.

## 2. What fields does StepExecutionRequest have?

In Spring Batch 5.2, `StepExecutionRequest` is a `Serializable` class with constructor:

```java
new StepExecutionRequest(
    String stepName,
    Long jobExecutionId,
    Long stepExecutionId
);
```

Example:

```java
import org.springframework.batch.integration.partition.StepExecutionRequest;

StepExecutionRequest request = new StepExecutionRequest(
        "invoiceWorker",  // Step bean name that the worker can locate
        8201L,            // JobExecution ID
        8357L             // Partition's StepExecution ID
);

System.out.println(request.getStepName());        // invoiceWorker
System.out.println(request.getJobExecutionId());  // 8201
System.out.println(request.getStepExecutionId()); // 8357
```

| Field | Meaning | What happens if wrong? |
| --- | --- | --- |
| `stepName` | Name of the **worker Step definition** to execute | `StepLocator` cannot find the bean or resolves the wrong step |
| `jobExecutionId` | ID of the job run the partition belongs to | `JobExplorer` cannot find or match the right execution |
| `stepExecutionId` | Partition's execution ID created by the manager | Unable to load the right `ExecutionContext` / state |

Crucially, `StepExecutionRequest` **does not carry the entire `ExecutionContext` or list of items**. The manager already created the `StepExecution` and saved the context to the shared `JobRepository` before the worker handles the request.

Example data in the repository:

```text
JobExecution ID   = 8201
StepExecution ID  = 8357
StepExecution name = invoiceWorker:partition03
StepExecutionContext:
  minId           = 300000
  maxIdExclusive  = 400000
  snapshotId      = billing-2026-11-26
```

`stepName` in the request may be `invoiceWorker` while `StepExecution` has a suffix `:partition03`. Those are two distinct concepts: **the `Step` bean name to execute** and **the specific partition execution name**.

## 3. Three contracts the handler must have configured properly

In Spring Batch Integration 5.2, this class has a no-arg constructor and two important setters:

```java
void setStepLocator(StepLocator stepLocator);
void setJobExplorer(JobExplorer jobExplorer);
StepExecution handle(StepExecutionRequest request);
```

### 3.1. StepLocator: resolving the step definition

`StepLocator` takes the name `invoiceWorker` and returns the `Step` bean. With `BeanFactoryStepLocator`, lookup relies on `Step` beans in the worker's Spring `BeanFactory`.

If a request contains `stepName="invoiceWorker"` while the worker only defines a `paymentWorker` bean, the handler cannot run it properly. In environments with multiple job types, restrict the list of steps a worker group is permitted to execute; **a message arriving from the broker should not be treated as unconditionally trusted merely because its payload deserializes**.

### 3.2. JobExplorer: looking up the created partition metadata

`JobExplorer` can load `StepExecution` via:

```java
StepExecution existing = jobExplorer.getStepExecution(
        request.getJobExecutionId(),
        request.getStepExecutionId()
);
```

The returned object must include the partition's `ExecutionContext`, as well as information linking to `JobExecution`. If the worker points to **a different metadata database** than the manager, the IDs in the request will not be found even when the request queue works normally.

### 3.3. Step.execute: running business logic and recording state

The handler passes `StepExecution` to the resolved `Step` bean. The step body opens the reader, processes items/chunks, invokes the writer, commits/checkpoints, and updates metadata via `JobRepository`. The return value of the handler is **`StepExecution`**, containing `BatchStatus`, `ExitStatus`, and counters—not `ChunkResponse`.

**Responsibility boundary:** `StepExecutionRequestHandler` **does not create new partitions**, does not compute data ranges itself, and does not combine external side effects into a shared transaction with the broker. Nor is it a `JobLauncher` creating a new `JobInstance` for every message received.

## 4. Step-by-step request processing flow

A normal flow can be understood as follows:

```mermaid
sequenceDiagram
    participant M as Manager
    participant JR as JobRepository
    participant B as Broker
    participant H as StepExecutionRequestHandler
    participant S as Worker Step
    M->>JR: Create partition StepExecution + ExecutionContext
    M->>B: StepExecutionRequest(name, jobId, stepId)
    B->>H: Deliver request
    H->>JR: JobExplorer.getStepExecution(jobId, stepId)
    JR-->>H: StepExecution and ExecutionContext
    H->>H: StepLocator.getStep(name)
    H->>S: execute(stepExecution)
    S->>JR: Commit/checkpoint + status
    S-->>H: Completed/Failed
    H-->>B: StepExecution reply (if configured)
    B-->>M: Manager collects reply or polls repository
```

**General flow**:

1. The manager creates an `ExecutionContext` for each partition, such as non-overlapping primary key ranges.
2. `JobRepository` persists `StepExecution` metadata before the manager dispatches requests.
3. The broker delivers a request to an eligible worker consumer.
4. The message converter restores the payload into `StepExecutionRequest`; a deserialization failure can halt the flow **before `handle(...)` is even invoked**.
5. The handler uses `JobExplorer` and `StepLocator` to run the step with the stored metadata.
6. The step updates status and chunk contributions in metadata.
7. The handler returns `StepExecution`; Spring Integration routes the reply if configured.
8. The manager aggregates results via **reply aggregation** or **repository polling**.

Do not infer that broker ACK, handler success return, and business DB commit **always occur inside the same transaction**. Inspect your specific listener container and transaction manager policies.

## 5. Standard configuration: using RemotePartitioningWorkerStepBuilder

In a Spring Batch application, the standard approach is letting the builder create and wire the IntegrationFlow that invokes `StepExecutionRequestHandler`. You do not need to hand-write an endpoint for every worker.

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.integration.config.annotation.EnableBatchIntegration;
import org.springframework.batch.integration.partition.RemotePartitioningWorkerStepBuilderFactory;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.channel.DirectChannel;
import org.springframework.messaging.MessageChannel;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
@EnableBatchIntegration
class RemoteInvoiceWorkerConfiguration {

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
            @Qualifier("invoiceReader") ItemReader<Invoice> reader,
            @Qualifier("invoiceProcessor") ItemProcessor<Invoice, Invoice> processor,
            @Qualifier("invoiceWriter") ItemWriter<Invoice> writer,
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

The example above assumes the application defines `record Invoice(long id, BigDecimal amount) {}`, the processing beans `invoiceReader`/`invoiceProcessor`/`invoiceWriter`, and batch infrastructure. It **does not yet connect to RabbitMQ/JMS**. Two additional adapters are needed to connect `workerRequests` to the broker request destination, and `workerReplies` to the broker reply destination.

`@EnableBatchIntegration` provides factories for Spring Batch Integration, including `RemotePartitioningWorkerStepBuilderFactory`. When using the builder, the handler and IntegrationFlow for request/reply handling are configured while building the worker step; **do not register another handler consuming from that same channel**, or a request may be routed twice or consumer behavior may become indeterminate.

### 5.1. Default StepLocator of the builder

`RemotePartitioningWorkerStepBuilder` uses `BeanFactoryStepLocator` backed by `BeanFactory` unless you specify another `StepLocator`. The `Step` bean name must match the `stepName` sent by the manager.

### 5.2. Omitting replies in polling mode

If `outputChannel` is omitted, the worker builder can use `NullChannel`, which is appropriate when **the manager polls `JobRepository`** to track worker status. If the manager is waiting for reply aggregation while the worker silently sends to `NullChannel`, the job can stall or time out.

## 6. Manual configuration to understand StepExecutionRequestHandler

When deeper control is required (such as endpoint control, logging, or routing), you can configure the handler and IntegrationFlow manually. The snippet below demonstrates the class's direct APIs:

```java
import org.springframework.batch.core.explore.JobExplorer;
import org.springframework.batch.core.step.StepLocator;
import org.springframework.batch.integration.partition.BeanFactoryStepLocator;
import org.springframework.batch.integration.partition.StepExecutionRequestHandler;
import org.springframework.beans.factory.BeanFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.messaging.MessageChannel;

@Configuration
class ManualRequestHandlerConfiguration {

    @Bean
    StepLocator workerStepLocator(BeanFactory beanFactory) {
        BeanFactoryStepLocator locator = new BeanFactoryStepLocator();
        locator.setBeanFactory(beanFactory);
        return locator;
    }

    @Bean
    StepExecutionRequestHandler partitionRequestHandler(
            JobExplorer jobExplorer,
            @Qualifier("workerStepLocator") StepLocator locator) {
        StepExecutionRequestHandler handler =
                new StepExecutionRequestHandler();
        handler.setJobExplorer(jobExplorer);
        handler.setStepLocator(locator);
        return handler;
    }

    @Bean
    IntegrationFlow executePartitionRequestFlow(
            @Qualifier("workerRequests") MessageChannel requests,
            @Qualifier("workerReplies") MessageChannel replies,
            StepExecutionRequestHandler handler) {
        return IntegrationFlow.from(requests)
                .handle(handler, "handle")
                .channel(replies)
                .get();
    }
}
```

With manual configuration, the actual `Step` bean must be declared separately via `StepBuilder` with `JobRepository`/`PlatformTransactionManager`—for instance, `invoiceWorker`; channels must also exist and be connected to the broker. **Pick only one wiring approach:** either the builder **or** the manual flow for the same request destination/step—do not enable both as two competing consumers.

`IntegrationFlow.handle(handler, "handle")` routes the payload to `handle(StepExecutionRequest)`. That method is annotated with `@ServiceActivator` in the API, so Spring Integration can use it as an endpoint. The return value is `StepExecution` for forwarding to the reply channel.

**Version note:** in the **5.2.x** API, the handler uses `setJobExplorer(...)`; do not copy examples from the **6.x** API where setters changed (such as `setJobRepository(...)`). Keep Spring Batch and Spring Batch Integration dependencies aligned on the same version line.

## 7. Mandatory prerequisites for the handler to work properly

| Prerequisite | Why is it needed? | How to verify |
| --- | --- | --- |
| Manager and worker agree on `StepExecutionRequest` contract | Payload must decode into the expected object/fields | Test converters through a real broker |
| `stepName` is found by `StepLocator` | Handler needs the `Step` bean to execute | List `Step` beans, compare with name sent by manager |
| `JobExplorer` sees `StepExecution` | Handler must read persisted metadata | Query IDs against the manager's shared repository |
| `ExecutionContext` contains keys expected by the reader | Worker must read its exact data slice | Log keys/range bounds, test multiple partitions |
| Worker has access to source DB/file/API | Request does not carry all items | Verify credentials/network/schema |
| Reader/writer do not share racing state | Workers may execute concurrently | Use `@StepScope`, idempotent writers, test concurrently |
| Manager and worker agree on result aggregation mode | Avoid manager waiting for replies that never arrive | Verify reply channel or polling |
| Broker has clear ACK/retry/DLQ | Failed messages may be redelivered | Test crashes and poison messages |

### 7.1. StepScope example reading by primary key range

The manager can write `minId` and `maxIdExclusive` into each partition context. The worker's reader bean uses SpEL:

```java
import javax.sql.DataSource;
import java.util.Map;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcPagingItemReader;
import org.springframework.batch.item.database.Order;
import org.springframework.batch.item.database.builder.JdbcPagingItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

@Bean("invoiceReader")
@StepScope
JdbcPagingItemReader<Invoice> invoiceReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['minId']}") Long minId,
        @Value("#{stepExecutionContext['maxIdExclusive']}") Long maxIdExclusive) {

    if (minId == null || maxIdExclusive == null || minId >= maxIdExclusive) {
        throw new IllegalArgumentException("Invalid partition range");
    }

    return new JdbcPagingItemReaderBuilder<Invoice>()
            .name("invoiceReader")
            .dataSource(dataSource)
            .selectClause("SELECT id, amount")
            .fromClause("FROM invoices")
            .whereClause("WHERE id >= :minId AND id < :maxId")
            .parameterValues(Map.of("minId", minId, "maxId", maxIdExclusive))
            .sortKeys(Map.of("id", Order.ASCENDING))
            .rowMapper((rs, rowNum) ->
                    new Invoice(rs.getLong("id"), rs.getBigDecimal("amount")))
            .pageSize(200)
            .build();
}
```

This is a **method inside a `@Configuration` class**, not a standalone Java file. You need to define `Invoice` and separate processor/writer beans to run end-to-end. The half-open interval `[minId, maxIdExclusive)` avoids overlapping ranges between adjacent partitions, provided `Partitioner` emits matching values.

**Do not use `@StepScope` expecting it to “create a separate reader per thread” within a single `StepExecution`.** This scope creates a bean per step execution; in remote partitioning, each partition has its own execution, so it fits well. If a worker step itself is multi-threaded, that scoped reader must still be evaluated for thread safety.

## 8. Handler is not a JobLauncher and does not create JobExecution

Suppose the broker holds this message:

```text
StepExecutionRequest(
    stepName="invoiceWorker",
    jobExecutionId=8201,
    stepExecutionId=8357
)
```

This is **not** a command to “start a new invoiceWorker job.” `StepExecutionRequestHandler` operates on an execution already created and lookable by the manager. To run a brand-new `JobInstance`, the orchestration system must use a job-launching mechanism (`JobLauncher`, `JobOperator`, or an appropriate scheduler), rather than fabricating requests with arbitrary IDs.

If the handler cannot find the execution:

- The manager may not have committed metadata yet, sent the wrong ID, or the request was left over from an old system.
- The worker may be pointing to the wrong data source/`JobRepository`, wrong schema, or lacking permissions.
- The payload may have been altered or deserialized into the wrong type.

Never work around this by **manually inserting a row into `BATCH_STEP_EXECUTION`** from the worker to match the received ID; that breaks relationships with the job, context, and checkpoints. Fix the execution-creation flow and metadata source instead.

## 9. Return value is StepExecution, not “OK”

After `handle(...)`, the returned `StepExecution` carries far more information than a boolean flag:

| Group | Examples | Meaning |
| --- | --- | --- |
| Identity | `getId()`, `getStepName()`, `getJobExecutionId()` | Match result to the assigned partition |
| Status | `getStatus()`, `getExitStatus()` | Distinguish `COMPLETED`, `FAILED`, `STOPPED`, custom exit codes |
| Counters | `getReadCount()`, `getWriteCount()`, `getSkipCount()` | Compute processing totals and diagnostics |
| Transactions | `getCommitCount()`, `getRollbackCount()` | Understand checkpoints and errors |
| Timing | `getStartTime()`, `getEndTime()` | Measure duration and bottlenecks |
| Context | `getExecutionContext()` | Partition bounds and restart state |

For **reply aggregation**, the manager uses the workers' `StepExecution` results to determine the manager step's status. For **repository polling**, the manager checks the persisted `StepExecution` statuses rather than necessarily waiting for a reply message from workers.

**Do not use `WRITE_COUNT` as sole proof of external non-database side effects**. A worker might send an email or publish an event before the transaction/chunk metadata commits; if it crashes and retries, external effects can be duplicated even when final metadata looks clean.

## 10. Reply aggregation vs. repository polling

| Criterion | Reply aggregation | Repository polling |
| --- | --- | --- |
| Result reporting path | Worker sends `StepExecution` to reply channel | Manager periodically queries `JobRepository` |
| Worker setup | Needs output channel to broker/manager | Can omit output channel; builder uses `NullChannel` |
| Result latency | Potentially low if broker and consumers are healthy | Depends on polling interval and DB |
| Specific failure modes | Lost replies, wrong manager, converter/header failures | DB polling load, timeouts, stuck steps |
| Observability | Reply queue depth/latency + repository | Metadata status/last update + DB load |

If a worker is `COMPLETED` and updated the repository while the reply fails, **a manager using reply aggregation can keep waiting**. Conversely, repository polling requires ensuring the manager sees fresh metadata and sets a sensible timeout.

When running **multiple manager instances**, do not let all instances consume from one shared reply queue assuming correlation alone delivers replies to the right place. The broker might deliver A's reply to B; if B mistakenly ACKs it, A can lose its reply. Use consistent destinations/routing/ownership and handling for stale replies when managers restart.

## 11. Duplicate requests, redelivery, and races between workers

The broker can **redeliver the same `StepExecutionRequest`** if a worker crashes before ACK or the network drops. Example:

```mermaid
sequenceDiagram
    participant B as Broker
    participant A as Worker A
    participant DB as Database
    participant C as Worker B
    B->>A: request stepExecutionId=8357
    A->>DB: Process chunks, write data
    DB-->>A: Commit succeeds
    Note over A: Worker A dies before ACK/reply
    B->>C: Redeliver same request
    C->>DB: Read StepExecution and evaluate state
    Note over C: Must control duplicates, state, and side effects
```

`JobExplorer` helps the handler **check execution state** (in the 5.2 API, the setter Javadoc explicitly notes checking completion). However, that does not replace transactional duplicate guards when **two workers race** or when one worker already committed a side effect before updating metadata.

Dangerous windows:

1. Worker A commits business DB changes but hasn't ACKed the request → broker redelivers.
2. Worker A is actually still running, while the broker redelivers to B due to a connection drop → the same partition risks concurrent processing.
3. Worker sends reply successfully while manager crashes before receiving it → stale reply arrives late after restart.
4. Writer calls a payment service/API outside the DB transaction → Spring Batch rollback does not revert external effects.

Safeguards:

- Business keys/unique constraints or deduplication inside the same transaction as writes.
- Partition contexts with **non-overlapping** bounds that stay stable across restarts.
- Explicitly configured broker ACKs, retries/backoff, dead-letter queues, and consumer concurrency.
- Never manually force a `COMPLETED` `StepExecution` to re-run by editing metadata via SQL.
- For non-DB side effects, require idempotency keys or a transactional outbox/equivalent design.
- Build real crash tests before/after commit, before reply, and before ACK.

**You cannot conclude exactly-once** simply because the handler checks `StepExecution` status. It orchestrates execution; business correctness must be proven separately.

## 12. Restarts: preserving StepName, partition keys, and input data

A failed `JobInstance` can be restarted as a new `JobExecution`. In partitioning, **already-completed partitions normally do not need to run again**, while failed/incomplete ones resume according to saved state.

| Property | Must remain stable or intentionally managed | Consequence if broken |
| --- | --- | --- |
| Identifying `JobParameters` | Keep same `JobInstance` on restart | Launches a new job instead of resuming |
| Worker `stepName` | `Step` bean with the exact name referenced by manager | `StepLocator` cannot find it |
| Partition keys | `partition00`, `partition01`, ... assigned stably | Cannot match prior results |
| `ExecutionContext` | `minId`, `maxIdExclusive`, file/resource, snapshot | Missed, duplicated, or shifted ranges |
| Reader/writer state | Persist checkpoints and manage resource lifecycle properly | Restart resumes at the wrong offset |
| Broker requests/replies | Route and correlate by execution | Stale messages misapplied, lost replies |
| Business idempotency | Durable business keys across executions | Duplicate data/payouts/events |

### A restart example

```text
Run A:
  invoiceWorker:partition00  COMPLETED
  invoiceWorker:partition01  COMPLETED
  invoiceWorker:partition02  FAILED
  invoiceWorker:partition03  COMPLETED

Restart same JobInstance:
  COMPLETED partitions: normally skipped
  partition02: re-executed according to metadata/checkpoint
```

Do not assume every `STARTED` partition left hanging after a crash is immediately safe to restart: the old worker may still be running. Operators must verify live processes, metadata state, and recovery policies before launching a new execution to prevent concurrent writes to the same data slice.

## 13. Layer-by-layer error handling

| Layer | Example error | When does it occur? | Remediation |
| --- | --- | --- | --- |
| Broker transport | Connection failure, queue missing | Before request reaches worker | Bounded retries, publisher confirms, alerts |
| Deserialization | Payload is not `StepExecutionRequest` | Before handler is invoked | Converters/allowlist, quarantine/DLQ, schema checks |
| `JobExplorer` | Step execution ID not found | Handler queries metadata | Check shared repository, IDs, job lifecycle |
| `StepLocator` | `NoSuchStepException` / bean name mismatch | Handler resolves `Step` | Align step names and application context |
| Step execution | DB error, processor/writer exception | Inside `Step.execute` | Controlled transaction/retry/skip policies |
| Reply transport | Worker finishes but reply never reaches manager | After step completes | Reply queue/correlation, consider polling if fitting |
| Restart | Old worker still running, new worker re-runs | After crash/timeout | Reconciliation, ownership, and idempotency |

**Note:** transport/deserialization errors can occur **outside** the `StepExecution` scope, so `BATCH_STEP_EXECUTION.EXIT_MESSAGE` is not always the first place you will see the exception. Also check listener container logs, Spring Integration error channels, and the broker DLQ.

## 14. Real-world observability: finding which handler ran which partition

Every worker log should carry at least `jobExecutionId`, `stepExecutionId`, `stepName`, `workerInstance`, and duration. `StepExecutionRequest.toString()` can help during debugging, but never rely on `toString()` output as a durable correlation contract.

Example structured application log:

```text
event=partition_request_received
jobExecutionId=8201
stepExecutionId=8357
stepName=invoiceWorker
workerInstance=worker-03

event=partition_execution_finished
jobExecutionId=8201
stepExecutionId=8357
status=COMPLETED
readCount=100000
writeCount=100000
durationMs=18200
```

Query `JobRepository`:

```sql
SELECT STEP_EXECUTION_ID,
       JOB_EXECUTION_ID,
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

From this you can spot a partition staying `STARTED` too long or `FAILED` while other partitions are `COMPLETED`. To find the **root cause**, correlate `stepExecutionId` with worker exceptions, broker redeliveries, and DB metrics.

Do not attach `stepExecutionId` as a long-lived label on every metric when partition/job counts are high; keep it in logs/traces and aggregate metrics by job, step type, worker pool, and status.

## 15. Performance: is the handler a bottleneck?

`StepExecutionRequestHandler` is normally invoked **only once per partition execution**, while most time is spent in the reader, processor, writer, DB, or APIs. However, creating tens of thousands of tiny partitions can make messaging, metadata lookup, and step-initialization overhead significant.

Suppose:

```text
Total input rows:                2,000,000
Partition count:                      200
Average rows/partition:            10,000
Worker processes:                      5
Concurrent consumers/worker:           2
Nominal concurrency:                  10
```

Not all 200 partitions run at once. With 5 processes × 2 consumers, nominal concurrency is around 10, further constrained by the broker, DB pool, and workload.

Measure each segment:

1. **Request latency:** from manager publish to worker inbound receipt.
2. **Metadata lookup time:** `JobExplorer` loading `StepExecution`/context.
3. **Step execution duration:** reader/processor/writer, DB transactions, checkpoints.
4. **Reply latency:** from worker completion to manager receipt, or polling visibility lag.
5. **Queue depth, unacked counts, redeliveries,** and converter errors.
6. **CPU/GC, DB connection waits, lock contention,** and validly committed business IDs.

If metadata lookup dominates, consider reducing overly tiny partitions or tuning the metadata DB and indexing; **never modify the handler to skip metadata lookups**, as that is the foundation of restarts and correlation.

| Observation | Possible diagnosis | Improvement direction |
| --- | --- | --- |
| Request queue piles up, worker CPU idle | Adapter/converter or consumer count limit | Check broker, listener concurrency |
| Handler receives quickly but metadata query is slow | Repository DB/pool bottleneck | Tune pool/DB and partition count |
| Business DB CPU/locks high | Data hotspot/SQL/indexes | Optimize queries and non-overlapping partitions |
| Workers finish fast while manager stalls | Reply path/poll interval | Choose proper routing/polling, measure pending |
| More workers do not raise throughput | Shared DB/API bottleneck or partition skew | Measure saturation and skew |
| Workers repeatedly receive the same execution ID | Unstable ACK/requeue/restart handling | Check broker, idempotency, and crash handling |

## 16. Security: do not accept arbitrary StepExecutionRequests

A request has the power to **trigger a step installed inside the worker**. It is therefore an active execution command, not passive read-only data.

- Restrict **publish permissions on the request queue** to authorized manager apps; use appropriate TLS and ACLs.
- If multiple worker groups exist, constrain `StepLocator` so it only exposes steps allowed for that group.
- Validate that request IDs belong to a valid job/execution and permitted workflow state; never blindly trust `stepName` or IDs from untrusted sources.
- Never enable unrestricted native Java deserialization on queues exposed to untrusted publishers; use safe converters, type allowlists, and patched library versions.
- Bound message size, request rates, and retries to avoid overwhelming the DB/workers.
- Never log sensitive data inside `ExecutionContext`, raw messages, or DLQs without protection policies.

The handler and `JobExplorer` are **not a complete authorization mechanism**. In high-security environments, enforce checks before messages reach the handler and verify metadata/data access in workers.

## 17. Intentional integration testing

A useful lab uses **one manager, two worker processes, a real broker, and a shared `JobRepository`**. Split 1,000 invoices into 10 non-overlapping partitions. Verify:

1. **Happy path:** 10 valid requests distributed, 10 `StepExecution`s `COMPLETED`, and all 1,000 business IDs processed.
2. **Invalid stepName:** send a request with a non-existent step name in a test environment; verify a controlled lookup error without running any other step.
3. **Invalid stepExecutionId:** handler cannot find metadata; check logs/error channel/DLQ and ensure no fake execution is synthesized.
4. **Mismatched context:** manager sets `minValue` while reader expects `minId`; verify the worker fails clearly rather than reading the entire table.
5. **Out-of-order completion:** workers finish partition 4 before partition 3; manager still aggregates status/metrics correctly.
6. **Duplicate request:** redeliver the same request after completion; verify version behavior and zero duplicated side effects.
7. **Crash before commit:** kill a worker mid-chunk; verify per-partition checkpoints and restarts.
8. **Crash after business commit before broker ACK:** test redelivery, deduplication, and zero duplicate records.
9. **Lost reply:** if using aggregation, sever the reply path; if using polling, verify the manager's ability to observe the repository.
10. **Load scaling:** keep dataset and partition counts fixed while testing worker concurrency 1/2/4/8; record throughput, DB connections, and tail latency.

### Evaluation invariants

```text
Input distinct invoice IDs     = 1,000
Output distinct invoice IDs    = 1,000
Missing invoice IDs            = 0
Duplicate business side effects = 0
Overlapping partition ranges    = 0
Final JobExecution status       = COMPLETED (after valid recovery)
```

Do not declare success based solely on `JobExecution=COMPLETED` or `WRITE_COUNT=1000`. Non-transactional side effects and missing/duplicate IDs must be reconciled against the input dataset.

## 18. Self-check exercises

**Question 1.** The request only contains `stepName`, `jobExecutionId`, and `stepExecutionId`. Where does the worker get `minId`/`maxIdExclusive`?

**Answer:** From the `ExecutionContext` belonging to the `StepExecution` saved in `JobRepository`, loaded via `JobExplorer`. The request does not need to embed the full item list.

**Question 2.** Can you send a `ChunkRequest` to `StepExecutionRequestHandler`?

**Answer:** No. `ChunkRequest` belongs to the **remote chunking** protocol; this handler expects `StepExecutionRequest` from **remote partitioning**.

**Question 3.** Does the Spring Batch 5.2 handler have `setJobExplorer(...)` or `setJobRepository(...)`?

**Answer:** In the 5.2.x API, `setJobExplorer(...)`. Check Javadoc if the codebase uses another major version.

**Question 4.** The worker is `COMPLETED` yet the manager is still waiting for replies. Does that definitely mean the handler never processed the request?

**Answer:** No. The step may have updated the repository while the reply route/converter failed, or the manager is waiting on a misconfigured aggregation setup.

**Question 5.** The broker redelivers a request after a DB commit. Since the handler checks step status, can you skip all idempotency in the writer?

**Answer:** No. Failure windows exist between commit, metadata, reply, and ACK; non-transactional external side effects can also re-run.

**Question 6.** The manager assigns 100 partitions, and the cluster has 4 worker processes × 2 consumers. Will 100 `StepExecution`s automatically run concurrently?

**Answer:** No. Nominal concurrency is around 8 executions at a time, further subject to resource/queue and worker policies.

## 19. Reference documentation

- [Spring Batch 5.2.2 API — StepExecutionRequestHandler](https://docs.spring.io/spring-batch/docs/5.2.2/api/org/springframework/batch/integration/partition/StepExecutionRequestHandler.html): `handle`, `setStepLocator`, `setJobExplorer`, and `@ServiceActivator`.
- [Spring Batch 5.2.2 API — StepExecutionRequest](https://docs.spring.io/spring-batch/docs/5.2.2/api/org/springframework/batch/integration/partition/StepExecutionRequest.html): constructor and three identifying fields.
- [Spring Batch 5.2 API — JobExplorer](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/explore/JobExplorer.html): reading `StepExecution` and context from the repository.
- [Spring Batch 5.2 API — BeanFactoryStepLocator](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/partition/BeanFactoryStepLocator.html): looking up `Step` beans by name.
- [Spring Batch 5.2 API — RemotePartitioningWorkerStepBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/partition/RemotePartitioningWorkerStepBuilder.html): configuring request/reply flows and `NullChannel` mode.
- [Spring Batch 5.2 — Remote Partitioning](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration/sub-elements.html): manager/worker, Spring Integration, and execution outcomes.
- [Spring Batch — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): partitioning, restarts, and architectural selection.

**Takeaway:** `StepExecutionRequestHandler` is **the bridge between `StepExecutionRequest` on a message channel and `Step.execute(StepExecution)` in remote partitioning**. Keep `stepName` aligned, point `JobExplorer` to shared metadata, ensure `StepLocator` resolves worker beans, partition data without overlaps, align reply/polling modes, and thoroughly test redelivery and restarts. The handler ensures **the assigned partition executes**; correctness of **transactions and business side effects** must still be designed and verified separately.
