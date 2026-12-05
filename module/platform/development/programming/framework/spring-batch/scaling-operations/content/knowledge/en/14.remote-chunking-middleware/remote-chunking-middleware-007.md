# Correlation Between Chunk Requests and Replies in Spring Batch Remote Chunking

In **remote chunking**, the manager reads data, sends each `ChunkRequest` through middleware to workers, and waits for the matching `ChunkResponse`s before completing the step. When multiple chunks and workers run concurrently, replies can arrive **out of send order**, be redelivered multiple times, or arrive after the manager has restarted. Therefore, the critical operational question is not just "how many replies arrived?", but: **which request does this reply belong to, which execution attempt does it belong to, and is it still valid to accept?**

This lesson belongs to the **Remote Chunking Middleware** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. Under the goal of scaling Spring Batch for high-volume workloads, you will clarify correlation mechanisms in payloads and brokers, design multi-worker-safe request/reply flows, handle timeouts, duplicates, stale replies, and retries/restarts, while measuring throughput and bottlenecks. Illustrated APIs are based on **Spring Batch Integration 5.x**; examples adding custom envelopes/auditing are **application-level designs**, not provided automatically by Spring Batch.

## 1. Why Does Request–Reply Require Correlation?

Suppose the manager reads 300 orders and splits them into three chunks of 100 items each. Three workers process them:

```text
Manager sends:     request #41   request #42   request #43
                        |             |             |
Worker:              worker A      worker B      worker C
Processing time:        8 s           2 s          5 s

Reply arrival order: reply #42  ->  reply #43  ->  reply #41
```

If the manager guesses "the first reply must be the result of the first request," results get mismatched. Even worse failures arise when:

- A worker finishes, the reply is lost, and the broker **redelivers** the request.
- A duplicate reply arrives after the initial result was already counted toward progress.
- Two `JobExecution`s run concurrently on the same messaging infrastructure.
- The manager restarts while replies from the prior run remain in the queue.
- Transport succeeds, yet the worker returns a `FAILED` business outcome.

**Correlation** is the set of rules tying a reply to its original request and deciding whether to accept that reply into the current step's state. It is a **correctness** requirement, not merely a convenience for searching logs.

## 2. The Request/Reply Chain in Spring Batch

Typical model:

```mermaid
sequenceDiagram
    participant M as Manager
    participant RQ as Request Queue
    participant WA as Worker A
    participant WB as Worker B
    participant PQ as Reply Queue
    M->>RQ: ChunkRequest(jobId, seq=41)
    M->>RQ: ChunkRequest(jobId, seq=42)
    RQ->>WA: Request #41
    RQ->>WB: Request #42
    WB->>PQ: ChunkResponse(jobId, seq=42)
    PQ-->>M: Reply #42
    Note over M: Match #42, do not assign to #41
    WA->>PQ: ChunkResponse(jobId, seq=41)
    PQ-->>M: Reply #41
    Note over M: Enough valid replies -> evaluate step
```

Responsibilities:

| Component | Correlation responsibility |
| --- | --- |
| Manager | Creates requests; tracks which chunks were sent and which results are awaited |
| `ChunkRequest<T>` | Carries items and metadata so the worker knows which chunk it is processing |
| Worker/`ChunkHandler` | Processes the chunk and returns a response linked to the original request |
| `ChunkResponse` | Contains request-identifying metadata and success/failure outcome |
| Broker | Transports requests and replies; **does not natively understand `StepContribution` semantics** |
| Reply channel/adapter | Delivers replies back to the right manager without dropping required metadata |
| `JobRepository` | Persists job/step state for tracking and restart; **is not itself the broker's request/reply store** |

Remote chunking differs from **remote partitioning**: a remote chunking manager reads and dispatches **chunks**, whereas workers typically process chunks through a message flow. Never assume "one worker message = one separate `StepExecution`" as in partitioning.

## 3. Identifying Fields in the Payload: jobId and sequence

In Spring Batch Integration 5.x, `ChunkRequest<T>` carries fields such as `sequence`, `jobId`, `items`, and `StepContribution`; `ChunkResponse` reflects the processing outcome with `sequence`, `jobId`, contribution/status info, and error details per your version's API.

Logical visualization:

```text
Request:
  jobId: 9182
  sequence: 41
  items: [item-1, ..., item-100]
  contribution: <framework StepContribution>

Response:
  jobId: 9182
  sequence: 41
  successful: true
  contribution: <worker contribution result>
```

This is a **conceptual representation**, not the default JSON wire format. When using custom serializers or adapters, preserve the exact types and contract of `ChunkRequest`/`ChunkResponse`. You cannot drop `StepContribution` or replace the response with JSON `{"ok":true}` and expect standard builders to behave properly.

**Why is using `sequence` alone dangerous?** Sequence `41` can repeat in another job or run. To identify chunks in a multi-job space, you need at least a job execution context alongside the sequence (and if the application adds multiple steps/routes, a step identity as well).

A helpful mental model for an **application-designed envelope**:

```text
transportCorrelation =
    (executionAttemptId, stepName, chunkSequence)

businessIdempotency =
    (businessRunId, businessItemId or businessOperationId)
```

The two keys serve **two distinct purposes**:

- `transportCorrelation`: does this reply still belong to a pending request in the **current execution**?
- `businessIdempotency`: if business logic runs again after a crash/restart, will an already-committed side effect be duplicated?

**Do not conflate every ID type:** a `JobInstance` can span multiple restarts, whereas `JobExecution`s are individual execution attempts. The `jobId` field on Spring Batch objects must be used according to your API version's semantics; do not assume it always equals an application `businessRunId` or a durable broker message ID. If you add `executionAttemptId`/`stepName` to a custom envelope, adapters must map and validate them in both directions.

## 4. Spring Batch Correlation Differs from Broker Correlation IDs

A message passes through at least two metadata layers:

| Layer | Illustrative attributes | Goal | Automatically synced with other layers? |
| --- | --- | --- | --- |
| Spring Batch payload | `ChunkRequest.jobId`, `sequence`; matching reply | Links result to the framework-managed chunk | Not by default |
| Spring Messaging headers | `correlationId`, `sequenceNumber`, `sequenceSize`, or custom headers | Coordinates endpoints/aggregators and tracing when configured | Depends on transformer/header mapper |
| AMQP/RabbitMQ properties | `correlationId`, `replyTo`, `messageId` | Reply routing and broker-level tracking | Depends on adapter/converter |
| JMS headers | `JMSCorrelationID`, `JMSReplyTo`, `JMSMessageID` | JMS protocol request/reply | Depends on JMS header mapper |
| Business layer | `runId`, `invoiceId`, `operationId` | Idempotency and final result reconciliation | No |

For example:

- A broker/producer-assigned `messageId` for a message publish **can differ** across two publishes of the same chunk.
- `replyTo` indicates where to send a reply, **not which chunk the reply belongs to**.
- A broker `correlationId` can be an application-defined string, yet without configured bridges and mappers it is not guaranteed to match payload `jobId/sequence`.
- Spring Integration aggregator's `sequenceNumber`/`sequenceSize` headers serve a message-grouping protocol; **they are not automatically `ChunkRequest.sequence`**.

**Rule:** use framework payload metadata to honor the remote chunking protocol; use broker headers for **routing, tracing, and supporting cross-checks**; use dedicated business keys for safe duplicate handling. Never substitute one layer's header for another without explicit mapping and tests.

## 5. Path of a Valid Reply

A response should only be recorded when it satisfies every condition required by the protocol and application.

```mermaid
flowchart TD
    A["Manager receives message from reply channel"] --> B{"Decodes to valid ChunkResponse?"}
    B -- No --> Q["Reject/quarantine + converter alert"]
    B -- Yes --> C{"Matches waiting job/execution?"}
    C -- No --> L["Stale or wrong destination: isolate"]
    C -- Yes --> D{"Matches pending sequence/request?"}
    D -- No --> U["Unknown or duplicate: classify"]
    D -- Yes --> E{"Response reports success?"}
    E -- No --> F["Record chunk error and handle failure"]
    E -- Yes --> G["Record reply exactly once"]
    G --> H{"Pending requests remain?"}
    H -- Yes --> I["Continue waiting"]
    H -- No --> J["Evaluate step completion"]
```

The flow above is **design/verification logic**, not a built-in Spring Batch API named "ReplyRouter". Parts of it are handled by `ChunkMessageChannelItemWriter` and framework internals; when running multiple managers, custom headers, or complex restarts, verify your integration version's actual behavior and add routing/monitoring layers as needed.

**Distinguish two states:**

1. **Reply arrived:** the message appeared in the reply queue or was moved by the adapter into the `PollableChannel`.
2. **Reply accepted:** the manager matched the exact request, validated the result, and reflected it in step progress.

Queue depth dropping does not prove (2). Likewise, receiving N messages does not prove N **distinct requests** were answered, because duplicates can exist.

## 6. Channel Configuration on Manager and Worker

The examples below focus on the Spring Batch Integration 5.x request/reply connection points. Assume the application already provides `JobRepository`, `PlatformTransactionManager`, `ItemReader`, `ItemProcessor`, `ItemWriter`, and the corresponding broker adapters.

### 6.1. Manager Using MessageChannel and PollableChannel

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.integration.chunk.RemoteChunkingManagerStepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.channel.DirectChannel;
import org.springframework.integration.channel.QueueChannel;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.PollableChannel;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
class ManagerRemoteChunkConfig {

    @Bean
    MessageChannel managerRequestChannel() {
        return new DirectChannel();
    }

    @Bean
    PollableChannel managerReplyChannel() {
        return new QueueChannel();
    }

    @Bean
    Step invoiceRemoteManagerStep(
            JobRepository jobRepository,
            PlatformTransactionManager tx,
            @Qualifier("invoiceReader") ItemReader<Invoice> reader,
            @Qualifier("managerRequestChannel") MessageChannel requests,
            @Qualifier("managerReplyChannel") PollableChannel replies) {
        return new RemoteChunkingManagerStepBuilder<Invoice, Invoice>(
                    "invoiceRemoteManagerStep", jobRepository)
                .chunk(200)
                .reader(reader)
                .outputChannel(requests)
                .inputChannel(replies)
                .transactionManager(tx)
                .build();
    }
}
```

Here:

- `outputChannel` is the request dispatch path, normally wired to a **broker outbound adapter**.
- `inputChannel` is the reply receive path; 5.x expects a `PollableChannel`, often a `QueueChannel` fed by a **broker inbound adapter**.
- `RemoteChunkingManagerStepBuilder` wires the manager components (including `ChunkMessageChannelItemWriter`) per the Spring Batch Integration protocol. Never replace it with a custom `ItemWriter` that merely sends item lists and ignores replies/contributions.

**Warning:** a default `QueueChannel` is an **in-memory queue inside the manager JVM**, not a durable store. Whether the broker persists replies and when the inbound adapter ACKs are separate concerns that must align so replies do not vanish on a crash.

### 6.2. Worker Must Reply Through the Proper Reply Channel

```java
import org.springframework.batch.integration.chunk.RemoteChunkingWorkerBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.channel.DirectChannel;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.messaging.MessageChannel;

@Configuration
class WorkerRemoteChunkConfig {

    @Bean
    MessageChannel workerRequestChannel() {
        return new DirectChannel();
    }

    @Bean
    MessageChannel workerReplyChannel() {
        return new DirectChannel();
    }

    @Bean
    IntegrationFlow invoiceRemoteChunkWorker(
            @Qualifier("workerRequestChannel") MessageChannel requests,
            @Qualifier("workerReplyChannel") MessageChannel replies,
            ItemProcessor<Invoice, Invoice> processor,
            ItemWriter<Invoice> writer) {
        return new RemoteChunkingWorkerBuilder<Invoice, Invoice>()
                .inputChannel(requests)
                .outputChannel(replies)
                .itemProcessor(processor)
                .itemWriter(writer)
                .build();
    }
}
```

Broker adapters must connect **manager requests → request destination → worker requests** and **worker replies → reply destination → manager replies**. These beans omit AMQP/JMS broker config, converters, listener containers, retries, DLQs, and JobLaunchers; they show the core API and data direction.

`Invoice` is an application-defined business DTO. If the worker receives a different type after deserialization, a conversion error may strike **before the processor runs**, leaving the manager without expected replies.

## 7. Example Explicit Custom Correlation Envelope

When running multiple managers or requiring auditing independent of Spring Batch, you can add a **supplementary transport envelope**. The Java example below uses immutable records for the correlation key:

```java
import java.util.Objects;

public record ChunkCorrelationKey(
        String executionAttemptId,
        String stepName,
        long chunkSequence) {

    public ChunkCorrelationKey {
        if (executionAttemptId == null || executionAttemptId.isBlank()
                || stepName == null || stepName.isBlank()
                || chunkSequence < 0) {
            throw new IllegalArgumentException("Invalid correlation key");
        }
    }

    public String toTransportId() {
        return executionAttemptId + ":" + stepName + ":" + chunkSequence;
    }
}

record ChunkReplyEnvelope(
        ChunkCorrelationKey correlation,
        boolean successful,
        String errorCode) {

    ChunkReplyEnvelope {
        Objects.requireNonNull(correlation);
    }
}
```

This illustrates an **application protocol**: it does not replace `jobId`, `sequence`, or `StepContribution` on standard `ChunkRequest/ChunkResponse`. To layer such an envelope onto a Spring Batch flow:

1. On the manager, build the correlation key from the **current execution/step ID** and sequence, attaching it to a message header or wrapper.
2. On the worker, **preserve** the correlation key on reply; never mint a fresh random ID.
3. On the manager, cross-check the wrapper's correlation against the **framework payload** before accepting.
4. AMQP/JMS adapters must preserve the custom header/wrapper in both directions; verify against a real broker.

In production, use an unambiguous encoding (e.g., UUIDs, separate JSON fields, or length-prefixing) rather than naive `:` concatenation if IDs can contain delimiters. `toTransportId()` here is illustrative only.

### 7.1. Setting Headers via Spring Messaging

```java
import org.springframework.messaging.Message;
import org.springframework.messaging.support.MessageBuilder;

// Example with a validated application envelope.
ChunkReplyEnvelope reply = getReplyFromBusinessHandler();
String correlationId = reply.correlation().toTransportId();

Message<ChunkReplyEnvelope> message = MessageBuilder
        .withPayload(reply)
        .setHeader("batchCorrelationId", correlationId)
        .build();
```

`getReplyFromBusinessHandler()` is **pseudocode showing where results originate**, not a Spring Batch API. In real code, place it inside a class method rather than copying these lines as a standalone Java file.

Do not confuse a custom `batchCorrelationId` header with `AmqpHeaders.CORRELATION_ID` or `JMSCorrelationID`. For the broker to route/trace by correlation ID, **explicitly map** the application header to the broker property (and back); otherwise it stays an internal custom header. At the same time, workers must preserve the standard `ChunkResponse` protocol when using Spring Batch Integration builders.

## 8. Multiple Managers: Reply Queues Can Be "Misconsumed"

A subtle architectural bug occurs when two independent managers consume from one shared reply queue as **competing consumers**:

```mermaid
flowchart LR
    A["Manager A awaits reply A:41"] --> R[("Shared reply queue")]
    B["Manager B awaits reply B:17"] --> R
    W["Workers"] --> R
    R -- "Broker delivers message to 1 consumer" --> A
    R -- "No guarantee it reaches the right manager" --> B
```

If Manager A's reply is delivered by the broker to Manager B's inbound consumer, simply having "B notice the ID mismatch and ignore it" **loses the reply for A** once the message is ACKed. Never put multiple managers on one shared reply queue hoping each happens to get its own messages.

Options:

| Reply topology | Pros | What must be guarded |
| --- | --- | --- |
| Dedicated reply queue per manager instance/attempt | Prevents reply stealing; simple routing | Queue name changes on restart, cleanup, late replies to old queues |
| Centralized reply router/gateway tracking pending correlation | Can share an inbound queue then route | Router must be durable; no loss between ACK and internal dispatch |
| Durable reply destination per group/job with clear consumer ownership | Avoids proliferating queues | Ownership/lease mechanics, failover, stale replies |
| Broker `replyTo` per request | Reduces manual wiring on some transports | Adapters/workers must copy reply address properly, handle timeouts/restarts |

Never pick "generate a random reply queue name on startup" without restart rules: workers may still be replying to the vanished queue. Reply destination design must align with `JobExecution` lifecycles, TTLs, and unconsumed-message retention policies.

**Large-scale rule:** never ask only "is the correlation ID right?"—also ask **is that message delivered to the exact process holding the pending state**.

## 9. Late, Out-of-Order, or Duplicate Replies

### 9.1. Out-of-Order

Workers run at different speeds, so reply `#43` can arrive before `#41`. Matching logic must rely on the **correlation key**, never on queue position or arrival timestamp.

### 9.2. Duplicate Replies

A worker may resend a response if uncertain the broker received the prior one; the broker may also redeliver a reply if the manager consumer crashes after receiving but before ACKing.

Never increment completed chunk counts twice for the same request. When designing an application audit layer, use an idempotent state transition such as `PENDING → ACKNOWLEDGED`; duplicate responses are recorded strictly as duplicates.

### 9.3. Late/Stale Replies

A manager times out, marks the run failed, and the job restarts. Replies from the old run may surface afterward. If matching uses only sequence `41`, an old response can be mistaken for new chunk `41`.

The safe rule is to **identify the original attempt/execution** and enforce a stale-reply policy: log and quarantine it rather than applying it to the new attempt's pending set. Recognizing that an old reply means the worker already committed must also inform business-retry decisions—never **automatically** undo already-committed DB writes without careful design.

### 9.4. Unknown Replies

A response with an unrecognized `jobId`/sequence lacking a waiting request can indicate misrouting, old data replay, converter bugs, or untrusted traffic. Never treat unknown replies as harmless successes; inspect schemas, attempt states, and routing rules.

## 10. State-Based Audit and Reconciliation Design

When reliable observability or multi-manager coordination is needed, you can add an **application audit table**. This table **is not a default Spring Batch table** and does not replace `JobRepository`.

Minimal schema example:

```sql
CREATE TABLE chunk_request_audit (
    execution_attempt_id VARCHAR(100) NOT NULL,
    step_name            VARCHAR(150) NOT NULL,
    chunk_sequence       BIGINT NOT NULL,
    status               VARCHAR(24) NOT NULL,
    sent_at              TIMESTAMP NOT NULL,
    replied_at           TIMESTAMP NULL,
    PRIMARY KEY (execution_attempt_id, step_name, chunk_sequence)
);
```

When sending a request, insert a `PENDING` row; upon receiving a valid success reply, run a **conditional update**:

```sql
UPDATE chunk_request_audit
   SET status = 'ACKNOWLEDGED',
       replied_at = CURRENT_TIMESTAMP
 WHERE execution_attempt_id = :attemptId
   AND step_name = :stepName
   AND chunk_sequence = :chunkSequence
   AND status = 'PENDING';
```

- **1 row updated:** transitioned from pending to acknowledged for the first time.
- **0 rows updated:** could be a duplicate reply, stale reply, unregistered request, or a record already in error state; **re-read the row to classify it**, never assume every 0-row update is a duplicate.
- **Failure reply:** needs a distinct branch, e.g., `PENDING → FAILED`, storing sanitized error codes and diagnostics.

This audit design **illustrates idempotent reply recording**, not a requirement to create this table for `RemoteChunkingManagerStepBuilder` to run. If added, define transaction boundaries across audit writes, `JobRepository`, and broker ACKs. If audit succeeds before the framework records the chunk, you still need a recovery/reconciliation procedure.

Never compare just `COUNT(requests) == COUNT(replies)`; if one reply is duplicated and another request lost its reply, totals still match while the job **has not received every reply**. Count **distinct pending keys**.

## 11. Timeouts, Retries, and "Missing" Replies

A timeout only states that **the manager did not see a result in time**; it does not prove the worker failed to process the request. Consider:

```text
T1: manager sends request #41
T2: broker delivers to worker
T3: worker commits successfully
T4: network/broker delays reply
T5: manager times out and raises an error
T6: reply #41 arrives late
```

If the system blindly resends the request at T5, the worker can process items twice. **Request retries must be paired with business-write idempotency**, accounting for messages still in flight.

Timeouts to distinguish:

| Timeout | Symptom | What to inspect |
| --- | --- | --- |
| Publish timeout | Manager unsure if broker accepted request | Publisher confirms, routing, network |
| Excessive queue wait | Messages wait for idle workers | Queue depth/age, consumer count, prefetch |
| Worker processing timeout | Worker spends too long in DB/API | DB locks, transaction duration, external SLAs |
| Reply route timeout | Worker finished, reply never reaches manager | Reply destination, header mapping, converter, consumer |
| Manager receive timeout | `PollableChannel` yields no reply in time | ACK boundary, channel capacity, pending correlation |
| Job/step timeout | Waiting too long fails the job/step | Metadata, restart handling, and stale replies |

`ChunkMessageChannelItemWriter` and manager config expose parameters controlling reply wait behavior depending on version. Set timeouts from **p95/p99 chunk processing duration + queue/network latency + headroom**, rather than copying HTTP client defaults. Never set huge timeouts to mask broken reply routes or dead workers.

### Multi-Layer Retries

Map out every layer that can retry:

1. **Broker redelivery** of requests when workers do not ACK.
2. **Worker retry** of processor/writer on transient errors.
3. **Manager/job restart** after step failure or lost replies.

If all three layers retry without limits, a permanent error causes a **retry storm**. Define retry caps, backoff, DLQs, and completion criteria up front.

## 12. ACKs, Commits, and Correlation Do Not Create Exactly-Once

A classic failure timeline:

```mermaid
sequenceDiagram
    participant M as Manager
    participant B as Broker
    participant W as Worker
    participant D as Database
    M->>B: Request K
    B->>W: Deliver Request K
    W->>D: Write business data
    D-->>W: Commit OK
    Note over W: Crash before publishing reply/ACK
    B-->>W: Redelivery Request K
    W->>D: May write data again
    W->>B: Reply K
    B-->>M: Reply K
```

In this diagram, **correlation tells the manager the reply belongs to K**, yet **does not stop the worker from writing twice**. You need:

- Business keys/unique constraints or a deduplication inbox updated in **the same transaction** as the business write.
- An idempotency key stable across retries and restarts, distinct from transport message IDs that can change.
- For external side effects (emails, payments, events) outside the DB transaction, target-side idempotency or an outbox/equivalent design.
- Careful analysis of **DB commit → reply publish → broker ACK** under your real listener/transaction manager; crash windows always exist between steps unless coordinated mechanisms are used.

**You cannot achieve end-to-end exactly-once from a `correlationId` header alone.** Kill workers at each transaction milestone during testing to verify final business outcomes have zero duplicates.

## 13. Correlation When Restarting the Same JobInstance

Example:

| Time | JobInstance | JobExecution / attempt | Chunk | Status |
| --- | --- | --- | --- | --- |
| First run | `billing-date-2026-11-26` | Attempt A | `#41` | Sent, awaiting reply |
| After crash | Same JobInstance | Attempt B | `#41` or equivalent slice | May re-dispatch depending on checkpoint |
| Network delay | Same JobInstance | Attempt A | Reply `#41` | Arrives after Attempt B starts |

On restart, a **new JobExecution gets a new execution ID**, while `JobInstance` and identifying `JobParameters` still represent the same logical job. Meanwhile, step context/reader position may restore from checkpoints.

Safe design requires:

1. Distinguishing replies from **Attempt A** vs. **Attempt B**, never matching on `chunkSequence` alone.
2. Keeping **input snapshot/cutoff selection** consistent; re-reading mutated source data can emit different items under the same sequence.
3. Accounting for side effects already committed by Attempt A so Attempt B creates no duplicates.
4. Defining reply queue lifecycles, retry policies, and cleanup when an old manager dies.
5. Never manually editing `BATCH_JOB_EXECUTION`/`BATCH_STEP_EXECUTION` rows to "force completion"; use Spring Batch's restart and recovery contracts.

**Note on the standard protocol:** verify how `ChunkRequest.jobId` binds to executions and how the framework tracks sequences in your exact Spring Batch Integration version. The `executionAttemptId` pattern here is an **application-level enhancement**, not a field automatically added by standard builders.

## 14. Header Mapping and Serialization: Losing One Field Can Lose the Reply

Successful message dispatch does not prove correlation metadata survived all four hops:

```text
Manager outbound
  -> broker request
  -> worker inbound
  -> worker outbound
  -> broker reply
  -> manager inbound
```

For AMQP/JMS, verify:

- Payloads deserialize into proper `ChunkRequest`/`ChunkResponse` (or mapped types in a bridge) preserving `jobId`, `sequence`, and contribution.
- `correlationId` / custom `batchCorrelationId` headers survive adapters; inspect mapper allowlists/defaults rather than assuming setting a header in Java suffices.
- `replyTo` or reply routing keys are not dropped when workers create replies; with static reply queues, verify actual queues/bindings.
- Bidirectional message converters match schemas/versions.
- Redeliveries do not mint a fresh ID if that ID serves as an application deduplication key.

An integration test should log **hashes or IDs**, payload sizes, masked headers, and timestamps at each hop—never full payloads containing sensitive data. For schema changes, test old manager ↔ new worker and new manager ↔ old worker before rolling deployment.

## 15. Observability and Bottleneck Measurement via Correlation

Correlation ties together logs across manager, broker, and workers. Each event can log:

```text
event=request_published
jobExecutionId=9182
chunkSequence=41
correlationId=attempt-A:invoiceRemoteManagerStep:41

event=worker_committed
correlationId=attempt-A:invoiceRemoteManagerStep:41
durationMs=840

event=reply_received
correlationId=attempt-A:invoiceRemoteManagerStep:41
outcome=accepted
```

This is a **custom log format**, not fields emitted automatically by Spring Batch. Measure:

| Metric | Question answered |
| --- | --- |
| `requestsSent`, `uniqueRepliesAccepted`, `pendingRequests` | How many requests is the manager truly waiting on? |
| `duplicateReplies`, `staleReplies`, `unknownReplies` | Are there routing errors, retries, or inconsistent restarts? |
| `requestToReplyLatency` p50/p95/p99 | Is end-to-end slowness in queues, workers, or reply paths? |
| Request/reply queue depth and message age | Which direction is congested? |
| Worker processing duration, DB lock/connection wait | Are workers the bottleneck? |
| Redeliveries, DLQ, conversion errors | Are brokers/serializers dropping or duplicating work? |
| Real committed rows, duplicate business keys | Is business output accurate after retries/restarts? |

**Avoid high-cardinality metrics:** never attach per-`jobExecutionId` or `chunkSequence` labels in Prometheus/Micrometer across millions of chunks. Use logs/tracing for detailed IDs, and aggregate metrics by job name, step, error type, and worker pool.

To find concurrency limits, run multiple consumer concurrency levels (e.g., 1, 2, 4, 8) on identical datasets; compare throughput, pending replies, DB locks, and CPU. If workers finish fast yet `reply_received` lags, fix **reply routing/consumers/converters** before adding workers.

## 16. Failure Scenarios and Troubleshooting

| Symptom | Hypothesis | First diagnostic step |
| --- | --- | --- |
| Request queue empty, manager still waiting | Replies not arriving or failing correlation | Inspect reply queue, correlation, and pending keys |
| Reply queue has messages, `PollableChannel` empty | Inbound adapter/ACK/converter error | Trace inbound adapter and error channel |
| Two managers both log unknown replies | Competing consumption on a shared reply queue | Identify owner/destination for each reply |
| `requestsSent == repliesReceived` yet step unfinished | Duplicate replies masking lost replies | Count **distinct accepted correlation keys** |
| Reply A arrives after restart B | Stale reply | Distinguish attempts and quarantine |
| Worker commits then broker redelivers | Crash before reply/ACK | Verify business writer idempotency |
| Failed reply counted as "done" | Counting replies without checking `successful` status | Separate transport ACK from chunk outcome |
| Converter reports type error | Incompatible headers/content-type or DTO | Inspect both payload and header mapper |
| Reply queue growing fast | Slow manager consumption, channel capacity, or routing issue | Measure poll latency and consumer throughput |
| A chunk waits forever | Reply lost, infinite timeout | Bound wait/retries and define explicit recovery |

### Incident Handling Procedure

1. Identify the failed `JobExecution` and step; snapshot metadata state before intervening.
2. Pick one pending correlation key; trace request publish → broker delivery → worker result → reply publish → manager receive.
3. Identify **the lost hop** and determine whether workers already committed business changes.
4. Check for duplicate/late/stale messages under the same key—never purge an entire queue just to clear backlog.
5. Execute retry/restart per runbook with idempotency and final data verification.
6. Add metrics/alerts so similar failures surface immediately next time.

## 17. Lab and Failure-Injection Tests

Set up a test environment with a real broker, one manager, two workers, `chunkSize=50`, and 500 unique business records. Keep inputs identical across runs. Verify at minimum:

1. **Happy path:** all requests receive valid replies; manager completes and the target table holds exactly 500 business keys.
2. **Out-of-order:** make Worker A process chunk `#1` slower than Worker B processes `#2`; ensure `StepContribution` never mixes up.
3. **Duplicate reply:** deliberately republish a reply with identical correlation in test; chunk results must never be added twice.
4. **Lost reply:** temporarily block the worker reply outbound path; observe pending counts and timeouts—never assume "DB did not commit" from timeout alone.
5. **Two managers:** run two `JobExecution`s concurrently; verify destination/correlation isolation stops either manager from stealing the other's replies.
6. **Restart:** kill the manager and restart the same `JobInstance`; deliver a late reply from the old attempt and ensure it does not pollute the new attempt.
7. **Crash after commit:** kill a worker in the window after DB commit before reply/ACK; check idempotency, duplicate delivery, and final job status.
8. **Conversion error:** alter headers/schema in test to verify responses are rejected/quarantined rather than infinitely requeued.

Record results in a table:

| Test case | Unique requests | Unique accepted replies | Duplicates/stale | Accurate business rows | Job outcome |
| --- | ---: | ---: | ---: | ---: | --- |
| Happy path | Per input data | Equals requests | 0 | 500 | `COMPLETED` |
| Out-of-order | Unchanged | Equals requests | 0 | 500 | `COMPLETED` |
| Duplicate reply | Unchanged | Does not increase | ≥1 duplicate | 500 | Per policy |
| Late reply after restart | Per checkpoint | Never credited to wrong attempt | ≥1 stale | 500 | Per restart policy |
| Worker crash after commit | Redelivery possible | Per valid requests | Duplicates possible | 500 | `COMPLETED` after proper recovery |

This table states **expected criteria**, not live test output. If a test harness injects synthetic replies outside the standard protocol, keep it isolated from production and avoid corrupting `ChunkMessageChannelItemWriter` state.

## 18. Self-Check Exercises

**Question 1.** The manager sends sequences `7`, `8`, `9`. A worker replies with `9` first. What should the manager do?

**Answer:** Match reply `9` by job/execution context and pending request `9`. Never attribute it to `7` just because it arrived first.

**Question 2.** Two jobs run concurrently, both emitting sequence `15`. Is using `15` alone sufficient for correlation?

**Answer:** No. Attach job/execution scope identity (and step when needed), and validate replies against the active attempt.

**Question 3.** Managers A and B consume from the same reply queue. B receives A's reply, sees a mismatch, and ACKs it. Did correlation ID solve the problem?

**Answer:** No. Correlation detected the misdelivery, yet the mistaken ACK lost A's reply. You need proper routing or ownership/requeue/quarantine design so messages reach the right manager.

**Question 4.** A worker commits to the DB and crashes before sending its reply. The broker redelivers the request. Does adding `correlationId` alone prevent duplicate data?

**Answer:** No. Business-layer idempotency or coordinated transactions are required; correlation only pairs requests and replies.

**Question 5.** Totals show 100 requests and 100 replies. One request received 2 replies and another got none. Can you mark the job complete based solely on the two counts?

**Answer:** No. Only 99 distinct requests were answered. Count distinct accepted keys and identify which request remains pending.

**Question 6.** A reply from Attempt A arrives after Attempt B restarted under the same `JobInstance`. Should B's completion counter automatically increment?

**Answer:** No. Validate execution context and committed business state; stale replies are classified as stale or handled by an explicit recovery procedure, never matched by sequence alone.

## 19. Reference Documentation

- [Spring Batch — Scaling and Parallel Processing / Remote Chunking](https://docs.spring.io/spring-batch/reference/scalability.html): manager/worker flow and scaling models.
- [Spring Batch 5.2 API — ChunkRequest](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/ChunkRequest.html): request, `jobId`, `sequence`, and contribution.
- [Spring Batch 5.2 API — ChunkResponse](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/ChunkResponse.html): response and chunk result details.
- [Spring Batch 5.2 API — ChunkMessageChannelItemWriter](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/ChunkMessageChannelItemWriter.html): manager-side chunk dispatch and reply collection over messaging.
- [Spring Batch 5.2 API — RemoteChunkingManagerStepBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/RemoteChunkingManagerStepBuilder.html): configuring `outputChannel` and `inputChannel`.
- [Spring Batch 5.2 API — RemoteChunkingWorkerBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/RemoteChunkingWorkerBuilder.html): worker request/reply flow.
- [Spring Integration — Messaging Channels](https://docs.spring.io/spring-integration/reference/channel.html): `MessageChannel`, `QueueChannel`, and in-app message passing.
- [Spring Integration — AMQP Support](https://docs.spring.io/spring-integration/reference/amqp.html): adapters, headers, and routing via RabbitMQ.

**Key takeaway:** correlation between `ChunkRequest` and `ChunkResponse` must resolve **the right request, the right execution, the right step, and the right pending state**—not merely slap a `correlationId` string onto a message. When multiple workers and managers operate concurrently, you need **accurate reply routing, deduplication, timeout/restart handling, idempotent writers, and end-to-end observability**. A reply reaching the broker does not guarantee the manager has recorded a successful chunk.
