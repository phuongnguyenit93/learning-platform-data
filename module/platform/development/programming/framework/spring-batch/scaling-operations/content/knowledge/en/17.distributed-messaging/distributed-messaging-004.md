# Chunk Response and Acknowledgement in Spring Batch Remote Chunking

## 1. Why Separate *Response* from *Acknowledgement*?

In **Spring Batch remote chunking**, the **manager** reads and groups items into chunks, then sends `ChunkRequest` messages to **workers** via middleware. A worker processes/writes the chunk and sends back a `ChunkResponse`. At the same time, middleware such as JMS or AMQP has its own **acknowledgement (ACK)** mechanism to know whether a message delivery has been accepted by a consumer under broker rules.

These two signals answer **two different questions**:

- **Chunk response:** *Which chunk's processing result is the worker reporting? Did it succeed or fail? How much did it contribute to step metrics?*
- **Broker ACK:** *Has the consumer/session confirmed a message delivery to the middleware? Does the message still need to be redelivered?*

In particular, **a successful response does not guarantee the business action happened only once system-wide**. A worker may have committed the database and then crashed before sending the response or ACKing the request; the broker may redeliver the same chunk to another worker. Conversely, a reply may be ACKed off the broker and then lost in the manager's RAM buffer before Batch aggregates the result.

This lesson belongs to the **Distributed Messaging** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The module's goal is scaling Spring Batch for large data workloads through multi-threaded steps, parallel steps, partitioning, and distributed processing; measuring bottlenecks; maintaining thread safety; handling retry/restart; and choosing architectures for actual resources. To scale safely, you must understand both Batch-layer responses and messaging-layer delivery semantics.

After this lesson, you will be able to:

1. Read and inspect the actual properties of `ChunkResponse` under the Spring Batch 5.2 API.
2. Distinguish `ChunkResponse.isSuccessful()`, `JMS ACK`, `JMSRedelivered`, and DB commits.
3. Understand how the manager receives replies, aggregates `StepContribution`, and raises errors on failed or mismatched responses.
4. Design safely for lost replies, redelivery, timeouts, idempotency, and restarts.
5. Build a test suite simulating crashes at each boundary along with operational metrics to reconcile.

> **Version note:** Java examples use **Spring Batch 5.2.x**, Spring Batch Integration, Spring Integration 6.x, Java 17+, and `jakarta.jms`. In Spring Batch 6.x, some accessor names changed (e.g., `getJobInstanceId()`); do not copy 6.x APIs into 5.2 exercises.

## 2. Diagram of Three Confirmation Types

```mermaid
sequenceDiagram
    autonumber
    participant M as Manager Step
    participant RQ as JMS request queue
    participant W as Worker
    participant DB as Worker DB
    participant PQ as JMS reply queue
    M->>RQ: ChunkRequest(jobId, sequence, items, contribution)
    RQ->>W: Deliver request
    W->>DB: Process and write chunk
    DB-->>W: COMMIT
    W->>PQ: ChunkResponse(success, sequence, jobId, contribution)
    Note over RQ,W: ACK/commit request delivery per JMS session
    PQ->>M: Deliver reply
    Note over PQ,M: ACK/commit reply delivery per JMS session
    M->>M: Validate response, update StepExecution contribution
```

The diagram shows a **logical sequence**—it does not dictate that the request ACK always happens strictly between publishing the reply and delivering the reply. Actual ACK timing depends on the listener container, transaction boundaries, and how the adapter handles exceptions. If any of those operations fails, there is no default single transaction forcing all sides to roll back together.

| Event | Who Emits It? | Guarantee Layer | What It Does Not Prove |
| --- | --- | --- | --- |
| Worker **DB commit** | Worker's database/transaction manager | Changes inside that DB transaction are committed | Whether the broker ACKed the request or the manager received the reply |
| `ChunkResponse.isSuccessful() == true` | Spring Batch Integration protocol | Worker handler reported processing success for the run logic | Exactly-once on external APIs/DBs or guaranteed reply arrival at the manager |
| **JMS request ACK** | Request-receiving session/consumer | Broker considers that request delivery confirmed | Whether the worker sent or the manager received the reply |
| **JMS reply ACK** | Reply-receiving session/consumer | Broker can remove the reply from the queue | Whether the manager durably recorded/aggregated the response |
| `StepExecution=COMPLETED` | Spring Batch manager | Step completed per Batch metadata/status | Zero replays or duplicate external side effects outside Batch |

Do not call all of these events "chunk ACK": vague naming leads operators to retry in the wrong place and misjudge how far data has actually been processed.

## 3. What Does `ChunkResponse` Contain?

In Spring Batch **5.2**, class `org.springframework.batch.integration.chunk.ChunkResponse` implements `Serializable`. The Javadoc defines typical constructors:

```java
public ChunkResponse(
        int sequence,
        Long jobId,
        StepContribution stepContribution);

public ChunkResponse(
        boolean status,
        int sequence,
        Long jobId,
        StepContribution stepContribution);

public ChunkResponse(
        boolean status,
        int sequence,
        Long jobId,
        StepContribution stepContribution,
        String message,
        boolean redelivered);
```

Along with accessors:

```java
int getSequence();
Long getJobId();
StepContribution getStepContribution();
boolean isSuccessful();
boolean isRedelivered();
String getMessage();
```

| Property | Explanation | Watch Out For |
| --- | --- | --- |
| `sequence` | Chunk sequence number in the request/response protocol | Not globally unique; not a delivery attempt count |
| `jobId` | In Spring Batch 5.2, the **JobInstance ID** linked to the request | Not `JobExecution ID` or `JMSMessageID` |
| `stepContribution` | Chunk's contribution to step statistics/status | Not a DB receipt or XA transaction |
| `isSuccessful()` | Success/failure outcome from the chunk handler | Does not guarantee the response reached the manager or data was not reprocessed |
| `getMessage()` | Error message/explanation depending on constructor and handler | May be `null`; avoid placing PII or sensitive stack traces here |
| `isRedelivered()` | Redelivery flag on the **response** in the Batch protocol | Not automatically equal to JMS `JMSRedelivered` on the **request** |

**Version distinction:** in Spring Batch 5.2, use `getJobId()`; in newer Spring Batch 6.x APIs, the accessor is named `getJobInstanceId()`. In both versions, never assume this is the ID of an individual job execution run.

### 3.1. Success, Failure, and Error Messages

`isSuccessful()` indicates whether the handler reported success; `getMessage()` may provide an error description or operational details. When a response fails, the manager must treat it as a chunk processing failure—never count it as a successful business ACK merely because the message arrived.

With standard Spring Batch Integration setup, handlers/builders create the appropriate `ChunkResponse`. Regular applications **should not fabricate substitute replies** or flip the `successful` flag on a message after the writer has failed.

If a worker catches an exception and **fabricates a success response**, the manager may record false metrics and mark the step complete even though business changes never committed. If intentionally skipping a bad record, skipping must follow a bounded data policy and be reflected accurately in `StepContribution`.

### 3.2. How Is `StepContribution` Used?

`StepContribution` carries counts and step contribution data under Spring Batch mechanics, potentially including write/filter/skip counts and related values. Workers send the updated contribution back to the manager; the manager-side writer implements `StepContributionSource` so the job integrates results into `StepExecution`.

Note that **read count** is typically governed by the manager reader, while **write/filter/skip** depend on worker processing and how contributions are aggregated. Do not try to deduce exact SQL execution counts from a single count field: `UPDATE ... WHERE` might affect 0 rows on replay while the worker still receives items and executes logic.

### 3.3. The `redelivered` Flag on Responses

`ChunkResponse` has a constructor:

```java
public ChunkResponse(ChunkResponse input, boolean redelivered);
```

Spring Batch Integration also provides `JmsRedeliveredExtractor`; its `extract(ChunkResponse input, @Header("jms_redelivered") boolean redelivered)` method can create a new response carrying the redelivery flag taken from **the JMS header of the current message**, when the flow is configured to use that extractor.

Therefore:

- `ChunkResponse.isRedelivered()` is a flag **inside the response payload**; its exact meaning depends on how the handler/flow sets it.
- `JMSRedelivered` is the flag of the corresponding **JMS delivery**, reported by the provider/adapter.
- A redelivered **request** does not automatically produce a **response** with `isRedelivered()==true`, unless the flow is explicitly designed to propagate/generate that signal.
- The redelivery flag cannot prove whether a DB commit did or did not occur.

In tests, check both `jms_redelivered` at the relevant adapter and `isRedelivered()` at the manager if the application relies on detecting redelivered replies.

## 4. Identity Layers and Correlation

Example request and response:

```text
ChunkRequest:
    jobId=501, sequence=12, items=[order-701, order-702]

ChunkResponse:
    jobId=501, sequence=12, successful=true
    stepContribution=...

JMS request envelope:
    JMSMessageID=ID:broker:987
    JMSCorrelationID=<optional routing value>

JMS reply envelope:
    JMSMessageID=ID:broker:1234
    JMSCorrelationID=<optional routing value>
```

`jobId` and `sequence` belong to the chunk protocol; `JMSMessageID` belongs to the transport. `JMSCorrelationID` and the Spring Integration header `correlationId` are **not automatically the same thing**. Replies can arrive out of send order: a slow worker processes sequence 10 while another returns sequence 11 first.

Every request/response should be observed with a **sufficiently distinguishing context**: JobInstance ID, application JobExecution ID/run ID, step name, sequence, worker ID, delivery attempt, and logical operation key. However, not all of these values are fields on `ChunkResponse`: several must be added via application-managed tracing, logs, or headers.

### 4.1. Duplicate `sequence` Across Jobs Is Not an Error

Sequence is a chunk index, not a global UUID. `(jobId=501, sequence=1)` and `(jobId=502, sequence=1)` are distinct requests. When the same JobInstance restarts, the JobExecution ID changes; requests from the prior run may still linger in the broker. Thus, checking only `sequence` or only `JMSMessageID` is insufficient to protect business state.

### 4.2. Wrong JobInstance ID Is a Serious Routing Error

Per the `ChunkMessageChannelItemWriter.getNextResult()` API, the manager can throw `IllegalStateException` if a response carries a **different JobInstance ID** than the job currently waiting. This usually indicates multiple managers sharing a reply queue without proper routing/selectors, or a stale reply from another job entering the current consumer.

Never "fix" this by silently ignoring mismatched-ID responses: the reply may already have been ACKed off the queue, starving the rightful manager forever. Separate reply destinations per manager/run or enforce tested routing/selectors.

### 4.3. Header Mappers Can Drop Correlation

Spring Integration uses headers like `correlationId`, `sequenceNumber`, and `sequenceSize` to organize and correlate messages. Passing through a JMS adapter, the header mapper can map, filter, or rename user properties; a misconfiguration can let a reply reach the manager yet fail aggregation.

Inspect messages at **four points**:

```text
A  Manager outbound channel      → ChunkRequest + required headers
B  Worker inbound channel        → ChunkRequest + required headers
C  Worker outbound reply channel → ChunkResponse + required headers
D  Manager inbound reply channel → ChunkResponse + required headers
```

Starting in **Spring Integration 7.0.6+**, inbound user property mapping changed, requiring an explicit allowlist for application-needed headers. On Spring Integration 6.x, use the mapper/API appropriate for that exact version; do not blindly copy newer constructors into 6.x.

## 5. Three Types of Acknowledgement Along One Path

### 5.1. Request-Delivery ACK

The broker delivers `ChunkRequest` to the worker. Once the JMS session confirms delivery, the broker normally stops redelivering that request. Configuring a **transacted** listener allows rollback and redelivery when the handler throws an exception to the container.

However, if an `errorChannel` or handler **swallows** the exception and lets the flow finish normally, the container may commit the JMS delivery even though DB processing failed. Verify error propagation in Spring Integration rather than merely checking `sessionTransacted=true`.

### 5.2. Application-Level Response

`ChunkResponse` is a **new** message carrying chunk results from worker to manager. It can report success or failure, and does not imply the broker has or has not ACKed the request in one fixed way. A worker can:

- **Commit DB then return a success response** (happy path).
- **Return a failure response** if the handler wraps errors into a failure reply.
- **Return no response** if an error halts the flow/consumer or rolls back the message before the publish step.

Distinguish **receiving a failure response** from **receiving no response**. A failure response is an explicit error signal; no response could mean a slow worker, broker/network outage, conversion error, crash, or lost reply.

### 5.3. Reply-Delivery ACK

The broker delivers `ChunkResponse` to the manager via the reply queue. If the inbound adapter ACKs the JMS reply and merely pushes it into an in-memory `QueueChannel`, a manager crash destroys the reply before `ChunkMessageChannelItemWriter` polls it. The broker reporting "reply consumed" does not prove Batch applied the contribution.

For workflows demanding reliable recovery, design a **durable reply path**, clean ACK boundaries, and reconciliation. Adding a persistent JMS queue is not enough if the final hop is volatile RAM with an early ACK.

## 6. Java Example: Inspecting `ChunkResponse` in Unit Tests

In real applications, Spring Batch Integration constructs responses through the worker handler. To understand the API clearly, you can **build responses in a unit test** and verify them without a broker.

```java
import org.junit.jupiter.api.Test;
import org.springframework.batch.core.StepContribution;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.integration.chunk.ChunkResponse;
import org.springframework.batch.integration.chunk.JmsRedeliveredExtractor;
import org.springframework.batch.test.MetaDataInstanceFactory;

import static org.junit.jupiter.api.Assertions.*;

class ChunkResponseContractTest {

    @Test
    void successResponseHasExpectedIdentityAndContribution() {
        StepExecution step = MetaDataInstanceFactory.createStepExecution();
        StepContribution contribution = step.createStepContribution();
        Long jobInstanceId = step.getJobExecution()
                .getJobInstance().getId();

        ChunkResponse response =
                new ChunkResponse(true, 12, jobInstanceId, contribution);

        assertTrue(response.isSuccessful());
        assertEquals(12, response.getSequence());
        assertEquals(jobInstanceId, response.getJobId());
        assertSame(contribution, response.getStepContribution());
        assertFalse(response.isRedelivered());
    }

    @Test
    void failedResponseIsNotACommitAcknowledgement() {
        StepExecution step = MetaDataInstanceFactory.createStepExecution();
        StepContribution contribution = step.createStepContribution();

        ChunkResponse failure = new ChunkResponse(
                false, 12, 501L, contribution, "writer failed");

        assertFalse(failure.isSuccessful());
        assertEquals("writer failed", failure.getMessage());
    }

    @Test
    void redeliveryFlagCanBeAttachedToAReply() {
        StepExecution step = MetaDataInstanceFactory.createStepExecution();
        ChunkResponse original = new ChunkResponse(
                true, 12, 501L, step.createStepContribution());

        ChunkResponse marked =
                new JmsRedeliveredExtractor().extract(original, true);

        assertTrue(marked.isRedelivered());
        assertEquals(original.getSequence(), marked.getSequence());
        assertEquals(original.getJobId(), marked.getJobId());
    }
}
```

This is an **illustrative contract test**, not a broker integration test. `MetaDataInstanceFactory` comes from the `spring-batch-test` dependency. The `redelivered` flag in the third test is set **explicitly**; do not assume every reply in a real app automatically copies this flag from the JMS request.

Reference dependencies for running the test (letting Spring Boot BOM manage compatible versions):

```groovy
dependencies {
    implementation "org.springframework.boot:spring-boot-starter-batch"
    implementation "org.springframework.batch:spring-batch-integration"
    implementation "org.springframework.integration:spring-integration-jms"
    implementation "org.springframework.boot:spring-boot-starter-artemis"
    testImplementation "org.springframework.batch:spring-batch-test"
    testImplementation "org.springframework.boot:spring-boot-starter-test"
}
```

**Never emit fake success responses in production to mask errors.** `ChunkResponse(true, ...)` is only valid when the handler completed processing/writing per contract. Unit tests check object structure, while ACK/rollback behavior and side effects require integration tests against the broker and DB.

## 7. Example: Manager/Worker Returning Replies via Spring Integration JMS

Suppose table `orders(id BIGINT PRIMARY KEY, processed BOOLEAN)`. The manager reads IDs in a fixed range and dispatches chunks; workers update `processed` inside a DB transaction. Both apps share a JMS broker with **request queue** `batch.chunk.requests` and **reply queue** `batch.chunk.replies`.

### 7.1. Manager Step and Response Receiving Channel

```java
import javax.sql.DataSource;
import jakarta.jms.ConnectionFactory;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.step.tasklet.TaskletStep;
import org.springframework.batch.integration.chunk.RemoteChunkingManagerStepBuilderFactory;
import org.springframework.batch.integration.config.annotation.EnableBatchIntegration;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.channel.DirectChannel;
import org.springframework.integration.channel.QueueChannel;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.integration.jms.dsl.Jms;

@Configuration
@EnableBatchIntegration
public class ChunkResponseManagerConfig {

    @Bean
    public DirectChannel requestsToWorkers() {
        return new DirectChannel();
    }

    @Bean
    public QueueChannel repliesFromWorkers() {
        // Demo: RAM-only PollableChannel; see Section 9 to protect replies.
        return new QueueChannel(256);
    }

    @Bean
    @StepScope
    public JdbcCursorItemReader<Long> orderIdReader(
            DataSource dataSource,
            @Value("#{jobParameters['endExclusive']}") Long endExclusive) {
        return new JdbcCursorItemReaderBuilder<Long>()
                .name("orderIdReader")
                .dataSource(dataSource)
                .sql("SELECT id FROM orders " +
                     "WHERE id >= 1 AND id < ? ORDER BY id")
                .preparedStatementSetter(ps -> ps.setLong(1, endExclusive))
                .rowMapper((rs, rowNum) -> rs.getLong(1))
                .saveState(true)
                .build();
    }

    @Bean
    public TaskletStep managerStep(
            RemoteChunkingManagerStepBuilderFactory factory,
            @Qualifier("orderIdReader") JdbcCursorItemReader<Long> reader,
            @Qualifier("requestsToWorkers") DirectChannel requests,
            @Qualifier("repliesFromWorkers") QueueChannel replies) {
        return factory.<Long, Long>get("managerStep")
                .chunk(100)
                .reader(reader)
                .outputChannel(requests)
                .inputChannel(replies)
                .throttleLimit(8)
                .maxWaitTimeouts(40)
                .build();
    }

    @Bean
    public IntegrationFlow requestsToJms(
            ConnectionFactory cf,
            @Qualifier("requestsToWorkers") DirectChannel requests) {
        return IntegrationFlow.from(requests)
                .handle(Jms.outboundAdapter(cf)
                        .destination("batch.chunk.requests"))
                .get();
    }

    @Bean
    public IntegrationFlow jmsRepliesToManager(
            ConnectionFactory cf,
            @Qualifier("repliesFromWorkers") QueueChannel replies) {
        return IntegrationFlow
                .from(Jms.messageDrivenChannelAdapter(cf)
                        .destination("batch.chunk.replies"))
                .channel(replies)
                .get();
    }
}
```

On the manager side:

- `RemoteChunkingManagerStepBuilderFactory` builds the manager step with `ChunkMessageChannelItemWriter`. This special writer sends requests and receives responses; do not attach another business `ItemWriter` on the manager.
- `.inputChannel(replies)` accepts a **`PollableChannel`**, enabling the manager to pull replies and aggregate `StepContribution`. With an in-memory `QueueChannel`, **crash resilience is incomplete**.
- `.throttleLimit(8)` caps in-flight requests awaiting replies; it is not the worker count. `.maxWaitTimeouts(40)` is the **number of wait cycles** before concluding results failed to arrive, not simply 40 seconds.
- `@StepScope` provides a stateful reader per execution. Lock down the input set and ordering so restarts do not yield a different item set.

This shows a **template of key beans**, not a full runnable application: you still need a `Job`, `JobRepository`, transaction manager, datasource, broker, credentials/queue provisioning, and converter/recovery policies. `endExclusive` must be a valid job parameter matching your Spring Batch version's parameter types.

### 7.2. Worker Writes to DB and Sends `ChunkResponse`

```java
import jakarta.jms.ConnectionFactory;
import java.util.List;

import org.springframework.batch.integration.chunk.RemoteChunkingWorkerBuilder;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.channel.DirectChannel;
import org.springframework.integration.config.EnableIntegration;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.integration.jms.dsl.Jms;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@Configuration
@EnableIntegration
public class ChunkResponseWorkerConfig {

    @Bean
    public DirectChannel incomingChunks() {
        return new DirectChannel();
    }

    @Bean
    public DirectChannel outgoingReplies() {
        return new DirectChannel();
    }

    @Bean
    public IntegrationFlow jmsRequestsToWorker(
            ConnectionFactory cf,
            @Qualifier("incomingChunks") DirectChannel requests) {
        return IntegrationFlow
                .from(Jms.messageDrivenChannelAdapter(cf)
                        .destination("batch.chunk.requests"))
                .channel(requests)
                .get();
    }

    @Bean
    public ItemWriter<Long> markProcessedWriter(
            JdbcTemplate jdbcTemplate,
            PlatformTransactionManager transactionManager) {
        TransactionTemplate tx = new TransactionTemplate(transactionManager);
        return chunk -> tx.executeWithoutResult(status -> {
            List<Object[]> params = chunk.getItems().stream()
                    .map(id -> new Object[]{id})
                    .toList();
            jdbcTemplate.batchUpdate(
                    "UPDATE orders SET processed = TRUE "
                    + "WHERE id = ? AND processed = FALSE", params);
        });
    }

    @Bean
    public IntegrationFlow workerHandler(
            @Qualifier("incomingChunks") DirectChannel requests,
            @Qualifier("outgoingReplies") DirectChannel replies,
            ItemWriter<Long> markProcessedWriter) {
        return new RemoteChunkingWorkerBuilder<Long, Long>()
                .itemWriter(markProcessedWriter)
                .inputChannel(requests)
                .outputChannel(replies)
                .build();
    }

    @Bean
    public IntegrationFlow workerRepliesToJms(
            ConnectionFactory cf,
            @Qualifier("outgoingReplies") DirectChannel replies) {
        return IntegrationFlow.from(replies)
                .handle(Jms.outboundAdapter(cf)
                        .destination("batch.chunk.replies"))
                .get();
    }
}
```

`RemoteChunkingWorkerBuilder` wires the handler and flow generating `ChunkResponse`—**the `markProcessedWriter` bean does not send responses directly**. Using `TransactionTemplate` wraps SQL updates in a DB transaction; it does not merge JMS replies and JMS ACKs into that DB transaction.

For setting a flag, `WHERE processed = FALSE` reduces the impact of request replays. Yet if the worker charges money, sends emails, calls APIs, or emits events, you must use appropriate idempotency keys or an outbox. Because multiple worker instances may run concurrently, processors/writers must be thread-safe; never keep chunk state in mutable fields of a singleton.

### 7.3. ACK/Rollback Lives in the Listener Container, Not in `ChunkResponse`

The example above uses `Jms.messageDrivenChannelAdapter(...)`. In Spring Integration, when a container is created by the adapter by default, transacted mode is recommended to avoid dropping messages when a handler fails; if providing an **external listener container**, the application must configure ACK, transactions, concurrency, and exception propagation on that container itself.

In the **Spring Integration JMS message-driven channel adapter**, when an `errorChannel` is configured, conversion/handler failures can be turned into an `ErrorMessage`; if the error flow **does not rethrow the exception**, the listener transaction may commit and drop the message from the queue. Thus, logging an error and returning normally **does not automatically trigger a retry**; verify with integration tests.

If the worker handler builds a **failure `ChunkResponse`** while the JMS request is ACKed because the flow completed normally, the manager receives the error via reply and can fail the step; the broker **does not necessarily** redeliver the request. If the handler throws an exception out to the listener, the flow may skip publishing a reply while the broker redelivers the request. Which behavior happens depends on which layer catches and wraps the error.

### 7.4. Do Not Confuse `Jms.outboundAdapter` with Worker ACK

`Jms.outboundAdapter` **sends** a message to the broker; it is not the component ACKing the worker's request receipt. Likewise, the manager receiving `ChunkResponse` on a Spring Integration channel is distinct from the JMS reply delivery committing. Every inbound listener has its own ACK boundary that must be verified.

In production, besides request/reply queues, you must manage:

- **Persistent delivery** and broker durability, because having named queues alone does not guarantee producers send persistent messages.
- **Bounded redelivery** with backoff and a DLQ for unrecoverable poison requests.
- **Reply routing** scoped to the right manager/run; prevent multiple managers from stealing each other's responses off a shared queue.
- **Header mapping** preserving required correlation and sequence headers across adapters.
- **Message converters** with allowlists/compatible versioned schemas, avoiding deserializing untrusted objects.

## 8. Failure Matrix: Did the Crash Happen Before or After ACK?

In distributed systems, the critical question is not just "did something fail?" but **"after which side committed did the failure happen?"**. The table below breaks down scenarios to rehearse before production.

| Failure Point | Possible Resulting State | Proper Handling |
| --- | --- | --- |
| Manager reads chunk, **request send has not succeeded** | Broker may lack the request; reader advanced in memory | Define commit/checkpoint boundaries; restart from metadata and stable input |
| Broker persisted request, **worker has not received it** | Request awaits consumer | Persistent delivery, backlog/TTL monitoring, worker health |
| Worker receives request, crashes **before DB commit** | DB rolls back; request can be redelivered | JMS listener transaction, bounded retries |
| Worker **committed DB**, crashes before request ACK/reply | Broker may redeliver request; manager lacks result | Idempotency and reconciliation; never duplicate side effects |
| Worker **sent reply** but request ACK failed | Reply may exist while request still redelivers | Business keys, handling duplicate replies/requests |
| Reply at broker, **manager has not received it** | Reply waits in queue or faces TTL/routing issues | Persistent replies, accurate consumer routing, and monitoring |
| Manager inbound JMS ACKs reply, crashes **before polling RAM QueueChannel** | Broker deleted reply; manager lost heap copy | Durable reply channel/ACK boundary/reconciliation |
| Manager receives reply then crashes **before saving Batch progress** | Contribution may not be durably checkpointed | Restart-aware result tracking, idempotency, and reconciliation |
| One manager receives reply from **another JobInstance** | Wrong manager consumed the response | Routing/selectors; avoid blind consumption on a shared queue |
| Worker runs past deadline and replies late | Manager may already have failed/timed out | Stale reply policy, inspect DB state, no blind retries |

### 8.1. Tricky Case: "Processed Yet Unrecorded"

```text
T0  Manager sends request (jobId=501, sequence=12)
T1  Broker delivers request to worker A
T2  Worker A COMMITS 100 records successfully
T3  A crashes before request ACK and before publishing ChunkResponse
T4  Broker redelivers request to worker B
T5  B may write 100 records again if writer is not idempotent
T6  B sends ChunkResponse(success=true, ...)
T7  Manager aggregates contribution
```

If the business operation is `UPDATE status = 'DONE'`, the final DB state might look right even though workers ran the logic twice. If the operation is `UPDATE balance = balance + amount`, data becomes severely corrupted. Unique constraints, idempotency keys, and transaction markers solve **duplicate business effects**, not merely duplicate broker messages.

### 8.2. Tricky Case: "Reply Sent Yet Manager Still Unaware"

```text
T0  Worker commits DB, publishes reply to JMS reply queue
T1  Manager's JMS inbound adapter receives and ACKs reply
T2  Adapter pushes reply into RAM QueueChannel
T3  Manager JVM crashes before writer polls QueueChannel
T4  Broker no longer has the reply; manager never aggregated contribution
```

This is why **a durable JMS queue alone does not guarantee end-to-end replies**. To close this gap, design a durable reply channel or a state recovery mechanism backed by committed data. Simply raising `maxWaitTimeouts` cannot recover a message that was already ACKed and lost.

### 8.3. Duplicate Replies Differ from Duplicate Requests

Two risks must be handled separately:

- **Request redelivery:** the same chunk is processed/written again → risk of duplicate side effects.
- **Reply redelivery:** the same chunk result is handed to the manager again → risk of applying contributions/statistics multiple times unless the pipeline detects duplicates properly.

`ChunkResponse.isRedelivered()` and `JmsRedeliveredExtractor` are tools for propagating/observing that signal at the reply layer. Do not assume every adapter sets this flag automatically, or that checking the flag alone gives an exactly-once solution. Test with your concrete broker and check how `ChunkMessageChannelItemWriter` in your exact version handles repeated responses.

## 9. Designing Consistent Idempotency and Acknowledgements

### 9.1. Use Logical Keys, Not JMS Message IDs, as the Source of Truth

Suppose workers process each order via a "charge" operation. We want an order never to be charged twice even if requests are redelivered. Sample ledger table:

```sql
CREATE TABLE processed_batch_operation (
    business_batch_key VARCHAR(100) NOT NULL,
    order_id BIGINT NOT NULL,
    operation_type VARCHAR(40) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (business_batch_key, order_id, operation_type)
);
```

Each item has an immutable `businessBatchKey`/`orderId`/`operationType`. Inside the **same DB transaction**, the worker:

```text
BEGIN TRANSACTION
    Try INSERT operation key into ledger table.
    If key was already committed:
        Do not apply side effect again.
    If key is new:
        Apply business data changes.
        Mark operation completed.
COMMIT
Only then proceed with the reply path per chosen architecture.
```

This is **pseudo-code**, not literal SQL to run unchanged. The "insert if absent" step must handle race conditions via unique constraints and DB-appropriate syntax/locking. Never write the marker in one transaction and the side effect in another: crashing between the two can leave a false "done" marker or duplicate business effects.

If the worker calls external APIs instead of only writing to a DB, you need **downstream API idempotency keys**, a transactional outbox, or reconciliation matching integration capabilities. A local DB transaction will not roll back emails, API calls, or another broker.

### 9.2. Choosing Policies for Worker Errors

| Error Type | Suggested Handling | ACK/Response Impact |
| --- | --- | --- |
| Transient DB lock timeout | Roll back and retry with backoff/limit | Can roll back JMS request for redelivery if flow/container configured right |
| Permanent bad data | Follow skip/fail policy; audit and DLQ as needed | Do not retry endlessly; clear error reply or DLQ routing |
| Writer throws after partial updates | DB rolls back entire chunk if in one transaction | Avoid ACKing request as successful |
| DB commits then reply publish fails | Inspect state and run idempotent replay | ACK/reply still has a failure window |
| Reply carries wrong JobInstance | Fix routing, isolate message, investigate stale responses | Do not silently ACK and drop another manager's reply |
| Invalid headers/payload structure | Stop and report conversion/contract error | Bounded rollback/DLQ; never force a success response |

### 9.3. Three Different Kinds of "Success"

When defining SLAs and dashboards, distinguish clearly:

1. **Transport accepted:** broker confirmed accepting/delivering the message per delivery semantics.
2. **Worker business committed:** business data committed or the idempotent operation durably succeeded.
3. **Manager accounted:** manager received a valid `ChunkResponse` and aggregated it into checkpointed `StepExecution` state.

A job can sit between these milestones during flaky networks or crashes. Never sum "messages received" counts and label them "processed exactly once." Reconcile by **unique operation key** and actual commit state.

## 10. Timeouts, Pending Replies, and Restarts

### 10.1. Why Does the Manager Still Wait When the Request Queue Is Empty?

Per the Spring Batch 5.2 API, `ChunkMessageChannelItemWriter` uses `waitForResults()` to wait for chunk responses still in the pipeline. `getNextResult()` receives replies via `PollableChannel` and can throw `AsynchronousFailureException` on a failed `ChunkResponse`; it can also throw if a response carries the wrong JobInstance.

Even when the broker's request queue is empty, there may still be:

- Requests **delivered but still unacknowledged** on workers.
- Workers that **committed DB** but have not published replies yet.
- Replies **waiting** in the broker or an intermediate channel.
- Replies **already in manager RAM** not yet polled by the writer.
- Replies **lost/misrouted** due to correlation config or a crash.

Therefore, diagnosing a "step stuck near completion" requires checking **pending counts, reply queue, unacked deliveries, worker health, and DB idempotency audits**, not just request queue depth.

### 10.2. Is `maxWaitTimeouts` a Deadline in Seconds?

No. In Spring Batch 5.2, `maxWaitTimeouts` is the **number of wait iterations** at the end of a step when results have not arrived within the messaging gateway's receive timeout. Total elapsed time depends on receive timeout, error handling duration, and message delivery cadence. For instance, `.maxWaitTimeouts(40)` does **not automatically equal 40 seconds**.

Setting timeouts too low triggers false failures while workers are still running legitimately; setting them too high delays spotting real failures. Measure p95/p99 chunk processing latency, backpressure, and broker delivery latency, then configure deadlines and alerts accordingly. **A timeout does not prove workers did not commit DB.**

### 10.3. Restarting the Same `JobInstance`

When a job fails and restarts **the same `JobInstance`**, the manager can use `JobRepository` and the reader's `ItemStream` checkpoint to resume. Yet if the input query depends on a status column modified by workers, such as:

```sql
SELECT id
FROM orders
WHERE processed = FALSE
ORDER BY id;
```

then after a few chunks update `processed`, the dataset upon restart has changed. The old checkpoint offset may no longer align with the same items. To make restarts predictable:

- Use a **snapshot/manifest** or an immutable key range, and define rules for newly arriving records.
- Keep identifying `JobParameters`, reader ordering, and compatible serialization/DTO contracts intact.
- Do not arbitrarily change chunk size, request generation logic, or message schema while old requests/replies from the prior run remain in the broker.
- Design business operation keys stable across retries/restarts; never rely solely on `sequence` or `JMSMessageID`.
- Maintain policies to classify stale messages, replay/quarantine, and reconcile before purging queues.

### 10.4. Limitations of a Shared Reply Queue

If two managers run concurrently on the **same reply queue** using competing consumers without routing, one manager can pull the other job's reply. Detecting a wrong `jobId` does not automatically return the message to the right consumer; this can cause timeouts and misattributed work.

Better designs include separate reply destinations per manager/job run, JMS message selectors aligned with correlation routing, or a concurrency-tested reply router. With a shared reply queue, pay special attention to testing **stale replies after restarts**, since a new manager can encounter messages from an older run.

## 11. Observability and End-to-End Testing

### 11.1. The Four Highest-Value Trace Points

```text
Manager request outbound:
  jobInstanceId=501, chunkSequence=12, items=100, requestPublishedAt=...

Worker request inbound:
  jobInstanceId=501, chunkSequence=12, worker=worker-A,
  requestDeliveryAttempt=1, requestReceivedAt=...

Worker reply outbound:
  jobInstanceId=501, chunkSequence=12, successful=true,
  workerDBCommitAt=..., replyPublishedAt=...

Manager reply inbound:
  jobInstanceId=501, chunkSequence=12, successful=true,
  isRedelivered=false, replyReceivedAt=...
```

`requestDeliveryAttempt` and the timestamps are **tracing/metadata added by the application or broker**, not fields on `ChunkResponse`. Never assume `sequence` is globally unique, and never log entire item lists if they hold PII or secrets.

### 11.2. Testing Valid, Failed, and Out-of-Order Responses

An integration test with a real/staging broker can feed 250 items with `chunkSize=100`. Expect three requests (100, 100, 50 items). Have the third chunk's worker finish fast so `sequence=3` arrives before `sequence=2`.

Points to verify:

1. Manager receives all three `ChunkResponse`s and matches JobInstance/chunks properly; **out-of-order** replies do not fail the job.
2. Inject a processing failure in chunk two; explicitly observe whether the flow **returns a failure response** or **rolls back the JMS request for redelivery** rather than guessing from sample code.
3. Upon receiving `ChunkResponse.isSuccessful()==false`, the manager detects failure rather than marking all chunks successful.
4. Inject a reply with the wrong JobInstance ID; the manager must never silently apply that contribution to the current job.
5. Track `StepContribution`/`WRITE_COUNT` and compare against **committed target records**; one successful response alone does not prove distinct target record counts.

### 11.3. Crash Testing Before and After DB Commit

| Test Case | Simulated Fault | Expectation |
| --- | --- | --- |
| Worker crashes before commit | Kill worker while DB transaction is uncommitted | Rolls back or writes nothing partial; request can redeliver |
| Worker crashes after commit, before ACK/reply | Terminate process right after commit | Replay creates no duplicate side effects; manager eventually gets result or fails reconcilably |
| Worker sends reply, request ACK fails | Drop listener/connection in the failure window | Both reply and request redelivery may exist; business action executes only once |
| Manager crashes after JMS reply ACK, before poll | Kill manager once reply enters RAM buffer | Demonstrates reply recovery/reconciliation per design; RAM-only demo may lose it |
| Broker restarts with pending requests/replies | Restart persistent broker | Policy-eligible messages survive; consumers recover/reconsume |
| Mis-correlated response | Two jobs share one reply queue in test | Mismatch detected; proper routing keeps replies isolated |
| Poison message | Undeserializable payload | Bounded retries, DLQ, and alerting; no infinite loop |

Execute crash tests only in test/staging environments with recoverable data, never disrupting production.

### 11.4. Inspecting Spring Batch Metadata

With the standard Spring Batch metadata schema:

```sql
SELECT STEP_NAME, STATUS, READ_COUNT, WRITE_COUNT,
       COMMIT_COUNT, ROLLBACK_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_NAME;
```

`ChunkMessageChannelItemWriter` also exposes `getStepContributions()` to inspect received contributions and drain results from the source. Combine metadata with worker audits, broker metrics, and committed operation counts—**metadata alone does not replace business data reconciliation**.

Key metrics:

| Metric | Explanation |
| --- | --- |
| Requests published / delivered / ACKed | Separates manager, broker, and worker progress |
| Unacked requests, request redeliveries, DLQ | Worker failures, transaction/ACK issues, or poison payloads |
| Replies published / delivered / ACKed | Diagnoses lost replies or misrouting |
| Pending result count / wait timeouts | How many chunks the manager is awaiting |
| Failed `ChunkResponse` count, JobInstance mismatches | Business failures or correlation bugs |
| `ChunkResponse.isRedelivered` / JMS redelivered | Duplicate delivery signal; interpret according to flow |
| Worker DB commits and unique operation counts | Evidence of completed business work |
| Worker latency p95/p99, queue wait, broker disk | Separates slow workers from broken reply paths |

## 12. Common Operational Issues

| Symptom | Possible Cause | Investigation / Fix |
| --- | --- | --- |
| Worker finished writing, manager still waiting | Reply unpublished, wrong reply destination, lost in RAM buffer, missing headers | Trace four points; inspect broker reply queue, adapter, durability, and correlation |
| Manager reports wrong JobInstance ID | Reply misrouted from another manager/run | Isolate reply destination or selector/router per run; reconcile stale replies |
| `Null correlation not allowed` | Spring Integration header mapper/transformer dropped headers | Check `correlationId` and sequence headers after adapters for your version |
| `isSuccessful()==false` yet request was ACKed | Failure response emitted inside a normally completing flow | Check error-handling policy; manager fails/skips per business rules rather than expecting broker redelivery |
| Same request received again | Worker rolled back/crashed before ACK; broker redelivery | Check DB commit, idempotency, attempt count, and retry policy |
| Worker committed DB yet reprocessed chunk | Crashed after commit before ACK/reply | Add operation keys/unique constraints to block duplicate side effects |
| `isRedelivered()==false` despite observed request replay | Flag belongs to response and may not be copied from transport | Track request delivery attempts separately; do not equate the two flags |
| `isRedelivered()==true` with no DB duplicates | Reply carries redelivery flag while writer/DB was already idempotent | Verify commit audit; do not assume data corruption automatically |
| Request queue empty yet step incomplete | In-flight requests or pending replies still exist | Measure unacked counts, reply queue, and `waitForResults` |
| Adding workers gives no throughput gain | Bottleneck is manager reader, serialization, broker, DB, or reply path | Measure each stage, chunk size, `throttleLimit`, and worker capacity |
| Same message keeps failing endlessly | Poison payload, exception mapping, or unbounded redelivery | Bounded retries, backoff, DLQ, and alerting |
| Unexpected metadata `WRITE_COUNT` | Contributions missing/late/duplicated or writer logic differs | Check reply correlation, contribution/audit, and distinct target record counts |
| Manager restart misses or duplicates items | Source query shifted vs checkpoint; old messages still queued | Pin snapshot/manifest, check operation ledger, classify stale messages |

## 13. Pre-Production Checklist

- [ ] **`ChunkResponse`**, **JMS request ACK**, **JMS reply ACK**, and **DB commit** are clearly separated in operational diagrams.
- [ ] Workers produce responses per Spring Batch Integration contracts; never emit fake successes to mask business errors.
- [ ] On Spring Batch 5.2, `getJobId()` is recognized as JobInstance ID, not `JobExecution ID` or `JMSMessageID`.
- [ ] Responses preserve `sequence`, `StepContribution`, and processing status across serialization/deserialization.
- [ ] Manager validates reply identity; reply queues/routing prevent consuming another job's responses.
- [ ] `correlationId` and required sequence headers map intact across both request and reply directions.
- [ ] JMS listener ACK/transaction semantics are tested; errors are never swallowed by an error flow into unintended ACKs.
- [ ] Both requests and replies have appropriate persistence/recovery; RAM `QueueChannel` is not treated as durable storage.
- [ ] Broker enforces bounded redelivery, backoff, DLQ, quotas, TLS, ACLs, and alerts.
- [ ] Writers have clear transactions and idempotency keys tied to **logical work**, not just JMS message IDs.
- [ ] Workers handle retries/redeliveries without duplicating side effects; external APIs have idempotency/outbox where needed.
- [ ] Manager reader has checkpointing and input sources use snapshots/manifests or immutable rules on restart.
- [ ] `throttleLimit`, `maxWaitTimeouts`, chunk size, reply channel capacity, and worker concurrency are data-driven.
- [ ] Crashes rehearsed **after DB commit before ACK/reply** and **after reply ACK before manager poll**.
- [ ] Logs/metrics capture job ID, chunk sequence, delivery attempts, failure responses, unacked/pending counts, and business commits.
- [ ] Target data reconciliation and recovery runbooks exist for lost or misrouted responses.

## 14. Summary

**A `ChunkResponse` is not a JMS ACK.** It is the **Spring Batch-layer processing result**: the worker reporting chunk status, request identity, and contribution to `StepExecution`. A broker ACK merely confirms one **delivery** under middleware rules. Because these two layers sit alongside independent database transactions, failure windows exist during crashes or network drops.

To scale throughput with remote chunking while keeping data correct, combine **reply correlation, sound listener ACKs, durable reply/recovery paths, business-level idempotency, stable input checkpoints, and failure-window testing**. Only by knowing precisely "who confirmed what" can operations decide whether to retry, redeliver, wait for replies, or reconcile instead of blindly replaying work.

### Official References

- [Spring Batch 5.2 — ChunkResponse API](https://docs.spring.io/spring-batch/docs/5.2.x-SNAPSHOT/api/org/springframework/batch/integration/chunk/ChunkResponse.html) — constructors, `isSuccessful()`, `isRedelivered()`, `getStepContribution()`.
- [Spring Batch 5.2 — ChunkMessageChannelItemWriter API](https://www.springframework.org/spring-batch/docs/5.2.3/api/org/springframework/batch/integration/chunk/ChunkMessageChannelItemWriter.html) — `getNextResult()`, `waitForResults()`, `getStepContributions()`, and pending limits.
- [Spring Batch 5.2 — JmsRedeliveredExtractor API](https://www.springframework.org/spring-batch/docs/5.2.3/api/org/springframework/batch/integration/chunk/JmsRedeliveredExtractor.html) — attaching redelivery flag from JMS header.
- [Spring Batch 5.2 — RemoteChunkingManagerStepBuilder API](https://docs.spring.io/spring-batch/docs/5.2.0/api/org/springframework/batch/integration/chunk/RemoteChunkingManagerStepBuilder.html).
- [Spring Batch Reference — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html).
- [Spring Integration Reference — JMS Support](https://docs.spring.io/spring-integration/reference/jms.html) — inbound/outbound adapters, listener transactions, error channels, and conversion.
