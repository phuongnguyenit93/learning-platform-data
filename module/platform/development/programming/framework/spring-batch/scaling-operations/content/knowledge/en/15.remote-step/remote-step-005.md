# Spring Integration Flow for a Worker in Spring Batch

## Lesson Objectives

In **remote partitioning**, the manager splits a Spring Batch step into multiple work units. A worker running in a separate JVM process must receive a request, resolve the right `StepExecution`, execute the worker step, persist status, and reply with the outcome. A **Spring Integration flow** is one way to connect the inbound request channel, the Spring Batch handler, and the outbound reply channel to a message broker.

This lesson belongs to the **Remote Step** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The topic focuses on **designing the worker-side flow**, from message contracts to receiving inputs via `ExecutionContext`, communication failures, retry/restart, and operations. Concurrency, thread safety, read/write performance, and multi-JVM scaling are examined in the context of large data workloads.

After this lesson, you will be able to:

- Describe the path of a remote partition request from the manager to the worker and back with a result.
- Understand the roles of `StepExecutionRequestHandler`, `JobExplorer`, `StepLocator`, `JobRepository`, and Spring Integration channels.
- Build a **worker IntegrationFlow** consisting of inbound request -> handling `StepExecutionRequest` -> outbound reply.
- Distinguish the **partition orchestration channel** from the **item/chunk channel** of remote chunking.
- Build a worker step that receives its data range via `@StepScope` and `stepExecutionContext`.
- Identify what must be verified regarding serialization, ack, redelivery, timeouts, transactions, data correctness, and restarts.
- Measure worker counts, throughput, message latency, and DB load before scaling up.

## 1. What Problem Does the Worker Integration Flow Solve?

A Spring Batch `Step` does not automatically run on another JVM just because we increase the replica count. With remote partitioning, the system needs **a protocol to execute work units remotely**.

The manager side does three main things:

1. Uses a `Partitioner` to create named partitions with dedicated `ExecutionContext`s.
2. Creates/records `StepExecution`s for those work units via Spring Batch's mechanism.
3. Uses a partition handler and communication channel to ask workers to execute work units and monitors results.

The worker side does the following:

1. Receives a request message from the transport.
2. Routes the request to the Spring Batch handler.
3. From the request, looks up `StepExecution` metadata and the matching `Step` definition.
4. Invokes the worker step, runs `ItemReader`/`ItemProcessor`/`ItemWriter`, and commits/checkpoints.
5. Sends a response or makes status available via the appropriate orchestration mechanism.

~~~mermaid
sequenceDiagram
    participant M as Manager JVM
    participant J as JobRepository
    participant Q as Message broker
    participant I as Worker IntegrationFlow
    participant H as StepExecutionRequestHandler
    participant D as Business DB

    M->>J: Create StepExecution and ExecutionContext
    M->>Q: Send StepExecutionRequest
    Q->>I: Inbound adapter receives request
    I->>H: handle(request)
    H->>J: JobExplorer looks up StepExecution
    H->>H: StepLocator locates worker step
    H->>D: Step reads / processes / writes
    H->>J: Step updates metadata / checkpoint
    H-->>I: StepExecution result
    I->>Q: Outbound adapter sends reply
    Q-->>M: Manager receives or reconciles status
~~~

This is a **logical diagram**, not an atomic transactional contract across DB and broker. Detailed update ordering, reply waiting, and how the manager checks status depend on the Spring Batch Integration version and configured `PartitionHandler` type.

**Core point:** `IntegrationFlow` is the layer connecting **messages and the handler**, whereas the **Spring Batch step** is where business data is processed and chunks/transactions are managed.

## 2. Distinguishing Remote Partitioning and Remote Chunking

Both can use Spring Integration, but message types and worker responsibilities differ.

| Question | Remote partitioning | Remote chunking |
| --- | --- | --- |
| What does the manager send? | Request to execute an already-created `StepExecution` | Items/chunks already read by the manager |
| Does the worker read the source itself? | **Yes**, according to its assigned slice | Typically **no**; the manager reads |
| Worker's dedicated input | `StepExecution` `ExecutionContext` | Item/chunk payload and protocol metadata |
| Characteristic handler | `StepExecutionRequestHandler` | Chunk processor following the remote chunking protocol |
| Network load | Mostly work-unit requests/replies; workers query business data from source | May have to ship all items/chunks through the broker |
| Restart | Metadata, partition names, checkpoints, and writer | Manager checkpoints, message ack/retry, and worker side effects |
| Common bottlenecks | Source/target DB, uneven partitions, metadata | Manager reader, broker, serialization, writer |

This lesson describes **a remote partitioning worker**, with requests tied to `StepExecution`. Never mechanically apply this handler name or message format to remote chunking.

## 3. Message Contract Between Manager and Worker

In the common worker request/reply model, the manager sends a `StepExecutionRequest` containing the identifiers needed for the worker to find its work unit. Semantically, the request carries:

- **jobExecutionId:** identifies the job execution.
- **stepExecutionId:** identifies the specific work unit/step execution.
- **stepName:** the step name the worker can look up via `StepLocator`.

Illustrative *logical representation* to visualize:

~~~json
{
  "jobExecutionId": 4102,
  "stepExecutionId": 4188,
  "stepName": "workerStep"
}
~~~

The JSON above **only illustrates the information**. Do not assume this is the exact raw JSON payload sent by every Spring Batch Integration version. Actual format depends on the message converter/serializer, transport, and request classes in use.

**Business inputs** such as ID range, tenant, or file usually reside in the `ExecutionContext` attached to the `StepExecution`. For example:

~~~yaml
# Logical contents of StepExecution ExecutionContext
minIdInclusive: 1000001
maxIdExclusive: 1250001
businessDate: "2026-11-25"
~~~

The manager is responsible for generating these inputs, and the worker **never infers** them from pod name, replica count, or message order. When handling a request, the worker looks up metadata and runs the exact step with that unit's context.

### Why Not Stuff All Data Into the Request?

`ExecutionContext` should hold control info and small state. If the manager sends hundreds of thousands of records in one request, it pays serialization, network, broker storage, and large-payload error-handling costs. That is a sign to consider a partition contract (worker reads directly) or true remote chunking.

## 4. Components Required Inside the Worker JVM

| Component | Responsibility |
| --- | --- |
| **Inbound adapter** | Receives requests from RabbitMQ, Kafka, or the chosen compatible transport |
| **Request channel** | Provides the internal entry point into `IntegrationFlow` |
| **`StepExecutionRequestHandler`** | Handles requests, resolves `StepExecution`, locates and executes the worker step |
| **`JobExplorer`** | Reads required job/step metadata from the repository |
| **`StepLocator`** | Looks up the registered `Step` matching the requested name |
| **`JobRepository`** | Saves/updates execution/checkpoint metadata in Spring Batch infrastructure |
| **Worker `Step`** | Defines reader/processor/writer, transactions, and chunk size |
| **Reply channel + outbound adapter** | Returns results per protocol back to the manager |
| **Message converter** | Converts broker messages into compatible requests/responses on both ends |

A worker can run on Kubernetes, VMs, or containers, but these components must be configured consistently with the manager. `JobExplorer` and `JobRepository` must reference compatible metadata to find the `StepExecution` created by the manager.

In typical remote partitioning deployments, the manager and workers **access the same persistent `JobRepository`** under compatible configuration. `JobExplorer` is the metadata-reading side; the worker step still uses Spring Batch infrastructure to update the execution as it runs.

Never choose an in-memory-only repository when workers in other processes need to retrieve `StepExecution` and reliable restarts after failures are required.

## 5. Building a Request/Reply Processing Flow on the Worker

The following example illustrates **the internal channel structure** with Spring Integration Java DSL and Spring Batch Integration, based on APIs commonly found in the Spring Batch 5.x line. This is a foundational configuration to understand message flow; running it for real requires adding inbound/outbound broker adapters, worker step, `JobRepository`, `JobExplorer`, and `StepLocator` matching your version.

~~~java
import org.springframework.batch.core.configuration.StepLocator;
import org.springframework.batch.core.explore.JobExplorer;
import org.springframework.batch.integration.partition.StepExecutionRequestHandler;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.annotation.EnableIntegration;
import org.springframework.integration.channel.DirectChannel;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.messaging.MessageChannel;

@Configuration
@EnableIntegration
public class PartitionWorkerIntegrationConfig {

    @Bean
    public MessageChannel partitionRequests() {
        return new DirectChannel();
    }

    @Bean
    public MessageChannel partitionReplies() {
        return new DirectChannel();
    }

    @Bean
    public StepExecutionRequestHandler partitionRequestHandler(
            JobExplorer jobExplorer,
            StepLocator stepLocator) {

        StepExecutionRequestHandler handler =
                new StepExecutionRequestHandler();
        handler.setJobExplorer(jobExplorer);
        handler.setStepLocator(stepLocator);
        return handler;
    }

    @Bean
    public IntegrationFlow partitionWorkerFlow(
            StepExecutionRequestHandler partitionRequestHandler) {

        return IntegrationFlow.from("partitionRequests")
                .handle(partitionRequestHandler, "handle")
                .channel("partitionReplies")
                .get();
    }
}
~~~

**How to read the flow:**

1. `partitionRequests` is the channel to which the inbound adapter sends the converted `StepExecutionRequest`.
2. `.handle(partitionRequestHandler, "handle")` invokes the handler to execute the step in Spring Batch.
3. The returned result is forwarded to `partitionReplies`.
4. The actual transport's outbound adapter consumes from `partitionReplies` and sends the response to the right destination on the manager.

**Limitations of the example:** `DirectChannel` invokes the handler synchronously on the thread sending the message; it does not connect to a broker, provide concurrency, or handle redelivery. If no subscriber listens on `partitionReplies`, the response goes nowhere. When using `StepExecutionRequestHandler` and DSL of a different version, verify exact class/method names and dependencies before compiling.

In a real application, separate **inbound, handler, and outbound** into purposeful beans/flows rather than stuffing all business processing logic into one custom `MessageHandler`.

## 6. Bringing Messages from the Broker into the Worker Flow

The two channels above only operate **in memory inside the worker JVM**. You need adapters to move messages from the broker into `partitionRequests` and take responses from `partitionReplies` back to the manager.

An adapter diagram:

~~~mermaid
flowchart LR
    MQ1[["Queue: partition.requests"]] --> IA["Inbound adapter"]
    IA --> RC["partitionRequests"]
    RC --> H["StepExecutionRequestHandler"]
    H --> PC["partitionReplies"]
    PC --> OA["Outbound adapter"]
    OA --> MQ2[["Queue: partition.replies"]]
~~~

Skeleton Spring Integration example using AMQP/RabbitMQ, illustrating adapter wiring:

~~~java
// Illustrative configuration; choose adapters, converters, and
// request/reply destinations compatible with your actual broker.

@Bean
public IntegrationFlow requestIngress(
        org.springframework.amqp.rabbit.connection.ConnectionFactory factory) {

    return IntegrationFlow
            .from(org.springframework.integration.amqp.dsl.Amqp
                    .inboundAdapter(factory, "partition.requests"))
            .channel("partitionRequests")
            .get();
}

// The reply flow must use a matching outbound AMQP adapter,
// mapping the exact routing key/queue "partition.replies" and a message converter
// accepted by the manager. Do not merely create a queue and forget the subscriber.
~~~

This snippet illustrates only **request ingress**. It is not a complete RabbitMQ integration example: ensure queues/exchanges/bindings, consumer concurrency, converters, publisher confirms, reply destinations, retries, and authentication are configured consistently. In particular, Java DSL adapters can change across Spring Integration AMQP versions, so check the actual API of your project version.

### Which Broker to Use?

Spring Integration supports many protocols via adapters. Selection depends on:

- Message delivery semantics: redelivery, retention, consumer groups, offset/ack.
- **Request/reply** routing capabilities between manager and worker.
- Payload sizes, message age, visibility/ack timeouts.
- Observability of queue depth, dead-lettering, and retries.
- Existing operational infrastructure and incident-response capability.

Do not assume Kafka and RabbitMQ have the same request/reply or ack behavior. The concrete integration must match the chosen broker along with the manager-side `PartitionHandler` configuration.

## 7. How `JobExplorer` and `StepLocator` Help the Worker Identify What to Run

`StepExecutionRequestHandler` does not arbitrarily discover every step in the system. It requires:

**JobExplorer:** uses the `JobExecution`/`StepExecution` identifiers in the request to retrieve persisted metadata. This lets the worker load the exact work-unit state, including `ExecutionContext`.

**StepLocator:** from `stepName`, returns the `Step` object containing the business definition to execute. If the manager calls `workerStep` while the worker only registered `paymentStep`, the request may fail because the matching step cannot be found.

Example declaring an explicit list of runnable steps:

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.StepLocator;
import org.springframework.batch.core.configuration.support.MapStepLocator;
import org.springframework.context.annotation.Bean;
import org.springframework.beans.factory.annotation.Qualifier;

@Bean
public StepLocator workerStepLocator(
        @Qualifier("workerStep") Step workerStep) {

    MapStepLocator locator = new MapStepLocator();
    locator.register(workerStep);
    return locator;
}
~~~

Verify exact `MapStepLocator`/`StepLocator` APIs and packages against your Spring Batch version. The principle to preserve is **registering an intentional list of steps**, never executing arbitrary step names from untrusted messages.

**Important rule:** the name the manager uses to target the worker step must match the name registered in `StepLocator`. With partitioning, `StepExecution`s may be managed with partition-suffixed names; do not manually concatenate/parse strings in the worker to find a step when the framework already provides a clear request contract.

### Handling Invalid Requests

If a request points to a nonexistent `StepExecution`, an invalid step name, or inaccessible metadata, the worker must **fail observably**, classify the error, and let retry/orchestration mechanisms react.

Never create a new `StepExecution` from IDs in a message when `JobExplorer` cannot find it. That can corrupt `JobRepository` consistency and break restarts.

## 8. Worker Receiving Business Input via `ExecutionContext`

Suppose the manager partitioned orders by ID range, with each worker receiving its own input:

| Partition | `minIdInclusive` | `maxIdExclusive` |
| --- | ---: | ---: |
| partition-0 | 1 | 250001 |
| partition-1 | 250001 | 500001 |
| partition-2 | 500001 | 750001 |
| partition-3 | 750001 | 1000001 |

The `[minIdInclusive, maxIdExclusive)` convention prevents overlap at boundaries.

Inside the worker JVM, a `@StepScope` bean reads `stepExecutionContext` for the active work unit:

~~~java
import java.math.BigDecimal;
import javax.sql.DataSource;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

public record OrderRow(long id, BigDecimal amount) {}

@Bean
@StepScope
public JdbcCursorItemReader<OrderRow> rangeReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['minIdInclusive']}")
        Long minIdInclusive,
        @Value("#{stepExecutionContext['maxIdExclusive']}")
        Long maxIdExclusive) {

    if (minIdInclusive == null || maxIdExclusive == null
            || minIdInclusive >= maxIdExclusive) {
        throw new IllegalArgumentException("Invalid partition range");
    }

    return new JdbcCursorItemReaderBuilder<OrderRow>()
            .name("rangeReader")
            .dataSource(dataSource)
            .sql("""
                 SELECT id, amount
                 FROM orders
                 WHERE id >= ? AND id < ?
                 ORDER BY id
                 """)
            .preparedStatementSetter(ps -> {
                ps.setLong(1, minIdInclusive);
                ps.setLong(2, maxIdExclusive);
            })
            .rowMapper((rs, index) -> new OrderRow(
                    rs.getLong("id"),
                    rs.getBigDecimal("amount")))
            .saveState(true)
            .build();
}
~~~

This snippet illustrates Java 17/Spring Batch 5.x, assuming the table, beans, imports, and configuration class are properly declared. When writing actual Java files, top-level records must be placed appropriately with valid Java class organization; here snippets are shown to explain each part of the worker.

On the worker step:

~~~java
@Bean
public Step workerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        JdbcCursorItemReader<OrderRow> rangeReader,
        ItemWriter<OrderRow> idempotentWriter) {

    return new StepBuilder("workerStep", jobRepository)
            .<OrderRow, OrderRow>chunk(250, transactionManager)
            .reader(rangeReader)
            .writer(idempotentWriter)
            .build();
}
~~~

`idempotentWriter` is an application bean you must implement properly for business logic; the name alone does not guarantee idempotency.

**Why use `@StepScope`?** Workers instantiate beans per active `StepExecution` to bind its dedicated input. If a singleton reader is created with a fixed ID range, all partitions can end up reading the wrong scope.

**Why keep the context small?** Workers can query the DB by range, tenant, or file name without shipping every record through `JobRepository` or the broker. This lowers coordination overhead compared to passing large payloads in every request.

## 9. Does a Request Reaching a Worker Mean Immediate Execution?

Not necessarily. A request can sit in the queue, wait for an idle consumer, or spend time loading metadata, instantiating scoped beans, and opening connections.

Distinguish four milestones:

1. **Dispatch:** manager sends request to transport.
2. **Receive:** worker inbound adapter pulls the request.
3. **Start:** handler invokes `Step` and the reader starts reading.
4. **Complete/Reply:** `StepExecution` succeeds or fails, response reaches manager or status is recorded.

Each milestone should have a timestamp or corresponding metric. Measuring only `StepExecution` elapsed time can miss how long the request sat in the queue before the worker started.

### `DirectChannel` and Concurrency

`DirectChannel` invokes subscribers synchronously on the message-sending thread. If an inbound AMQP adapter has four consumer threads and each consumer handles one request synchronously, there are typically at most roughly four requests executing concurrently under that setup, though actual numbers also depend on listener containers, pools, handlers, and infrastructure.

Do not simultaneously crank up `ExecutorChannel`, consumer count, and step thread pools assuming total active workers are still bounded. Multiple executor layers can push active request counts higher than intended or create hard-to-observe queues.

## 10. Reply Messages and Completion States

A step-executing handler returns the `StepExecution` result so the manager can aggregate status. This response must be properly serialized and sent by the outbound adapter over the reply channel.

States to distinguish:

| Scenario | What the Worker Knows | What the Manager May See Before Reconciliation |
| --- | --- | --- |
| Step completes, reply arrives | `StepExecution` has final outcome | Has basis to mark the work unit complete |
| Step fails and sends reply | Error/`ExitStatus` recorded per step mechanics | Can mark partition failed or apply policy |
| Step completes, reply is lost | Worker finished, but reply never reached manager | May wait, time out, or need metadata check |
| Request redelivered | May encounter already-run or still-running work unit | Must prevent uncontrolled duplicate execution |
| Worker JVM dies mid-chunk | Metadata/checkpoint may be incomplete | Must verify status before restarting |

**Never use "message acked by broker" as sole proof that business data was written once.** Broker acks, DB commits, and manager replies can reside in independent transactions.

For distributed work requests, adopt rules for **ambiguous outcomes**: check `JobRepository`, distinguish still-running executions from terminated ones, and follow the restart/partition handler policy in use.

## 11. Transactions and Duplicate Processing Risks

In a chunk-oriented worker step, `PlatformTransactionManager` manages data transactions for configured resources. Broker acks and DB commits **do not automatically belong to the same transaction**.

A scenario:

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant W as Worker
    participant D as Database
    participant M as Manager

    B->>W: StepExecutionRequest
    W->>D: Write chunk
    D-->>W: COMMIT succeeds
    W--xM: Reply lost / connection drops
    B-->>W: May redeliver request depending on ack/retry
    W->>D: Must verify metadata and write idempotently
~~~

This diagram illustrates a **risk**, not a guarantee that every setup automatically reruns the entire partition when a reply is lost. Which component retries, manages state, and times out depends on the `PartitionHandler`, ack policy, and `StepExecution` status.

### Idempotent Writer

One approach for relational data is designing unique business keys and upserts, e.g., PostgreSQL:

~~~sql
INSERT INTO order_summary (order_id, total_amount)
VALUES (:orderId, :totalAmount)
ON CONFLICT (order_id)
DO UPDATE SET total_amount = EXCLUDED.total_amount;
~~~

This example assumes a UNIQUE/PRIMARY KEY on `order_id` and that overwriting is business-valid. If business logic **accumulates amounts**, sends emails, or calls payment APIs, a dedicated idempotency mechanism is required. Upserts do not make external side effects happen once.

### Classifying Retries

- **Data errors:** missing context keys, wrong types, invalid step details -> usually fail explicitly; infinite retries do not help.
- **Transient infrastructure errors:** DB timeouts, broker disconnects -> can retry with limits and backoff, while accounting for already-committed transactions.
- **Item processing errors:** can use fault-tolerant step retry/skip per business policy, distinct from broker-level message retries.
- **Ambiguous outcomes:** check `StepExecution` and committed work before re-dispatching the work unit.

Do not mix message retries with item retries without counting total execution attempts; stacking retries across layers can trigger retry storms.

## 12. Restart and Stability of Partition Inputs

Remote partitioning relies on work-unit identity and metadata. Accurate restarts do not come merely from the manager resending the same message.

A recoverable design requires:

1. **Stable partition names** within the same `JobInstance`.
2. **Immutable input `ExecutionContext`** across re-executions of the logical work unit.
3. **Restartable readers** with checkpoints reflecting committed data.
4. **Consistently bounded data sources** using high-watermarks/snapshots/cutoffs when needed.
5. **Idempotent writers**, even when the worker dies after writing but before replying.
6. **Persistent `JobRepository`** with compatible metadata across manager and workers.

Unsafe example: on the first run `partition-0` reads `[1,100000)`; on restart it reads `[1,200000)` because the `Partitioner` picked a new `MAX(id)`. Old checkpoints may no longer match the dataset, leading to skipped or duplicated rows.

**Do not assume workers only need to remember positions in memory.** JVMs can be killed and recreated; state must come from `StepExecution` and the designed state store.

### Guarding Against Late Requests

When the manager times out a request while an old message still lingers in the queue or a reply arrives late, the system may observe outcomes no longer corresponding to the active orchestration round.

Attach and track `JobExecution`/`StepExecution` IDs, request/reply correlation IDs, execution status, and timeout policies. Never use "worker name" or message receipt timestamp to decide whether it is a new work unit.

## 13. Serialization and Versioning of the Communication Contract

Message transport must convert requests/replies into a storable, transmittable form. Mismatches between manager and worker can cause failures:

- Unable to deserialize class names or data types.
- Missing required fields or changed ID types.
- Incompatible custom types inside `ExecutionContext`.
- Worker registered a different step name than the manager expects.
- Both sides using Batch/Integration libraries with different protocols.
- Broker routing messages to a consumer lacking access to the proper `JobRepository`.

Prefer **small inputs and simple data types**, such as `String`, `long`, `boolean`, or identifiers. Never place large domain objects or raw secrets into `ExecutionContext`.

A safe version rollout process should include:

- Testing the request/reply contract in integration tests.
- Intentionally managing manager and worker library versions.
- Verifying serializer/converter compatibility.
- Having a strategy for in-flight legacy messages during rolling worker upgrades.
- Including worker version in logs to spot config drift.

Never feed untrusted messages into `StepExecutionRequestHandler` without controlling the producer: it requests execution of a registered `Step`. Restrict broker permissions, queues, service accounts, network, and the set of steps exposed by `StepLocator`.

## 14. Thread Safety Inside Each Worker JVM

A worker JVM can run **multiple partition requests concurrently** if the inbound adapter is configured with multiple consumers. While each `StepExecution` has its own context, Spring singleton components can still share state.

| Component | Risk | Design Approach |
| --- | --- | --- |
| Cursor-based `ItemReader` | Shared cursor or read position | `@StepScope` reader per partition |
| `ItemProcessor` holding mutable buffers | Cross-contamination of data across partitions | Stateless or proper scoping/synchronization |
| `ItemWriter` with mutable caches | Writing wrong items or mis-flushing | Audit thread safety and isolate state per step |
| Connection pool | Multiple transactions contending for connections | Bound consumers and pools to DB capacity |
| Static cache | One worker overwrites another's state | Use immutable data or concurrency-safe caches |
| File output | Multiple partitions writing the same file | Separate files per partition or synchronize/merge at job end |

**`@StepScope` does not automatically make every resource called inside the bean thread-safe.** For instance, each reader has its own instance, yet calling a shared non-thread-safe stateful client can still race.

Running 4 JVMs, each with 3 consumers and synchronous worker steps, can reach roughly 12 concurrent `StepExecution`s under that config. The DB must budget connections/locks across **the entire cluster**, not just per instance.

## 15. Backpressure and Bounding Active Partitions

Suppose the manager dispatches many partitions quickly while workers take a long time to process them. Queues can back up with requests, or DB transactions can spike excessively if consumer concurrency is too high.

Place limits across layers:

- **Manager/PartitionHandler:** number of coordinated active partitions and sensible timeouts.
- **Inbound listener:** number of consumers/threads receiving requests.
- **Worker JVM:** concurrent requests/steps, CPU, heap, and connection pools.
- **Source/target database:** allowable queries, transactions, locks, and I/O.
- **Message broker:** queue depth, message age, redelivery, and dead-letter policies.
- **Retries:** attempt caps, backoff, and handling of unrecoverable errors.

### Chunk Size Differs from Partition Count

A single partition can contain millions of items processed across many chunks, e.g., 500 items per chunk. `gridSize` relates to how partitions are divided; consumer concurrency relates to concurrently executing workers; `chunk(500)` relates to worker step transactions/checkpoints.

Do not change all three parameters at once during benchmarking. Keep 16 partitions and four consumers fixed, and try chunk 250 then 500. Only consider raising consumers afterward if the DB has spare headroom.

### Overhead of Overly Small Work Units

If a partition processes only 50 items yet pays bean initialization, `StepExecution` loading, request/reply, and metadata writes, overhead can dominate runtime. Conversely, an overly large partition lets the slowest worker drag out the whole job.

Choose partition counts by measuring **per-partition duration**, item count, dispatch latency, and DB capacity rather than picking based solely on CPU core count.

## 16. End-to-End Observability of the Worker Flow

When the manager only reports the job as "running", you need to know where time is spent:

| Metric / Milestone | Question Answered |
| --- | --- |
| Request published timestamp | Did the manager dispatch the work yet? |
| Queue age / lag | How long did the request wait in broker/consumer queue? |
| Worker receive timestamp | Which worker picked up the message? |
| Step start timestamp | Is the worker busy loading metadata, creating beans, or opening connections? |
| Step read/write counts | How many items has the worker processed? |
| Chunk duration and `rollbackCount` | Are transactions slow or retrying? |
| Reply published/received | Did the worker finish while the manager is still waiting for a reply? |
| `JobRepository` latency | Is metadata becoming a bottleneck as workers scale? |
| DB connection wait/lock wait | Is there contention when multiple JVMs run together? |
| Partition duration | Is one slowest worker/partition holding up the whole job? |

Illustrative log:

~~~text
jobExecutionId=4102
stepExecutionId=4188
stepName=workerStep
partitionName=orders-2026-11-25-03
workerInstance=worker-b
requestReceivedAt=2026-11-26T02:10:00Z
readCount=249820
writeCount=249820
rollbackCount=0
stepStatus=COMPLETED
replyPublished=true
~~~

Values are hypothetical. Include correlation IDs for request/reply and structured logging, avoiding full payloads or PII. For metric systems, watch label cardinality when using `stepExecutionId`/partition ID as tags since values can grow very large.

**Distinguish latency:** `StepExecution` duration does not necessarily include the time the message sat in the queue. Measuring full request-to-reply requires timestamps on both manager and worker.

## 17. Common Failures and Troubleshooting Guide

| Symptom | Likely Cause | Check First |
| --- | --- | --- |
| Queue has requests, worker does nothing | Inbound adapter missing binding/consumer, message converter failure | Queue bindings, consumer logs, request format |
| Worker receives message, step not found | `stepName` missing from `StepLocator` | Worker step name, registration, manager contract |
| Cannot find `StepExecution` | `JobExplorer` points to wrong repository/ID, metadata not ready | `jobExecutionId`, `stepExecutionId`, DB/schema |
| Reader gets null range | Context key mismatch, bean missing `@StepScope` | `ExecutionContext`, `@StepScope`, key names |
| Worker finished writing, manager still waiting | Reply adapter/routing, timeout, serializer, network | Reply channel, queue, correlation ID, handler logs |
| A partition runs again | Redelivery, timeout, or uncoordinated restart | `StepExecution` status, ack policy, idempotency |
| Adding workers reduces speed | DB locks/connections, full scans, or too many partitions | Throughput, DB wait, p95 chunk latency |
| Worker crashes mid-chunk | Process crash, OOM, I/O error | Heap/GC, transactions, checkpoints, and metadata |
| Different worker version fails to read request | Changed payload converter or class types | Dependency versions, serialization contract |
| Duplicate output observed | Non-idempotent writer or overlapping partitions | Business keys, ranges, retry/ack sequence |

Before letting the manager resend a failed request, know **whether the previous worker has completely stopped or is still running**. If the same `StepExecution` runs concurrently without control, metadata or data can corrupt even when both workers run "correct code".

## 18. Testing from Small Flows to Full Architecture

### 18.1. Testing the Handler with Valid Messages

In an integration test, create job/step metadata via the appropriate Spring Batch API, create a `StepExecution` with an `ExecutionContext`, and ensure `StepLocator` knows the worker step. Then send a `StepExecutionRequest` with the right IDs to the inbound channel.

Verify:

- Handler resolves the right `StepExecution` and `Step`.
- Reader receives the right min/max via `@StepScope`.
- Writer writes only records belonging to the partition.
- `StepExecution` persists expected status and checkpoints.
- Response is compatible with the message converter used by the manager.

Never mock away all `JobRepository` behavior with a simple `Map` and conclude that distributed restarts are proven.

### 18.2. Testing Adapters and Broker

Run manager and worker on **two separate JVMs**, using a test broker of the same kind as production:

1. Send a valid partition request.
2. Verify the message converts to the expected type.
3. Verify the reply returns to the right channel/queue and is received by the manager.
4. Test multiple requests, ensuring workers do not process overlapping data.
5. Simulate dropped broker connections and delayed messages.

Containerized brokers and test databases can be used if the environment allows, but confirm real `JobRepository` schemas and library versions.

### 18.3. Fault Injection and Restarts

Mandatory scenarios to cover:

| Scenario | Expectation to Prove |
| --- | --- |
| Kill worker before committing chunk | Uncommitted work is safely reprocessed |
| Kill worker after commit before reply | No duplicate side effects, status reconciled |
| Temporary broker disconnect | Bounded retries/timeouts, no lost work units |
| Duplicate request | No uncontrolled concurrent execution of same unit |
| Worker receives malformed range type | Explicit failure, no data written |
| Slow source/target DB | Backpressure engages, pool wait stays within budget |
| Restart `JobInstance` | Partition names, context, and checkpoints do not shift unexpectedly |
| Manager restart | Procedure exists to determine running/incomplete state |

Never claim "exactly once" just because happy-path tests pass. Correctness must be proven by reconciling business keys after failures.

## 19. Practical Case Study: Moving Local to Remote Partitioning

A system needs to read **24 million end-of-day transactions**, compute scores, and write to an analytics table. Data has numeric IDs divisible into stable ranges; a single JVM was nearing its CPU limit.

### Step 1 — Keep the Input Contract Intact

The manager uses a `Partitioner` to create 48 partitions by ID range; each `ExecutionContext` contains:

~~~yaml
minIdInclusive: 2000001
maxIdExclusive: 2500001
businessDate: "2026-11-25"
~~~

This is one example partition. Ranges must cover the valid dataset without overlap; `businessDate` and high-watermark must be pinned for the run. Ranges do not necessarily hold identical record counts if IDs have gaps.

### Step 2 — Deploy Worker JVMs

Each worker deploys:

- A worker step with `JdbcCursorItemReader` or suitable reader using `@StepScope`.
- A writer idempotent on `transactionId`.
- `JobExplorer`, `JobRepository`, and `StepLocator` compatible with the manager.
- Inbound adapter -> `partitionRequests` -> `StepExecutionRequestHandler` -> `partitionReplies` -> outbound adapter.
- Metrics, logs, and consumer/connection limits.

### Step 3 — Measure Concurrency

Hypothetical benchmark results:

| Worker JVMs | Total Concurrent Partitions | Write Throughput | DB Lock Wait | Notes |
| ---: | ---: | ---: | --- | --- |
| 1 | 2 | 5,000 items/s | Low | Distributed baseline |
| 2 | 4 | 8,900 items/s | Low | Worthwhile scaling |
| 4 | 8 | 13,500 items/s | Medium | Approaching DB limit |
| 8 | 16 | 13,900 items/s | High | Marginal gain |
| 12 | 24 | 12,400 items/s | Very high | Contention slows down |

Numbers are **hypothetical for analysis practice**, not Spring Batch benchmarks. Beyond four JVMs, scaling to eight only improves throughput by about 3% in the table while raising lock wait. If SLA is met with headroom, four workers may be the better configuration.

### Step 4 — Failure Testing

Stop a worker while writing a partition, attempt a restart, and reconcile all business keys. If the worker committed a chunk before the reply was lost, the writer must repeat safely. Check queue/`JobRepository` to prevent two JVMs from executing the same `StepExecution` concurrently.

### Step 5 — Architectural Conclusion

Remote partitioning helps here because workers read directly from the DB, the manager only dispatches work requests, and multiple JVMs supply extra CPU. Yet ultimate speed remains bounded by the target DB and coordination overhead. **The goal is meeting SLA reliably with safe recovery**, not maximizing replica counts.

## 20. Common Misconceptions

| Claim | Accurate Understanding |
| --- | --- |
| "With `IntegrationFlow`, Spring Batch partitions data automatically." | `Partitioner`/manager must create `StepExecution` and `ExecutionContext`; the flow only connects messages to the handler |
| "Worker requests carry all items." | Remote partitioning typically sends work-unit identifiers; workers read inputs directly |
| "Workers derive their range from pod names." | Ranges live in `StepExecution` `ExecutionContext` set by the manager |
| "Increasing replicas is enough to run distributed." | Requires broker/channels, handler, step registration, and compatible metadata |
| "Ack success means the DB committed exactly once." | Ack and DB commit can be separate; idempotency is required |
| "`JobRepository` is only used on the manager." | Workers need to look up and update metadata per remote partitioning design |
| "`DirectChannel` spawns multiple worker threads." | `DirectChannel` runs synchronously; concurrency is governed by inbound/executors and topology |
| "Every failed request should retry immediately." | Distinguish data errors, timeouts, active requests, and commit state |
| "Using `@StepScope` makes every worker bean thread-safe." | Singletons, clients, and the DB can still share state or contend |
| "Late replies can be treated as new work units." | Verify `JobExecution`/`StepExecution` and correlation IDs |
| "Remote partitioning is always faster than local." | DB, network, broker, and worker overhead can erase extra-CPU gains |
| "One passing handler test means production restarts work." | Must test real broker, crashes, duplicate deliveries, and data reconciliation |

## 21. Worker `IntegrationFlow` Design Checklist

- [ ] Manager uses the **remote partitioning** pattern properly and creates valid `StepExecution`s.
- [ ] `StepExecutionRequest` carries sufficient identifiers for workers to retrieve metadata.
- [ ] Worker `StepLocator` registers the exact step name requested by the manager.
- [ ] Worker `JobExplorer` and `JobRepository` point to persistent, compatible metadata.
- [ ] Request inbound adapter/queue and reply outbound adapter/queue connect to the right channels.
- [ ] Message converters are compatible on both manager and worker.
- [ ] `@StepScope` reader reads inputs from `stepExecutionContext`, validating keys and ranges.
- [ ] Partition inputs have no overlaps/gaps; snapshots and partition names remain stable across restarts.
- [ ] Readers/processors/writers and shared beans have been audited for thread safety.
- [ ] Writers are idempotent; transactions/acks/retries match real infrastructure.
- [ ] Consumer concurrency, connection pools, and backpressure limits are set.
- [ ] Timeouts, error channels, dead-letter/alerts, and failed-request runbooks exist.
- [ ] Metrics/logs include `JobExecution` ID, `StepExecution` ID, partition, and worker.
- [ ] Queue lag, dispatch-to-reply latency, throughput, and DB contention have been measured.
- [ ] Tested worker kills, duplicate requests, lost replies, and restarts.
- [ ] Output reconciliation runs by business key, not solely relying on `JobExecution` `COMPLETED`.

## 22. Self-Check Questions

**1. Does the worker-side Spring Integration flow determine ID ranges to process by itself?**

No. The manager/Partitioner determines work units and stores inputs in `ExecutionContext`. The flow receives requests and passes them to the handler to load the right `StepExecution` and run the worker step.

**2. What are the distinct roles of `JobExplorer` and `StepLocator`?**

`JobExplorer` retrieves the requested `StepExecution` metadata; `StepLocator` finds the `Step` definition matching `stepName`. Missing either prevents the handler from executing the right unit properly.

**3. Why must both the inbound adapter and outbound adapter be configured?**

Inbound brings requests from the broker into the flow. Outbound sends responses back to the channel the manager listens on. Having only the request channel or succeeding on the worker does not ensure the manager receives the result.

**4. Why can't a broker ack be used to prove no duplicate writes occurred?**

Because message acks and DB commits are usually not in the same transaction. When a worker commits but loses its reply, the system may need checks/retries; the writer must repeat safely.

**5. A worker receives a request but cannot read `minIdInclusive`. What should be checked?**

Check `StepExecution` ID, partition `ExecutionContext`, key names, `JobExplorer` availability, and whether the reader bean has `@StepScope`.

**6. Does increasing consumers per worker always increase throughput?**

No. More consumers increase concurrent transactions and DB connections; once the DB saturates, contention and rollbacks can rise and reduce throughput.

**7. A worker finished writing, but the manager has not received the reply. Should the same `StepExecution` be launched immediately on another worker?**

Do not rerun automatically without control. Verify `StepExecution` status, whether the old worker is still running, `PartitionHandler` timeout/ack behavior, and writer idempotency.

**8. Why test the full system with a real broker instead of only unit testing `IntegrationFlow`?**

Because serialization bugs, reply routing, ack/redelivery, timeouts, and worker crashes occur at process boundaries; internal unit tests do not adequately verify those behaviors.

---

**Remember:** With **remote partitioning**, the worker's Spring Integration flow bridges **request/reply messages** and **Spring Batch `StepExecution`**. A sound design connects inbound adapter -> channel -> `StepExecutionRequestHandler` -> reply channel -> outbound adapter, while ensuring `JobExplorer`, `StepLocator`, `JobRepository`, and the worker step share a single contract. When scaling large datasets, input correctness, idempotency, restartability, and DB resources matter just as much as processing speed.
