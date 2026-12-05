# Remote Chunk Worker Transactions in Spring Batch

When a Spring Batch job processes millions of items, **remote chunking** allows the manager to read data, split it into chunks, and send `ChunkRequest` messages over middleware so workers in other JVMs execute `ItemProcessor` and `ItemWriter`. This architecture is useful when reading data is relatively fast while processing or writing is CPU- or I/O-intensive and needs independent scaling.

The critical issue is: **the manager's database transaction does not travel along with the message to the remote chunk worker**. A request may be redelivered when the broker drops an acknowledgement; a worker may commit data while the manager never receives the reply. Misunderstanding transaction boundaries can cause duplicate processing, partial chunk writes, data loss on restart, or jobs reporting completion despite incorrect outputs.

This lesson belongs to the **Transaction boundary** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module aims to scale Spring Batch through multi-threaded steps, parallel steps, partitioning, and suitable distributed models while measuring bottlenecks, preserving thread safety, ensuring proper retry/restart behavior, and operating within real resource limits.

**Learning objectives:**

- Distinguish between manager transactions, worker transactions, broker acknowledgements, and business data.
- Understand why a remote chunk worker **does not automatically have a transaction wrapping process/write**.
- Configure Spring Batch 5.x Java code to wrap the worker handler in an appropriate transaction.
- Analyze exceptions, failed responses, timeouts, ack/redelivery, and post-commit crashes.
- Design idempotency, deduplication, outbox, and data reconciliation for restarts.
- Measure end-to-end throughput and build a fault-injection matrix for production.

## 1. Correctly Identifying Remote Chunking

```mermaid
flowchart LR
    subgraph MANAGER["Manager JVM"]
      R["ItemReader"] --> C["Build chunk"]
      C --> S["Send ChunkRequest"]
      IN["Receive ChunkResponse"] --> JR["StepExecution / JobRepository"]
    end
    S --> Q1[("Request broker")]
    Q1 --> W1["Worker 1: Processor + Writer"]
    Q1 --> W2["Worker 2: Processor + Writer"]
    W1 --> DB[("Target database")]
    W2 --> DB
    W1 --> Q2[("Reply broker")]
    W2 --> Q2
    Q2 --> IN
```

In typical remote chunking:

1. **The manager owns the reader:** reads inputs, packages items into chunks, and sends requests via Spring Integration/middleware.
2. **The worker owns the processor and writer:** processes items in the request, writes outputs, and returns a response.
3. **The manager receives responses:** uses `ChunkResponse`/`StepContribution` info to manage Step outcomes.
4. **The broker transports messages:** requests/replies have send, receive, ack, timeout, and redelivery lifecycles independent of DB transactions.

This **differs from remote partitioning**: in remote partitioning, the manager distributes worker `StepExecution` and `ExecutionContext` instances; each worker Step usually has its own **reader, processor, writer** and executes multiple chunks itself. In remote chunking, the worker is typically a **request handler**, not a full `StepExecution` with its own reader/checkpoint by default.

| Model | Where does the reader live? | Unit of dispatch | Target write transaction |
| --- | --- | --- | --- |
| Sequential Chunk Step | Step | Chunk in the same JVM | Step chunk transaction |
| Local chunking | Managing component in the same JVM | Chunk running on worker thread | Delegate worker needs an appropriate transaction |
| Local/remote partitioning | Worker Step | Partition/StepExecution | Worker Step's chunk transaction |
| **Remote chunking** | **Manager** | **ChunkRequest containing items** | **Must define transaction boundary at the remote worker** |

**Do not assume remote partition worker `@StepScope` and `stepExecutionContext` apply automatically to a remote chunk handler.** If the worker does not run as a Spring Batch `StepExecution`, step-level scopes and contexts do not appear automatically. Metadata such as `batchId`, `tenantId`, and processing version must be passed via payload/headers or a controlled persistent configuration source.

## 2. Three Distinct Transaction Boundaries

```mermaid
sequenceDiagram
    participant M as Manager Step
    participant B as Message broker
    participant W as Worker
    participant WT as Worker DB transaction
    participant DB as Target DB
    M->>M: Read items / manage reader state
    M->>B: Publish ChunkRequest
    B->>W: Deliver request
    W->>WT: Begin (if configured)
    W->>W: ItemProcessor for items
    W->>DB: ItemWriter writes data
    W->>WT: Commit worker transaction
    WT-->>W: Commit OK
    W->>B: Publish ChunkResponse
    W->>B: Ack request per adapter/broker
    B->>M: Deliver response
    M->>M: Record StepContribution
    Note over M,DB: No global JDBC transaction by default
```

The diagram above shows the **desired sequence**: process/write, commit DB, then reply. The ordering of publishing the reply vs. acking the request, when the manager checkpoints, and how an adapter delivers messages can vary by middleware configuration. Test your actual deployment rather than treating every arrow as a built-in guarantee.

| Boundary | Participating resources | What can roll back? | What does not automatically roll back |
| --- | --- | --- | --- |
| **Manager** transaction manager | Read resources, metadata/JobRepository per config | Changes guarded by the manager's transaction manager | Worker DB writes, independent broker acks |
| **Worker** transaction manager | JDBC connection and enlisted worker resources | DML executed inside the worker transaction | Manager reader state, external HTTP/email |
| **Broker** transaction/ack | Message receive/send, broker acknowledgements | Message delivery/receipt per broker contract | Worker JDBC commit without distributed coordination |
| **Business idempotency** | Business keys, versions, dedupe | Not a transaction; detects reprocessing | Does not protect data without unique constraints/proper workflow |

A `PlatformTransactionManager` in the manager JVM does not make Spring automatically start a transaction in the worker JVM. Spring imperative transactions are bound to the current thread; a message payload cannot carry an active JDBC transaction across processes.

## 3. Why Must the Worker Handler Configure Its Own Transaction?

Spring Batch Integration provides `RemoteChunkingWorkerBuilder`; this builder constructs an integration flow that receives requests and uses `ChunkProcessorChunkHandler` (with a `ChunkProcessor`) to invoke the processor/writer.

**This does not mean the worker automatically opens one DB transaction for the entire request.** If the writer uses autocommit connections, a 100-item request might write 80 items and throw an exception, leaving those 80 items persisted. Even if the manager receives a failure and retries, the outcome is no longer all-or-none.

Do not confuse:

- **Chunk size 100 on the manager** = logical number of items sent per `ChunkRequest`, not a DB commit guarantee at the worker.
- **A `JdbcBatchItemWriter.write(...)` call** = a batch write call, not an automatic application transaction across all SQL without a surrounding transaction.
- **`@Transactional` on individual `process(item)`** = may open per-item transactions, failing to ensure atomicity for the entire request.
- **Spring Integration successfully receiving a request** = the broker delivered the data; it does not mean the target DB committed.

If business rules require **writing either all outputs of a remote chunk or none**, wrap all processing/writing needing atomicity in **a single transaction on the worker** and verify the writer uses the matching manager/datasource.

### Questions to Answer Before Coding

1. Where is `ChunkHandler.handleChunk(...)` invoked?
2. Which thread executes the handler? Does the bean have a Spring proxy?
3. Which transaction manager opens a transaction on the worker?
4. Does `ItemWriter` actually use that transaction's connection or a different resource?
5. If the handler **returns a failed `ChunkResponse` without throwing an exception**, does the transaction roll back?
6. If the DB commit fails or the commit outcome is uncertain, does the worker send a success reply?
7. If the broker redelivers a request, are business outputs written idempotently?

A log line `txActive=true` only proves a transaction is bound to the current thread; **it does not prove** that every datasource/API/broker participates in that transaction.

## 4. What Do ChunkRequest and ChunkResponse Carry?

In Spring Batch Integration 5.x:

- `ChunkRequest<T>.getItems()`: the items sent from manager to worker.
- `ChunkRequest.getSequence()`: sequence number used to correlate requests.
- `ChunkRequest.getJobId()`: numeric identifier provided by the protocol API.
- `ChunkRequest.getStepContribution()`: contribution associated with the Step lifecycle.
- `ChunkResponse.isSuccessful()`: processing status of the request.
- `ChunkResponse.getSequence()`, `getJobId()`, and `getStepContribution()`: metadata for the manager to match and aggregate.
- `ChunkResponse.getMessage()`: diagnostic message when needed.

**Caution:** sequence and ID inside a request are **protocol metadata**, not automatically stable business keys across all restart scenarios. If the manager recreates a different request containing the same items, the sequence number can change. For real idempotency, you need stable business keys like `(batchId, orderId)`, versions, or guaranteed-stable operation IDs.

```text
First attempt:
  ChunkRequest sequence=17 containing orderId 101,102
  Worker A commits DB, but reply is lost

After timeout/restart:
  Manager or broker resends the same items
  Worker B may receive a request with a different sequence/correlation
  Writer must recognize that 101,102 already produced business effects
```

**Never use thread names, queue delivery tags, or transient sequence numbers as unique keys to prevent duplicate writes.** These values are useful for debugging, not guaranteed to stay stable across redeliveries/restarts.

## 5. Business Example: Order Normalization

The manager reads `staging_orders` by `batchId` and sends chunks of up to 100 orders. Workers normalize amounts and write outputs into `normalized_orders`.

Invariants to preserve:

- Each `(batchId, orderId)` has only one normalized result for a given business version.
- If a request fails before DB commit, all DML for that request must roll back if jointly protected.
- If the DB already committed but the reply was lost, re-running the request must not duplicate results.
- The manager is notified of success for a request only after the worker transaction completes.
- Restarts use a stable input snapshot/version without unscheduled changes to processing rules.

### 5.1. Records Sent Over the Wire

```java
import java.io.Serializable;
import java.math.BigDecimal;

// Place each public record in its own Java file in a real deployment.
public record OrderInput(
        String batchId,
        long orderId,
        BigDecimal grossAmount) implements Serializable {}

public record OrderOutput(
        String batchId,
        long orderId,
        BigDecimal normalizedAmount) implements Serializable {}
```

`Serializable` merely illustrates the concept of payloads moving through middleware. Applications must choose an appropriate **serializer/message schema and contract version** (JSON, Avro, Protobuf, or a controlled format), handle compatibility during worker upgrades, and limit payload size and sensitive data. Do not assume arbitrary Java classes can be safely deserialized across all worker versions.

### 5.2. Pure Data Processor

```java
import java.math.RoundingMode;
import org.springframework.batch.item.ItemProcessor;

public final class NormalizeOrderProcessor
        implements ItemProcessor<OrderInput, OrderOutput> {

    @Override
    public OrderOutput process(OrderInput order) {
        if (order.batchId() == null || order.batchId().isBlank()
                || order.grossAmount() == null
                || order.grossAmount().signum() < 0) {
            throw new IllegalArgumentException(
                    "Invalid order: " + order.orderId());
        }
        return new OrderOutput(
                order.batchId(),
                order.orderId(),
                order.grossAmount().setScale(2, RoundingMode.HALF_UP));
    }
}
```

The processor sends no emails, calls no payment APIs, and increments no non-transactional business counters. The same input and processing version yield the same output. If logic depends on exchange rates, tax schedules, or the current timestamp, pin the snapshot/version inside the batch so results are reproducible upon retry.

### 5.3. Writer with a Durable Business Key

PostgreSQL example:

```sql
CREATE TABLE normalized_orders (
    batch_id          varchar(80) NOT NULL,
    order_id          bigint NOT NULL,
    normalized_amount numeric(18, 2) NOT NULL,
    PRIMARY KEY (batch_id, order_id)
);
```

```java
import javax.sql.DataSource;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.context.annotation.Bean;

@Bean
public JdbcBatchItemWriter<OrderOutput> normalizedOrderWriter(
        DataSource workerDataSource) {

    return new JdbcBatchItemWriterBuilder<OrderOutput>()
            .dataSource(workerDataSource)
            .sql("""
                INSERT INTO normalized_orders
                    (batch_id, order_id, normalized_amount)
                VALUES (?, ?, ?)
                ON CONFLICT (batch_id, order_id)
                DO UPDATE SET normalized_amount =
                    EXCLUDED.normalized_amount
                """)
            .itemPreparedStatementSetter((item, ps) -> {
                ps.setString(1, item.batchId());
                ps.setLong(2, item.orderId());
                ps.setBigDecimal(3, item.normalizedAmount());
            })
            .build();
}
```

For a table storing the **current state** per `(batchId, orderId)`, upsert allows reprocessing the same item without creating duplicate rows. However, if the business requires an **append-only ledger**, event history, or `balance = balance + delta`, you must design dedicated keys/deduplication; current-state upsert does not solve every case.

An upsert can also overwrite with stale values if two requests write the same key with **different versions**. If processing rules are versioned, include the version in the idempotency contract and update only when the version is valid. Reconcile final values, not just row counts.

## 6. Configuring the Manager Step (Spring Batch 5.x)

Spring Batch Integration provides `RemoteChunkingManagerStepBuilder`. The sample below assumes an `ItemReader<OrderInput>` and middleware-connected channels already exist:

```java
import org.springframework.batch.core.step.tasklet.TaskletStep;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.integration.chunk.RemoteChunkingManagerStepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.context.annotation.Bean;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.PollableChannel;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
public TaskletStep remoteChunkManagerStep(
        JobRepository jobRepository,
        PlatformTransactionManager managerTransactionManager,
        ItemReader<OrderInput> managerReader,
        MessageChannel outgoingChunkRequests,
        PollableChannel incomingChunkReplies) {

    return new RemoteChunkingManagerStepBuilder<OrderInput, OrderOutput>(
            "remoteChunkManagerStep", jobRepository)
            .chunk(100)
            .reader(managerReader)
            .transactionManager(managerTransactionManager)
            .outputChannel(outgoingChunkRequests)
            .inputChannel(incomingChunkReplies)
            .build();
}
```

This code only configures the **Step on the manager**. The application must also define request/reply broker adapters, converters, authentication, routing, timeouts, publisher confirms, and related features. The builder creates a message-channel writer and consumes replies according to remote chunking mechanics.

**What does NOT happen:** `managerTransactionManager` does not automatically open the writer's transaction on the worker. The manager has transactions for reading/coordination/metadata per its resources, whereas remote processing/writing needs a boundary in the worker JVM. A manager status of `FAILED` does not mean the worker DB definitely rolled back.

Do not measure throughput by the number of **sent** requests. What matters is the number of durably committed outputs and properly processed responses.

## 7. Basic Worker Builder and Limitations to Understand

`RemoteChunkingWorkerBuilder` is convenient for creating a Spring Integration flow that receives requests and invokes the processor/writer:

```java
import org.springframework.batch.integration.chunk.RemoteChunkingWorkerBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.messaging.MessageChannel;

@Bean
public IntegrationFlow basicWorkerFlow(
        MessageChannel incomingChunkRequests,
        MessageChannel outgoingChunkReplies,
        ItemProcessor<OrderInput, OrderOutput> processor,
        ItemWriter<OrderOutput> writer) {

    return new RemoteChunkingWorkerBuilder<OrderInput, OrderOutput>()
            .inputChannel(incomingChunkRequests)
            .outputChannel(outgoingChunkReplies)
            .itemProcessor(processor)
            .itemWriter(writer)
            .build();
}
```

The builder constructs a handler for `ChunkRequest`, yet **there is no worker transaction manager parameter** on this builder API. Therefore, the snippet above **does not guarantee** that all items in a request are written to the DB within a single transaction. If the database runs in autocommit mode and the writer executes multiple statements, partial writes can occur upon failure.

You can apply transaction advice to the Spring Integration handler/consumer, `@Transactional` on a public proxied method, or a `TransactionTemplate` wrapping the entire execution. However, you must define the policy when a handler returns a **failed response** without throwing an exception. Adding an annotation without checking this failure path is insufficient.

## 8. Wrapping the Handler in TransactionTemplate

The pattern below clearly demonstrates the **remote worker's transaction boundary**. It uses Spring Batch 5.x APIs; in Spring Batch 6+, implementation names and configuration options may differ—check the documentation for your exact version.

### 8.1. Chunk Processing Delegate

```java
import org.springframework.batch.integration.chunk.ChunkProcessorChunkHandler;
import org.springframework.batch.core.step.item.SimpleChunkProcessor;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;

@Bean
public ChunkProcessorChunkHandler<OrderInput> chunkDelegate(
        ItemProcessor<OrderInput, OrderOutput> processor,
        ItemWriter<OrderOutput> writer) {

    ChunkProcessorChunkHandler<OrderInput> handler =
            new ChunkProcessorChunkHandler<>();
    handler.setChunkProcessor(
            new SimpleChunkProcessor<>(processor, writer));

    return handler; // Spring initializes the bean and validates properties.
}
```

`ChunkProcessorChunkHandler` translates a `ChunkRequest` into a `ChunkProcessor` invocation and builds a `ChunkResponse`. It is a delegate; **wrapping the delegate in a transaction is the explicit responsibility of the worker configuration** in this pattern.

### 8.2. TransactionTemplate Wrapping Entire Process/Write

```java
import java.util.Objects;

import org.springframework.batch.integration.chunk.ChunkHandler;
import org.springframework.batch.integration.chunk.ChunkRequest;
import org.springframework.batch.integration.chunk.ChunkResponse;
import org.springframework.batch.integration.chunk.ChunkProcessorChunkHandler;
import org.springframework.context.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@Bean
public ChunkHandler<OrderInput> transactionalChunkHandler(
        PlatformTransactionManager workerTransactionManager,
        ChunkProcessorChunkHandler<OrderInput> chunkDelegate) {

    TransactionTemplate txTemplate =
            new TransactionTemplate(workerTransactionManager);

    return (ChunkRequest<OrderInput> request) ->
            Objects.requireNonNull(txTemplate.execute(status -> {
                try {
                    ChunkResponse reply =
                            chunkDelegate.handleChunk(request);

                    // Some handlers return FAILED instead of throwing an exception.
                    if (!reply.isSuccessful()) {
                        status.setRollbackOnly();
                    }
                    return reply;
                } catch (Exception error) {
                    status.setRollbackOnly();
                    throw new IllegalStateException(
                            "Remote chunk processing failed", error);
                }
            }));
}
```

**What this code protects:**

1. `txTemplate.execute(...)` opens a transaction **on the worker thread handling the request**.
2. `process + write` execute inside that transaction, provided DB statements use the matching transaction manager/datasource.
3. If the delegate throws an exception, the transaction rolls back.
4. If the delegate **returns `reply.isSuccessful() == false`**, we explicitly call `setRollbackOnly()` so DML is not committed while reporting request failure.
5. If transaction commit fails, the template throws an exception; the handler cannot emit a success reply after a failed commit as if it succeeded.
6. Upon success, the template call finishes before the integration flow sends the reply.

**Distinguish two error policies:**

- **Return failed response after rollback:** the manager gets failure details; the inbound adapter may ack the request since the handler returned normally. Do not expect the broker to redeliver automatically.
- **Throw exception to the broker listener:** the adapter may nack/requeue the request per policy, but the manager might only see a timeout, and the same request could loop endlessly without a retry budget/DLQ.

The pattern above uses the first option when the handler returns a failed response. If your problem requires broker redelivery, change the error path and configure the adapter accordingly; **do not mix both mechanisms haphazardly**.

### 8.3. Wiring the Transactional Handler into IntegrationFlow

```java
import org.springframework.batch.integration.chunk.ChunkHandler;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.messaging.MessageChannel;

@Bean
public IntegrationFlow transactionalWorkerFlow(
        MessageChannel incomingChunkRequests,
        MessageChannel outgoingChunkReplies,
        @Qualifier("transactionalChunkHandler")
        ChunkHandler<OrderInput> transactionalChunkHandler) {

    return IntegrationFlow.from(incomingChunkRequests)
            .handle(transactionalChunkHandler, "handleChunk")
            .channel(outgoingChunkReplies)
            .get();
}
```

This flow is an **alternative** to `basicWorkerFlow` in section 7—**do not enable both flows simultaneously consuming the same requests**. You still need to configure inbound/outbound broker adapters, message conversion, reply routing/correlation, concurrency, error channels, and acknowledgements.

When replacing the builder with a custom flow, test the entire request/reply protocol—especially response identity and how the manager merges `StepContribution`—rather than checking only that SQL writes succeeded.

### 8.4. If Using `@Transactional` Instead of `TransactionTemplate`

You can place `@Transactional(transactionManager = "workerTransactionManager")` on a public method invoked via a Spring AOP proxy, wrapping the entire chunk execution. However, **an annotation does not automatically roll back when the method returns a failed `ChunkResponse` without throwing an exception**. In that case you must:

- Throw an exception according to the appropriate policy, or
- Mark the current transaction rollback-only, or
- Use a programmatic wrapper like the one above.

Additionally, calling a method within the same class (`this.handleChunk(...)`) can bypass the proxy in standard Spring AOP mode. Tests must verify real transactions, not merely the presence of the annotation.

## 9. A Failed ChunkResponse Does Not Automatically Mean Rollback

A `ChunkHandler` may choose to throw an exception when rollback and request redelivery are desired, or return a `ChunkResponse` indicating failure. These two paths have different impacts on the broker and transaction.

| Execution path | Illustrative TransactionTemplate reaction | Possible messaging behavior |
| --- | --- | --- |
| Delegate returns successful response | Commits worker DB if commit succeeds | Sends success reply then acks per policy |
| Delegate returns failed response | Calls rollback-only, returns failed reply | Manager learns of error; broker may ack request |
| Delegate throws RuntimeException/Exception | Rolls back, propagates error to listener | Adapter may nack/requeue/DLQ |
| DB commit fails after delegate reports success | TransactionTemplate throws exception | No valid success reply sent; requires retry/reconciliation |
| Worker process crashes unexpectedly | Uncommitted DB transaction usually rolls back; commit uncertain at boundary | Request may be redelivered or time out |

**Why inspect the response?** A handler might execute several statements, catch an exception, and convert it into a failure status. If a transaction interceptor checks only **whether the method threw an exception**, the “return FAILED” path could commit at the JDBC level as if it succeeded.

**Do not use `noRollback(...)` to mask DB errors** without understanding the transaction's rollback-only state. Many SQL errors render a transaction unfit to continue. Retry/skip designs must be proven with real DB tests.

## 10. Broker Ack and DB Commit Are Not Automatically Atomic

The most critical failure window lies between **worker DB commit**, **publishing the reply**, and **acking the request**.

```mermaid
sequenceDiagram
    participant B as Broker
    participant W as Worker
    participant DB as Worker DB
    participant M as Manager
    B->>W: ChunkRequest #17
    W->>DB: BEGIN / process + write
    DB-->>W: COMMIT OK
    Note over W,DB: Window A: crash after DB commit
    W->>B: Publish ChunkResponse #17
    Note over W,B: Window B: crash after reply before ACK
    W->>B: ACK request
    B->>M: Deliver reply
    Note over B,M: Lost reply can cause manager to wait/timeout
```

There is no default **single local JDBC transaction** that simultaneously commits the DB, publishes a broker message, acks the request, and updates `JobRepository` on the manager.

### Choices and Trade-offs

| Strategy | Benefit | Limitation |
| --- | --- | --- |
| Ack after DB commit | Reduces risk of losing a request before DB writes | Crash between commit and ack creates duplicate delivery |
| Broker transactions for receive/reply | Coordinates message receipt/sending per broker | Does not automatically make broker and JDBC commits atomic |
| XA/JTA/distributed transactions | Coordinates multiple resources if all support it | High cost and operational complexity; not available by default |
| At-least-once + idempotent DB effects | Recovers from redelivery without duplicating business outcomes | Requires unique keys/dedupe/versions and race testing |
| Transactional outbox | Emits events after DB output commits | Publisher can still send duplicates; consumer must be idempotent |

A realistic guarantee is usually **at-least-once delivery, idempotent business effects**, rather than exactly-once execution. A worker may run the same callback multiple times, yet business outputs remain correct when idempotency is enforced.

**Beware of “ack before commit”.** If a worker acks the request first and then the DB rolls back or the JVM crashes, the broker may never redeliver that request. The manager can then time out or lose work. Define commit/ack ordering clearly and provide a recovery path.

## 11. Idempotency: Item-Level, Request-Level, and Reply-Level

### 11.1. Item-Level — Mandatory Defense Layer

The key `(batchId, orderId)` remains stable even if the manager resends the same item under a new request sequence. That is why unique constraints/upserts in our example are effective against duplicate rows.

If an item represents an accumulative operation or append-only event, you need an operation ID and a suitable dedupe table; never assume current-state upserts suffice for every business case.

### 11.2. Request-Level — Reducing Full-Chunk Reprocessing

A request-state table can look like:

```sql
CREATE TABLE processed_chunk_requests (
    operation_id varchar(120) PRIMARY KEY,
    payload_hash varchar(64) NOT NULL,
    committed_at timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

**Correct rule:** record the `DONE` marker and all business outputs inside **the same DB transaction**. When a worker crashes before commit, both outputs and marker roll back; when it crashes after commit, both exist together. A worker receiving the same operation ID again can recognize it was already processed.

**Incorrect rule:** checking with `SELECT exists` followed by `INSERT` without a unique constraint/locking; two workers can both see “not processed” and both write. Never record `DONE` in a separate transaction **before** writing outputs, as crashing after the marker causes retries to skip unfinished work.

Request deduplication is valid only when `operation_id`/payload hash is genuinely stable by contract. An ID based solely on `ChunkRequest.getSequence()` is insufficient if the manager generates a new request containing the same items after restart.

### 11.3. Reply-Level — Avoiding Double-Counting StepContribution

When a worker has sent a reply but has not yet acked the request, the broker may redeliver; the manager may receive two replies for the same request. Manager-side correlation/deduplication prevents double-counting `StepContribution`. However, **manager-side dedupe does not replace worker-side idempotency**: the worker may already have written to the DB again before the reply arrived.

Inspect your actual implementation/adapter for how replies are matched by sequence/job ID and how redeliveries are handled. Do not build an extra counter based on received message counts and treat it as committed item counts.

## 12. Transactional Outbox for External Side Effects

A processor sending emails, emitting events, or calling a payment API can trigger side effects **before the DB commits**. If the writer fails, the chunk rolls back and is re-dispatched, causing the side effect to happen twice.

```java
// Anti-pattern: emitting events outside the JDBC transaction inside the processor.
public OrderOutput process(OrderInput order) {
    notificationClient.send("ORDER_NORMALIZED", order.orderId());
    return normalize(order);
}
```

For events that must be emitted after DB writes succeed, use a **transactional outbox**:

1. The processor generates output and event metadata without calling the broker directly.
2. The writer writes outputs and an outbox row with a unique `eventId` **inside the same worker DB transaction**.
3. After commit, a separate publisher reads from the outbox and sends events to the broker.
4. Consumers use `eventId` to deduplicate if the publisher crashes between sending and marking delivered.

```mermaid
flowchart LR
    W["Worker DB transaction"] --> D["Write normalized_orders"]
    W --> O["Write batch_outbox"]
    D --> C["Commit/rollback together"]
    O --> C
    C --> P["Outbox publisher"]
    P --> MQ["Broker/API"]
    MQ --> I["Idempotent consumer"]
```

This pattern does not provide exactly-once delivery by itself. If the publisher crashes after the broker receives the event but before updating `published_at`, the same event may be sent again. Furthermore, a business event outbox is **distinct** from remote chunking's `ChunkResponse`; do not replace the manager reply mechanism without a complete protocol design.

## 13. Retry, Redelivery, and Restart: Three Different Layers

- **In-worker retry:** re-attempts a transient error within a request, possibly at the DB/service layer; needs backoff and limits.
- **Broker redelivery:** the same message is redelivered upon missing ack/nack or dropped connection, possibly to a different worker.
- **Manager job restart:** the manager recovers from `JobRepository` and reader state, potentially recreating/resending unacknowledged items.

These are not equivalent. One failure can trigger multiple retry layers; if each layer has its own policy, total actual attempts can multiply rapidly.

### Dangerous Restart Example

1. Manager reads 100 items and sends a request.
2. Worker writes/commits 100 outputs.
3. Worker fails to send reply; manager becomes `FAILED` or crashes.
4. On restart, the reader/manager may re-read/resend some items.
5. If the writer accumulates `balance = balance + delta`, values are double-counted.
6. If the writer uses stable business keys and idempotent writes, data remains accurate.

**Never infer “message not visible in queue = processing finished”.** It may have been acked with a lost reply, moved to a DLQ, or held unacked by a consumer. Check broker state, DB state, and `JobRepository` together.

### Error Classification and Policy

| Error type | Retry? | Skip/fail? | Notes |
| --- | --- | --- | --- |
| Deadlock/transient DB | Yes, bounded/backoff | Fail when budget exhausted | Avoid retry storms when DB is saturated |
| Invalid schema/missing key | Usually do not retry heavily | Fail/DLQ or skip per business rules | Never silently drop mandatory data |
| Broker timeout | Unknown if worker committed | Reconcile before retrying | Timeout does not prove rollback |
| Uncertain commit result | Avoid assumptions | Inspect DB/idempotency | May already be committed server-side |
| Repeating poison message | Never retry infinitely | DLQ/alert/runbook | Do not block all other requests |
| Worker crash | Redelivery/restart | Inspect state | Requires duplicate-effect protection |

Even though the manager builder inherits some fault-tolerance APIs, **do not assume local chunk Step skip/retry rules carry over unchanged to remote workers**. The worker handler, broker adapter, and manager have distinct responsibilities; test real failure paths.

## 14. Worker Scope and Thread Safety

Remote chunking workers typically consume messages via Spring Integration and may process multiple requests concurrently across multiple consumer threads.

| Component | Risk under concurrency | Mitigation |
| --- | --- | --- |
| Singleton processor holding `currentTenant` field | Mixes tenants across two requests | Pass tenant in payload; use local variables/immutable config |
| Writer holding `Connection` in a field | Unsafe sharing of JDBC connection/transaction | Thread-bound DataSource + transaction manager |
| Handler holding results list in a field | Items from requests A/B get mixed | Keep state strictly within method scope |
| Custom `ThreadLocal` without cleanup | Subsequent worker sees prior context | `try/finally` + `remove()` |
| In-memory `HashSet` dedupe | Lost on crash and races across JVMs | Unique constraints/DB transactions |
| Excessive consumer prefetch | Many unacked messages, DB pool exhaustion | Cap consumers/prefetch/queues, measure pool waits |

`@StepScope` binds beans to a `StepExecution` in Spring Batch; **it is not a built-in scope per message handler**. If the worker has no valid Step context established, SpEL `stepExecutionContext['tenantId']` will not work like in remote partitioning readers. For remote chunking, embed business metadata in payloads with an explicit schema/version.

With imperative transactions, new threads do not inherit the manager's transaction. Each worker call to `TransactionTemplate.execute(...)` can open its own transaction with the proper manager; never pass an active-transaction `EntityManager`/`Connection` across consumer threads or JVMs.

## 15. Choosing a Model by Bottlenecks and Resources

Remote chunking can scale the processor/writer tier, yet **the manager reader can remain the single bottleneck**.

| Bottleneck | Symptoms | Mitigation |
| --- | --- | --- |
| Manager reader | Low items/s, slow source DB query | Optimize reader/indexes or consider partitioning if reads must scale out |
| Serialization/network | Large payloads, rising GC/bytes/chunk | Trim payloads, choose serializer, tune chunk size |
| Broker | Queue backlog, slow publish confirms | Queue capacity/partitioning, cap inflight requests |
| Worker processor | High CPU, high p95 latency | Scale workers under control, keep logic stateless |
| Writer/DB | DB lock waits, pool pending, rising commit latency | SQL batching/indexes, concurrency, transaction duration |
| Reply flow | Reply queue backlog, timeouts, duplicates | Tune consumer/correlation/reply handling |
| Retry/redelivery | Rising message attempts, flat output throughput | Classify errors, backoff, DLQ, idempotency |

Suppose 4 worker JVMs each process 2 concurrent requests, and each 100-item request takes 0.5 seconds; ideal processing capacity is:

\[
T \approx \frac{4 \times 2 \times 100}{0.5}
= 1,600\ \text{items/s}
\]

If the manager can read only 700 items/s or the target database can commit stably at only 900 items/s, the overall job cannot reach 1,600 items/s. Retries/redeliveries and broker overhead reduce effective throughput even further.

**Do not choose chunk size solely to reduce message count.** Larger chunks can improve JDBC batching, but they hold transactions open longer, increase payload/heap size, lengthen timeouts, and force more items to re-run after failures. Benchmark multiple chunk sizes on the same snapshot, policy, and DB/broker capacity.

## 16. Pre-Production Fault-Injection Matrix

Run tests in an environment with a transactional database and production-like middleware. Do not merely mock the processor and conclude transactions work properly.

| Test case | Fault injection | Evidence to capture |
| --- | --- | --- |
| Worker without transaction | Writer fails after several SQL statements | Observe partial write risk and fix configuration |
| Handler with `TransactionTemplate` | Writer writes partially then throws error | **Zero** uncommitted outputs remain from the failed chunk |
| Handler returns failed response | Return `isSuccessful=false` after DML | Rollback-only works; manager receives proper failure |
| DB commit fails | Simulate failure right at commit | No false success reply sent; DB state reconciled |
| Worker crashes after DB commit | Kill before reply | Redelivery produces no duplicate/incorrect results |
| Reply sent, request unacked | Kill before ack | Duplicate reply/request produces no double effect |
| Ack before commit (negative test) | Crash after ack before DB commit | Detect lost requests; rule out unsafe flow |
| Manager crashes after sending | Kill manager while workers/broker stay up | Clean restart, all data remains complete |
| Concurrent duplicates | Two workers receive the same business key | Constraints/locking protect properly |
| Worker poison message | Invalid input schema | Bounded fail/DLQ, no queue blockage |
| Worker pool saturation | Increase consumers/prefetch | DB pool/locks/queues do not collapse |
| External side effect | Call API then fail DB | Detect duplicates, verify outbox/idempotency |
| Serializer upgrade | Mixed worker versions | Compatibility/rollout does not corrupt payloads |

### Core Test: Request Rollback and Redelivery

1. Manager sends chunk A containing `orderId` 1–100.
2. Worker writes data for 80 items and gets an injected exception before commit.
3. If the worker transaction covers all DML, the DB has **zero items committed from request A**.
4. Retry the chunk with a healthy writer; the DB contains all 100 items, none missing.
5. Redeliver the same chunk once more; there are still 100 business keys with accurate values.
6. Kill the worker after commit before reply; restart the manager and reconcile data after the request reappears.
7. Verify counts/correlations on both manager and broker, not just target data.

### Illustrative Reconciliation SQL (PostgreSQL)

```sql
-- Find source keys without output (when every input must produce an output).
SELECT s.order_id
FROM staging_orders s
LEFT JOIN normalized_orders o
  ON o.batch_id = s.batch_id
 AND o.order_id = s.order_id
WHERE s.batch_id = :batchId
  AND o.order_id IS NULL;

-- Find outputs that do not belong to the input snapshot.
SELECT o.order_id
FROM normalized_orders o
LEFT JOIN staging_orders s
  ON s.batch_id = o.batch_id
 AND s.order_id = o.order_id
WHERE o.batch_id = :batchId
  AND s.order_id IS NULL;

-- Total count and total amount.
SELECT COUNT(*) AS output_count,
       SUM(normalized_amount) AS total_amount
FROM normalized_orders
WHERE batch_id = :batchId;
```

If the processor filters, skips, or aggregates, adjust expectations to match business rules. A unique constraint can drive duplicate rows to zero, yet it does not prove **no rows are missing or wrong amounts were written**. Verify key sets and expected checksums/totals.

## 17. Runbook When Replies Are Lost or Manager Is `FAILED`

1. Record `JobExecutionId`, `StepExecutionId` on the manager, `batchId`, request correlation, timestamps, and input snapshot.
2. Inspect request/reply queues: ready/unacked counts, redelivery counts, DLQ, publisher confirms, and adapter errors.
3. Trace worker logs/traces by correlation to locate handler start, processor/writer errors, and DB begin/commit/rollback.
4. Check DB outputs by business key and dedupe/outbox markers; distinguish **definitely rolled back, definitely committed, or uncertain**.
5. Inspect external side effects (emails, APIs, events, downstream systems) before replaying.
6. Do not blindly restart overlapping `JobInstance` runs on the same snapshot without confirming isolation.
7. Fix infrastructure or data root causes; verify transaction manager, retry budget, DLQ, and idempotency.
8. Restart/replay using the designed protocol and supported Spring Batch/middleware paths.
9. Reconcile the entire batch after recovery; publish downstream only once mandatory data checks pass.

**Signals requiring alerts:** worker reports success while DB output is missing; manager completed while related messages remain in DLQ; continuously climbing redeliveries; rising DB pool pending/lock waits; same business key overwritten out of version order; duplicate replies skewing Step counters.

## 18. Design Mistakes to Avoid

| Mistake | Impact | Fix |
| --- | --- | --- |
| Treating manager transaction as worker transaction | Worker DML escapes intended rollback | Create explicit worker transaction |
| Treating JDBC batch as an automatic transaction | Can partially commit | Wrap `process + write` with proper transaction manager |
| Using `@Transactional` only per item | Request is not atomic | Place boundary at handler/chunk |
| Failed response without exception commits | Partial writes while manager sees FAILED | Check `isSuccessful` and mark rollback-only |
| Sending success reply before DB commit | False success reporting | Commit before returning success |
| Acking request before commit | Crash can lose work | Safe ack/transaction protocol + recovery |
| Deduplicating via transient sequence | Restart resends same items under new sequence | Stable business key/operation ID |
| Deduplicating in RAM | Races/state lost across JVMs | DB constraints/atomic markers |
| Marking DONE before output in separate tx | Skips outputs after crash | Put marker in the same DB transaction |
| Calling API/broker inside processor | Repeated side effects after rollback | Outbox/saga/idempotency |
| Assuming worker has `@StepScope` ready | Wrong context resolution or scope error | Explicit metadata in payload/headers |
| Unbounded retries | Poison messages, overloaded DB/broker | Budgets, backoff, DLQ |
| Adding workers without measuring manager reader | Only increases backlog/DB locks | Benchmark end-to-end |
| Counting responses instead of committed data | Overcounting on duplicate replies | Correlation/dedupe/reconciliation |

## 19. Production Checklist for Remote Chunk Worker Transactions

- [ ] Manager reader, worker processor/writer, and request/reply channels are clearly defined.
- [ ] Remote chunking is distinguished from remote partitioning.
- [ ] Worker DB transaction encompasses all DML in the request requiring atomicity.
- [ ] Worker transaction manager accurately manages the writer's datasource/connection.
- [ ] Exceptions **and failed responses** trigger rollback when required by business rules.
- [ ] Success replies are never sent before worker DB commit succeeds.
- [ ] Broker ack/reply/redelivery are configured per the adapter and tested.
- [ ] When a worker commits and crashes before replying, re-executing the request remains safe.
- [ ] Stable business keys/operation IDs, unique constraints, and versioning rules exist.
- [ ] Any dedupe marker commits alongside outputs and tolerates concurrent duplicates.
- [ ] Processor is stateless; handlers/writers/listeners remain thread-safe under higher consumer concurrency.
- [ ] Connections/transaction contexts are never shared across threads or JVMs.
- [ ] Do not assume `@StepScope` on workers without a valid Step context.
- [ ] Events/APIs use outbox/idempotency rather than assuming DB rollback protects them.
- [ ] Input snapshots, message schemas, and business versions are not altered arbitrarily on restart.
- [ ] Retries, timeouts, DLQs, broker prefetch, and consumer concurrency have explicit limits.
- [ ] Monitor queue lag, duplicates/redeliveries, commit latency, DB locks, and committed throughput.
- [ ] Tested crashes before/after commit, before/after reply, before/after ack, and manager restarts.
- [ ] Reconciled missing/extra keys, checksums, and business data after failures.
- [ ] Runbook exists to resolve uncertain commits before replaying or publishing.

## 20. Self-Assessment Questions and Exercises

1. In remote chunking, why does having a manager transaction not guarantee worker SQL statements roll back with the manager?
2. How do remote chunking and remote partitioning differ regarding reader, `StepExecution`, and checkpoints?
3. If a worker writer writes 80 out of 100 items and throws an error, what condition guarantees all 80 DML statements roll back?
4. Why must you inspect `ChunkResponse.isSuccessful()` rather than relying solely on exceptions?
5. If a worker commits to the DB and crashes before replying, what can the manager do? How do you prevent duplicate writes?
6. Why can acking the broker before DB commit cause lost work when a worker dies?
7. If the same operation is dispatched concurrently to two workers, why is `SELECT exists` without a unique constraint/lock insufficient?
8. Why is `request.getSequence()` not a reliable business idempotency key across restarts?
9. How does wrapping `TransactionTemplate` around the writer alone differ from wrapping the entire handler when the processor also writes to the DB?
10. Can a remote chunking worker use `stepExecutionContext['tenantId']` by default? Why or why not?
11. The manager reader achieves 600 items/s while workers collectively handle 3,000 items/s. Will adding more workers make the job faster?
12. Design a fault-injection plan at three points—**after commit before reply**, **after reply before ack**, and **before commit**—and specify the exact reconciliation SQL/queries.

## References

APIs and models to cross-check against your running version:

- [Spring Batch Integration — Externalizing Batch Execution](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html) — remote chunking manager/worker model.
- [RemoteChunkingWorkerBuilder — Spring Batch 5.2 API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/RemoteChunkingWorkerBuilder.html) — flow, processor, writer, input/output channels.
- [ChunkProcessorChunkHandler — Spring Batch 5.2 API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/ChunkProcessorChunkHandler.html) — request and response handling.
- [ChunkHandler — Spring Batch 5.2 API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/ChunkHandler.html) — conditions for throwing exceptions when rollback and redelivery are needed.
- [RemoteChunkingManagerStepBuilder — Spring Batch 5.2 API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/RemoteChunkingManagerStepBuilder.html) — building the manager Step with reader, transaction manager, and request/reply.

**Remember:** Remote chunking distributes **where execution happens**, without automatically creating a shared transaction across manager, worker, and broker. Explicitly place a transaction around worker process/write, never send success before commit, understand ack/redelivery semantics, and protect data with **idempotency + correlation + reconciliation**. Only after testing failure windows before/after commit, reply, and ack is the architecture ready to run safely at scale.
