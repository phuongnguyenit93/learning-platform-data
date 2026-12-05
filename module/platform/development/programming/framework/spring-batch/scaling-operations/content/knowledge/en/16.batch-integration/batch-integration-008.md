# Correlation headers of batch messages in Spring Batch Integration

## Lesson objectives

When Spring Batch runs in **remote chunking** or **remote partitioning** mode, a manager can send many requests to workers via Spring Integration and a message broker. Workers process at varying speeds, replies can arrive out of send order, requests can be redelivered, and some replies can be delayed or lost. To know **which unit of work a reply belongs to**, the system needs a reliable request–reply linking mechanism.

The **correlation header** is a vital part of that mechanism. However, correlation ID **does not mean** `messageId`, `JobExecutionId`, `StepExecutionId`, trace ID, message key, or idempotency key. Misusing any of these identifiers can cause the manager to mis-match replies, cause an aggregator to mix messages, or cause a chunk to be written multiple times after retries.

This lesson belongs to the **Spring Batch Integration** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, aimed at scaling high-volume workloads via multi-threaded steps, parallel steps, partitioning, and distributed architectures while ensuring thread safety, retry/restart, bottleneck measurement, and operability.

After this lesson, you will be able to:

- Explain correlation headers at the message, request–reply, and message-group levels.
- Distinguish correlation IDs from message IDs, job/step execution IDs, sequence numbers, trace IDs, and idempotency keys.
- Design request–reply linking identifiers when many chunks or partitions run concurrently.
- Understand the roles of `correlationId`, `sequenceNumber`, and `sequenceSize` in Spring Integration.
- Propagate headers across AMQP/RabbitMQ, Kafka, or gateways without assuming headers survive automatically.
- Handle duplicate replies, timeouts, late replies, broker redeliveries, and safe restarts.
- Write tests confirming messages are never mis-matched and business side effects never repeat.
- Measure latency, in-flight requests, and correlation errors when scaling workers.

## 1. Why must requests and replies be correlated?

Suppose the manager has sent three chunks:

~~~text
09:00:00  Request A → Worker 1
09:00:01  Request B → Worker 2
09:00:02  Request C → Worker 3
~~~

Because processing costs vary, the reply order may be:

~~~text
09:00:03  Reply B
09:00:04  Reply C
09:00:08  Reply A
~~~

If the manager simply pairs the **first reply to arrive** with the **first request sent**, results will be wrong. An identifier or protocol state must bind each reply back to the exact original request.

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Broker
    participant A as Worker A
    participant B as Worker B

    M->>Q: Request A, correlation=A
    M->>Q: Request B, correlation=B
    Q->>A: Request A
    Q->>B: Request B
    B-->>Q: Reply B, correlation=B
    Q-->>M: Reply B
    A-->>Q: Reply A, correlation=A
    Q-->>M: Reply A
    Note over M: Match B↔B, A↔A even though replies arrive out of order
~~~

**Correlation** answers the question: *which conversation, logical work unit, or message group does this message belong to?* Depending on the case, the goal is to:

1. Match a **reply** to its corresponding **request**.
2. Assemble child messages into **one group** produced by a splitter.
3. Link logs and metrics across manager, broker, and workers.
4. Detect late replies, duplicate messages, or responses no longer belonging to an active pending request.

**Important:** correlation helps with **identification**; it does not by itself guarantee that a message is processed once, in order, or committed successfully.

## 2. No single “ID” solves every problem

Identifiers appearing simultaneously in a batch system:

| Identifier | Question it answers | Typical lifecycle |
| --- | --- | --- |
| `MessageHeaders.ID` / message ID | Which message envelope is this? | Can change when rebuilding/resending a message |
| Request–reply **Correlation ID** | Which request or conversation does the reply belong to? | Usually stable within one logical request–reply exchange |
| Aggregator **Correlation ID** | Which group does the message belong to for assembly? | Shared across child messages of one group |
| `sequenceNumber` | Which position in a sequence/group is this message? | Per group; not automatically business commit order |
| `sequenceSize` | How many elements is the group expected to have? | Set by splitter/aggregator when known upfront |
| **JobInstance identity** | Which logical processing run by `JobParameters`? | Spans across restarts |
| **JobExecutionId** | Which job execution attempt? | Changes when a restart creates a new `JobExecution` |
| **StepExecutionId** | Which execution of a specific step/partition? | Belongs to `JobExecution`; may change on re-execution |
| Application-defined **logical chunk ID** | Which logical data unit is being processed? | Must be clearly defined to handle retries/replays |
| **Idempotency key** | Has this side effect already been applied? | Durable per business operation |
| **Trace ID / span ID** | Which observability trace does this activity belong to? | Per trace/span; does not replace business identity |
| **Broker key / routing key** | Where is the message routed? | Determined by topology and partition/queue |

Different IDs may ride inside the same message yet **do not share the same semantics**. For example, using `messageId` as a duplicate-write guard fails when the broker or app recreates a message with a new ID for the same side effect.

Likewise, using only `jobExecutionId` as the correlation ID for **every chunk** in a job is insufficient to pair chunk A's reply specifically with request A: thousands of chunks share that same value.

### A design principle

**An ID must have an explicit contract covering uniqueness scope, generation, lifetime, and behavior across retries/restarts.** If you cannot write down that contract, do not use that ID to drive critical logic.

## 3. Correlation headers in Spring Integration

Spring Integration uses message headers to carry metadata. Headers commonly tied to message correlation and grouping are:

- `correlationId`: identifier linking messages belonging to the same conversation/group in supporting components.
- `sequenceNumber`: position of the message within a sequence created by a component.
- `sequenceSize`: expected sequence or group size when known upfront.
- `replyChannel`: channel receiving replies in message-driven request–reply where gateway/channel models support it.
- `errorChannel`: error-handling channel in the corresponding flow.
- `id` and `timestamp`: Spring Message envelope metadata.

Exact header names and how the framework generates/copies them depend on **the component**, **version**, and **message mapper**. For instance, a splitter may generate correlation/sequence headers for child messages, while a messaging gateway manages correlation to match replies. Never assume every header crosses a broker under the same name, data type, or by default.

### Two easily confused correlation scenarios

**Request–reply correlation:**

~~~text
Request chunk-17 ─────→ worker
Reply chunk-17   ←───── worker

Correlation represents the same request/chunk
~~~

**Splitter–aggregator correlation:**

~~~text
Input batch-X → split into X-1, X-2, X-3
                       \      |      /
                       aggregator group X

Correlation represents the same GROUP
~~~

Using the same header for both meanings without designing separate group identities can cause an aggregator to merge replies incorrectly or a gateway to lose accurate matching.

**Recommendation:** clearly separate **framework/protocol-owned correlation** from **application correlation** that you add. When unsure which component reads `correlationId`, prefer a dedicated custom header like `batchLogicalCorrelationId` and avoid arbitrarily overwriting framework-owned headers.

## 4. Where correlation sits in remote chunking

In remote chunking, the **manager** typically runs `ItemReader` and creates chunks; **workers** receive chunks, run configured `ItemProcessor`/`ItemWriter`, and send replies back. The manager maintains the manager step's state.

~~~mermaid
flowchart LR
    SRC[("Source")] --> M["Manager Step<br/>read + chunk"]
    M --> OUT["Request outbound adapter"]
    OUT --> Q[["Broker requests"]]
    Q --> WA["Worker A"]
    Q --> WB["Worker B"]
    WA --> DEST[("Destination")]
    WB --> DEST
    WA --> REPLY[["Broker replies"]]
    WB --> REPLY
    REPLY --> IN["Reply inbound adapter"]
    IN --> M
~~~

Each in-flight chunk may involve:

- Manager `JobExecution` ID and manager `StepExecution` ID.
- Chunk identifier/sequence supplied by protocol or application.
- Request ID sent over transport.
- Protocol correlation needed by gateway/reply matching.
- Application correlation ID for logging/tracing/reconciliation.
- Idempotency key for items or actual side effects.

Spring Batch Integration defines a request/reply contract for remote chunking; **do not alter core framework payloads or headers** without checking version compatibility, because the manager relies on them to receive replies and update state.

### Manager can receive replies out of order

If A takes 30 seconds and B takes 2 seconds, B returns first. This is not an error. The system must match replies using the protocol contract, never **arrival order**.

### Workers do not necessarily have per-partition StepExecutions like remote partitioning

Remote chunking and remote partitioning differ. In **remote partitioning**, workers execute worker `StepExecution`s assigned by the manager; in **remote chunking**, workers process chunks read by the manager. Do not design remote chunking correlation assuming every worker has a partitioned `StepExecution` per chunk.

## 5. Where correlation sits in remote partitioning

Remote partitioning uses **`StepExecutionRequest`** or an equivalent partition execution request contract. The manager creates per-partition `StepExecution`s, and workers retrieve metadata and run the worker step.

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant R as JobRepository
    participant Q as Broker
    participant W as Worker

    M->>R: Create StepExecution for partition
    M->>Q: Request(partition, stepExecutionId)
    Q->>W: Deliver request
    W->>R: Retrieve StepExecution/ExecutionContext
    W->>W: Run worker step
    W->>R: Persist status/checkpoint
    W-->>Q: Reply/Execution status
    Q-->>M: Return result for matching partition
~~~

Here `stepExecutionId` plays a central role in locating the worker `StepExecution`. Still, distinguish:

- `stepExecutionId` is the execution identity in `JobRepository`.
- Request–reply correlation pairs a communication request with its response.
- Partition name/`ExecutionContext` defines the business input.
- Idempotency keys protect side effects when work re-runs.

Using only partition name `partition-0` as correlation across **two different `JobExecution`s** risks mixing late responses. Scope identity by run, step, or an appropriate namespace.

## 6. Rules for building collision-free correlation IDs

A practical application correlation key for **one chunk request in one execution** might look like:

~~~text
batch:jobExecution=901:stepExecution=945:chunk=000042
~~~

Meaning:

- `jobExecution=901` identifies the run.
- `stepExecution=945` identifies the manager step in that run.
- `chunk=000042` distinguishes the request within the step.

This is an **application naming suggestion**, not a mandatory standard format enforced by Spring Batch or brokers.

### Things to avoid

- Using only `chunk=42`: collides easily across jobs/steps.
- Using only `stepName=importStep`: identical across multiple executions.
- Using only `jobExecutionId`: shared across many requests in the same job.
- Using only millisecond timestamps: can collide and changes on retries.
- Generating a new UUID on every retry and using it as an idempotency key: turns every retry into a “new unit.”
- Putting full personal data, tokens, or sensitive payloads in correlation headers.
- Using overly long keys that bloat message sizes and metric cardinality unnecessarily.

### Behavior across lifecycles

| Scenario | Desired ID contract |
| --- | --- |
| Request sent for the first time | Unique ID among pending requests |
| Broker redelivers the exact request | Correlation logic still recognizes the same request |
| Manager sends an intentional retry | Tied to the same logical work, distinguishing attempts if needed |
| Job restarts as a new `JobExecution` | Protocol correlation may be new; business idempotency still protects replays |
| A business event crosses multiple chunks/runs | Idempotency relies on business key/event ID, not correlation ID alone |

**Important:** auto-incrementing chunk sequence numbers can depend on how the manager reads and chunks data. Across a restart, never assume chunk 42 holds the exact same items as before. If deduplication must span restarts, bind it to **business keys and business operations/effects**, or a durably persisted logical work ID.

## 7. Correlation headers are not idempotency keys

Suppose the manager sends a chunk, the worker commits to the DB, and the reply is lost. The request may be redelivered per policy. Correlation ID identifies it as **the same conversation/work unit**, yet does not stop SQL from executing a second time.

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Broker
    participant W as Worker
    participant D as Database

    M->>Q: Request corr=C42
    Q->>W: Request corr=C42
    W->>D: COMMIT data
    W--xM: Reply lost
    Q-->>W: Redelivery corr=C42 (per config)
    W->>D: Must guard against duplicate side effects
    W-->>M: Reply corr=C42
~~~

If the writer runs `UPDATE counter = counter + 1` when the same event re-runs, the counter increments twice. To prevent this, use an **idempotent writer** or a ledger/unique constraint on the business key within the appropriate transaction.

### Distinguish two questions

- *“Which request does this reply belong to?”* → correlation.
- *“Have this request's business effects already committed?”* → idempotency/transactions/reconciliation.

Solving the first question correctly does not automatically solve the second.

## 8. Correlation IDs and sequence headers do not guarantee commit order

`sequenceNumber` and `sequenceSize` headers often appear when a splitter tags messages so an aggregator can rebuild a group. However:

1. Sequence numbers express **logical position in a group**, not commit time.
2. Two workers can receive sequential messages and finish in reverse order.
3. Retries cause a sequence number to reappear.
4. Group size may be unknown upfront in streaming flows or variable groups.
5. Assembling a complete group does not prove all side effects committed in business order.

Example:

~~~text
sequenceNumber=1 → worker A: slow 10 seconds
sequenceNumber=2 → worker B: fast 1 second
sequenceNumber=3 → worker C: fast 2 seconds

Reply/commit: 2, 3, 1
~~~

If business rules require event version 1 before version 2, design **key affinity**, DB sequence guards, or sequential processing where required. Correlation headers only identify groups; they do not turn workers into a serial FIFO queue.

## 9. Designing custom application headers without breaking the framework

When Spring Batch Integration or a messaging gateway manages request/reply correlation, the application can add headers for audit/tracing while **avoiding overwriting protocol headers**.

A custom header set:

| Application header | Meaning |
| --- | --- |
| `batchLogicalCorrelationId` | Links logs/metrics for one logical chunk request |
| `batchRunKey` | Identified business run/cutoff identity |
| `batchManagerStepExecutionId` | Manager `StepExecution` ID for investigation |
| `batchWorkKey` | Durable-boundary logical work ID if defined by the application |
| `batchAttempt` | **Application-layer** retry attempt count, if tracked |
| `batchPayloadVersion` | Message/payload contract version |

These are **suggested application names**, not headers provided automatically by Spring Batch. In practice, both sides must agree on header names, types, and ownership.

**Rules:**

- Do not arbitrarily modify framework-owned correlation/reply/sequence headers used by the protocol.
- Custom headers survive converters/adapters only when mapper configuration permits them.
- Data needed for correctness must be verified against metadata or contract payloads—**never trust an unvalidated header**.
- Header names and serialization must be stable enough for manager/worker version skew.
- Do not place custom Java objects that are hard to serialize into broker headers without an explicit contract.

## 10. Java example: creating application correlation headers

The example below uses **Spring Messaging** to attach headers to an existing message. It does not replace the remote chunking protocol; it is a metadata layer usable at designed flow boundaries.

~~~java
import org.springframework.messaging.Message;
import org.springframework.messaging.support.MessageBuilder;

public final class BatchCorrelationHeaders {

    public static final String LOGICAL_CORRELATION_ID =
            "batchLogicalCorrelationId";

    public static final String RUN_KEY = "batchRunKey";

    public static final String MANAGER_STEP_EXECUTION_ID =
            "batchManagerStepExecutionId";

    public static final String ATTEMPT = "batchAttempt";

    private BatchCorrelationHeaders() {
    }

    public static <T> Message<T> annotate(
            Message<T> original,
            String correlationId,
            String runKey,
            long managerStepExecutionId,
            int attempt) {

        if (correlationId == null || correlationId.isBlank()) {
            throw new IllegalArgumentException(
                    "correlationId must not be blank");
        }
        if (runKey == null || runKey.isBlank()) {
            throw new IllegalArgumentException(
                    "runKey must not be blank");
        }
        if (attempt < 0) {
            throw new IllegalArgumentException(
                    "attempt must not be negative");
        }

        return MessageBuilder.fromMessage(original)
                .setHeader(LOGICAL_CORRELATION_ID, correlationId)
                .setHeader(RUN_KEY, runKey)
                .setHeader(
                        MANAGER_STEP_EXECUTION_ID,
                        managerStepExecutionId)
                .setHeader(ATTEMPT, attempt)
                .build();
    }
}
~~~

### Points to note

- `MessageBuilder.fromMessage` uses the existing message as a base so payloads and useful headers are not dropped.
- The example does **not** overwrite framework `correlationId` or `replyChannel`.
- A `batchAttempt` header distinguishes attempts for observability; **do not** turn attempt numbers into unique side-effect keys.
- When sending over a broker, confirm converters and header mappers actually propagate these custom headers.
- If the same message is rebuilt, `MessageHeaders.ID` can differ; never use it to compare logical chunks.

Example generating a correlation ID from a scope **genuinely stable within one `StepExecution`**:

~~~java
public static String correlationForExecution(
        long jobExecutionId,
        long managerStepExecutionId,
        long logicalChunkSequence) {

    if (jobExecutionId <= 0
            || managerStepExecutionId <= 0
            || logicalChunkSequence < 0) {
        throw new IllegalArgumentException(
                "Invalid execution or sequence");
    }

    return "job-" + jobExecutionId
            + ":step-" + managerStepExecutionId
            + ":chunk-" + logicalChunkSequence;
}
~~~

**Limitation:** use `logicalChunkSequence` only when the application/protocol defines it clearly and manages uniqueness. Never assume every chunk keeps the same sequence number after a restart. If only needed for logging, a separate request ID works as long as it is kept distinct from idempotency keys.

## 11. When to use standard Spring Integration correlation headers?

Spring Integration provides constants for correlation/sequence headers via `IntegrationMessageHeaderAccessor` in the corresponding versions.

Example of a **message in an application-defined workflow**, leaving the existing remote chunking protocol untouched:

~~~java
import org.springframework.integration.IntegrationMessageHeaderAccessor;
import org.springframework.messaging.Message;
import org.springframework.messaging.support.MessageBuilder;

public static Message<String> groupedMessage(
        String payload,
        String groupId,
        int sequenceNumber,
        int sequenceSize) {

    if (sequenceNumber < 1 || sequenceSize < sequenceNumber) {
        throw new IllegalArgumentException("Invalid sequence");
    }

    return MessageBuilder.withPayload(payload)
            .setHeader(
                IntegrationMessageHeaderAccessor.CORRELATION_ID,
                groupId)
            .setHeader(
                IntegrationMessageHeaderAccessor.SEQUENCE_NUMBER,
                sequenceNumber)
            .setHeader(
                IntegrationMessageHeaderAccessor.SEQUENCE_SIZE,
                sequenceSize)
            .build();
}
~~~

For a three-element group, all three messages share `groupId`, while `sequenceNumber` is 1, 2, and 3 respectively.

**Do not apply this blindly onto remote chunking requests:** if the framework/gateway uses its own correlation header to match individual chunks, overwriting it with a shared group ID can break request/reply matching.

### Selection guide

- **Application-designed Spring Integration splitter/aggregator:** use standard correlation/sequence headers per component contract and verify the release strategy.
- **Framework-configured gateway/remote chunking protocol:** let the component own protocol headers; add separate headers for application correlation if needed.
- **Tracing/observability:** use dedicated trace contexts and stable application headers; never arbitrarily turn trace IDs into group keys.

## 12. Request–reply gateways and correlation lifecycle

In Spring Integration, a messaging gateway is one way to represent request–reply. A gateway may use headers such as reply channel, error channel, or private metadata to bind requests to responses.

When crossing a **process/broker boundary**:

- An in-JVM `replyChannel` may be a temporary object or channel **that cannot be serialized as-is**.
- Broker inbound/outbound gateways may use destination/`reply-to` and corresponding broker correlation properties.
- Adapters convert headers between Spring Message and broker message properties.
- Timeouts can cause the caller to stop waiting even while the worker is finishing.
- Late replies must be handled rather than mis-matched onto a new request.

**Therefore, do not copy all Spring Message headers blindly into JSON and ship them over a broker.** Use supported adapters/gateways, define a contract for headers permitted over transport, and test behavior on your running version.

### A safe rule

If a gateway generates its own protocol correlation ID, **do not alter that ID** in custom middleware. Add `batchLogicalCorrelationId` for logging and leave gateway correlation in the transport layer.

## 13. AMQP/RabbitMQ: correlation ID and reply-to

In AMQP, messages can carry properties such as **correlation ID** and **reply-to**. Spring Integration AMQP adapters/gateways provide mechanisms to map messages and these properties, with details depending on version and configuration.

~~~mermaid
flowchart LR
    M["Manager Gateway"] --> REQ[["AMQP request queue"]]
    REQ --> W["Worker inbound gateway"]
    W --> REP[["AMQP reply queue / reply-to"]]
    REP --> M
~~~

### Things to verify

1. Manager sends requests through the **exact exchange/routing key/queue**.
2. Workers read requests using a compatible message converter.
3. AMQP correlation properties or protocol headers are preserved consistently.
4. Workers reply to the **exact destination** the manager is waiting on.
5. With multiple concurrent outstanding requests, the manager matches replies by correlation, not FIFO.
6. If a worker commits DB then loses the reply, retry/redelivery is handled via idempotency.
7. When sharing one reply queue across multiple manager instances, prevent one instance from consuming and losing another instance's replies outside supported gateway mechanisms.
8. Acknowledgements, consumer concurrency, prefetch, and timeouts do not create infinite retry loops.

### Do not confuse these fields

| Field / info | Role |
| --- | --- |
| AMQP correlation ID | Supports request–reply linking at the transport/gateway layer |
| AMQP reply-to | Indicates where replies should be sent |
| Spring Integration `correlationId` | Framework header usable for conversations/groups |
| Application `batchLogicalCorrelationId` | Application-defined audit/trace correlation |
| Job/StepExecution IDs | Identify execution state inside Spring Batch |
| Business idempotency key | Prevents side effects from being applied again |

These values **are not necessarily identical**. A gateway can manage protocol correlation while the application observes via its own dedicated header.

## 14. Kafka: partition keys are not correlation IDs

In Kafka, a **message key** is commonly used to determine the target partition. Records sharing a key can be appended to the same topic partition under matching producer/partitioner rules, yet Kafka does not automatically create request–reply semantics from that key alone.

A request–reply design over Kafka must clarify:

- Request and reply topics.
- How correlation IDs travel via Kafka headers or converter-managed payloads.
- Consumer groups, topic partitions, and worker ownership.
- How the manager matches a reply to its pending request.
- Offset commits, retries, duplicate deliveries, and message retention.
- Using keys to preserve per-aggregate ordering when business logic requires it—**separate** from request–reply correlation.

**Do not habitually use a Kafka key as an idempotency key.** If the key is just `customer-42`, many legitimate transactions for that customer share the same key; deduplicating by key would drop valid work.

### Kafka header values

Kafka record headers are name and **byte array** pairs. If the application maps `batchLogicalCorrelationId` itself, agree on encoding (such as UTF-8) and write integration tests verifying headers round-trip back into the right type.

Never guess that a `String` on a Spring Message becomes an equivalent `String` on every consumer. Header mappers and message converters must be verified with round-trip tests.

## 15. Splitters, aggregators, and two levels of correlation

Spring Integration provides **Splitter** (splitting one message into parts) and **Aggregator** (assembling parts back into a group) patterns. This is where `correlationId`, `sequenceNumber`, and `sequenceSize` typically carry clear meaning.

~~~mermaid
flowchart TB
    IN["Input batch X"] --> SPLIT["Splitter"]
    SPLIT --> X1["X.1: correlation=X, seq=1/3"]
    SPLIT --> X2["X.2: correlation=X, seq=2/3"]
    SPLIT --> X3["X.3: correlation=X, seq=3/3"]
    X1 --> AGG["Aggregator group X"]
    X2 --> AGG
    X3 --> AGG
    AGG --> OUT["Assembled result"]
~~~

### The crucial difference

If a job has 200 chunk requests needing 200 replies, **all replies should not automatically share one correlation ID just because they belong to the same job** if the manager/gateway relies on that correlation to match individual requests.

If you intentionally form **a group of 200 replies** to wait for the whole job, you can use a shared *group ID*, provided you add a separate **per-chunk request ID**. Those are two levels:

~~~text
jobGroupId       = job-901-step-945
chunkRequestId   = job-901-step-945-chunk-000042
~~~

- `jobGroupId` aggregates 200 results if the aggregator algorithm requires it.
- `chunkRequestId` identifies each individual request/reply.
- `businessIdempotencyKey` guards each item/chunk's side effects.

Never confuse “group correlation” with “request–reply correlation.”

### Sequence size may not be fixed

With streaming, filtering, retries, or initially unknown datasets, group membership count may not be known upfront. An aggregator hard-wired to `sequenceSize=200` can wait forever if the actual group has fewer elements.

Choose **release strategies**, timeouts, partial-result handling, and recovery based on business needs—never assume every splitter group has an upfront known size.

## 16. Aggregators: right correlation with the wrong release strategy is still dangerous

An aggregator typically requires:

1. **Correlation strategy** determining which group a message belongs to.
2. **Message store** holding in-progress group messages.
3. **Release strategy** deciding when the group is ready to complete.
4. **Group timeout/expiry** to handle incomplete groups.
5. **Duplicate handling** when a message for the same work is redelivered.
6. **Output processing** once the group releases.

If the correlation ID is set to just `jobName`:

~~~text
group = "nightly-import"
~~~

then **two concurrently running `JobExecution`s** can get merged together. Use a sufficiently distinct namespace:

~~~text
group = "nightly-import:jobExecution=901:managerStep=945"
~~~

Even then, if a job restarts as a new `JobExecution`, the old group may still sit in the message store; you need expiry/cleanup policies and run isolation.

### Message stores and restarts

An aggregator using only an **in-memory message store** loses waiting messages if the JVM dies. If business requirements demand surviving crashes across group states, use a durable message store or explicit reconciliation/re-read design with matching transaction semantics.

**Collecting all replies does not automatically mean writers wrote accurate data.** If workers failed or had non-transactional side effects, inspect execution statuses and reconcile business records rather than merely counting messages.

## 17. Timeouts: correlation stays valid while the request may expire

Suppose the manager sends `C42` and waits 20 seconds. A worker is slowed by the DB and replies after 30 seconds:

~~~text
T+00s  Request C42
T+20s  Manager timeout, no caller waiting anymore
T+30s  Reply C42 arrives
~~~

The reply still has the **right correlation**, yet there may no longer be an active request waiting to pair with it. The system needs policies to:

- Record late replies in logs and metrics.
- Check metadata in case the worker already committed.
- Never pair reply `C42` with request `C43`.
- Never automatically trigger new side effects simply because a reply missed the timeout.
- Safely handle the “committed but unconfirmed” state.

### Timeout does not cancel a transaction

A manager request timeout **does not guarantee** the worker stopped. In distributed systems, a caller giving up while a worker keeps running is a normal failure mode. Re-dispatching the work without checking the prior worker can result in **two workers processing the same logical work**.

Correlation IDs help identify messages belonging to the same work unit, while **ownership, fencing, idempotency, and `JobRepository` status** are the real incident-handling tools.

## 18. Duplicate replies and duplicate requests

Not only can requests be redelivered; replies can also be received multiple times due to retries/offsets/acks.

### Example scenario

~~~text
Manager outstanding: C42
Worker processed C42, sent Reply C42
Manager receives Reply C42 and marks done
Broker or adapter redelivers Reply C42
~~~

If the manager treats every reply as a brand-new result and increments `completedCount` twice, an aggregator can release a group prematurely. Identify duplicate replies using **request identity + already-processed state**, per framework contract.

### Logical state machine

~~~mermaid
flowchart TD
    A["Request C42: SENT"] --> B["WAITING_REPLY"]
    B -->|First valid reply| C["COMPLETED"]
    B -->|Timeout| D["UNKNOWN / RECONCILE"]
    D -->|Metadata confirms completion| C
    D -->|Safe to re-execute| E["RETRY_PENDING"]
    E --> B
    C -->|Duplicate reply| F["IGNORE + AUDIT"]
    F --> C
~~~

This is an application model for reasoning, **not the exact internal state machine of Spring Batch Integration**. Real systems must follow the framework's specific protocol and metadata.

Never use correlation ID alone as proof that a request succeeded; it only identifies the work unit. Always check response status and execution outcomes.

## 19. Restarts: when JobExecutionId changes

An easily overlooked detail is that **`JobInstance`** and **`JobExecution`** do not share the same lifecycle.

Example:

~~~text
JobInstance "daily-close" with businessDate=2026-11-25
    JobExecution 901: FAILED
    JobExecution 907: restart same JobInstance
~~~

If correlation IDs namespace by `jobExecutionId`, old requests belong to 901 and new ones to 907, preventing cross-execution reply mix-ups. Yet 907's business logic may still need to **reprocess data that 901 partially wrote**.

Therefore:

- Protocol correlation may be fresh per `JobExecution`.
- Partition/chunk identity must follow the restart contract.
- Idempotency keys must protect business side effects across executions.
- Readers/checkpoints may regroup items into different chunks after a rollback/restart.
- Replies from an older execution may arrive late after a new execution starts.
- Never alter the input window/range of the same logical work on restart while checkpoints depend on it.

### Avoiding “same ID, different data”

If correlation relies on `chunkSequence=42` and after a restart chunk 42 contains **a different set of items**, using it for deduplication will drop data. An identifier is meaningful only if both sides agree on **what it identifies**.

**Best practice:** recover at Spring Batch's metadata/`StepExecution` level with business-key idempotency; use correlation IDs for investigation and conversation linking, not as the entire restart mechanism.

## 20. Persisting deduplication state in a database

Suppose a chunk contains multiple write operations. If operations must be safely repeatable across job restarts, maintain a ledger keyed by **business event ID** rather than deduplicating by message ID.

~~~sql
CREATE TABLE applied_business_event (
    event_id      VARCHAR(128) PRIMARY KEY,
    payload_hash  CHAR(64) NOT NULL,
    applied_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

When a worker processes an event:

1. Determine the unique `event_id` from the business source.
2. Check or attempt to insert `event_id` into the ledger in a safe transaction.
3. If the event already exists, verify `payload_hash` matches; if different, treat as conflict.
4. If absent, execute business updates/inserts in the **same transaction** as the ledger insert.
5. Commit both together or roll back both.

### Why `SELECT` followed by `INSERT` is not enough

Two workers can both see no row and both try to insert. Use a **unique constraint** and transactional conflict handling instead of unlocked read-before-write checks.

### For external APIs

If a worker triggers payments/emails/HTTP calls, an internal DB ledger **does not atomically commit** with the external service. You may need API-supported idempotency keys, a transactional outbox, an inbox, bounded retries, and reconciliation jobs.

Chunk correlation IDs remain valuable in logs, while side effects must be guarded at the business layer.

## 21. Logging and tracing: correlation must cross process boundaries

A log line reading only `worker processed chunk` is nearly impossible to debug across thousands of worker messages. You must link **manager → broker → worker → reply**.

Example key-value log pattern:

~~~text
service=batch-manager
jobExecutionId=901
managerStepExecutionId=945
chunkCorrelationId=job-901:step-945:chunk-42
batchLogicalCorrelationId=job-901:step-945:chunk-42
messageDirection=OUTBOUND_REQUEST
worker=unassigned
status=SENT
~~~

When the worker receives it:

~~~text
service=batch-worker
batchLogicalCorrelationId=job-901:step-945:chunk-42
messageDirection=INBOUND_REQUEST
worker=worker-jvm-3
chunkStatus=PROCESSING
elapsedMs=154
~~~

When the manager receives the reply:

~~~text
service=batch-manager
batchLogicalCorrelationId=job-901:step-945:chunk-42
messageDirection=INBOUND_REPLY
worker=worker-jvm-3
status=COMPLETED
elapsedMs=297
~~~

Illustrative data. If `traceparent`/tracing context propagates over messaging, spans link under the same trace. Still, trace/span IDs must not replace business keys or idempotency keys.

### Cardinality and security

- Correlation IDs typically have huge cardinality. **Never** put individual IDs as Prometheus histogram/counter labels.
- Put correlation IDs in **structured logs or distributed traces** with appropriate retention and sampling.
- Never place account numbers, emails, tokens, passwords, or raw sensitive data inside correlation headers.
- Bound header length and character set, especially across multiple brokers/middleware.
- Every service must enforce message authentication/authorization; a correlation ID is **not a trust credential**.

## 22. Metrics to track as chunks and workers scale

Correlation aids detailed debugging, whereas aggregated metrics must avoid excessive cardinality.

| Metric | Meaning |
| --- | --- |
| `requests_sent_total` | Requests emitted |
| `replies_received_total` | Replies received, including duplicates if defined that way |
| `replies_matched_total` | Replies successfully matched to active requests |
| `orphan_replies_total` | Replies with no matching active request |
| `duplicate_replies_total` | Duplicate replies for already-completed work |
| `request_timeout_total` | Requests exceeding wait timeout |
| `inflight_requests` | Requests without a resolved outcome |
| `request_to_reply_latency` | Time from send to reply |
| `broker_queue_age` | Time messages wait in queue |
| `worker_processing_latency` | Worker processing time |
| `business_dedupe_total` | Duplicate side effects prevented by idempotency |
| `reconciliation_failures_total` | Data reconciliation mismatches |

**Define exact semantics.** `replies_received_total` can exceed `requests_sent_total` due to duplicates or measurement windows; never infer the job gained extra work. Final validation still depends on `readCount`, `writeCount`, rollback/skip counts, DB metrics, and data correctness.

### Simple capacity formula

If the manager emits 5,000 requests/s while workers finish 4,000 requests/s, backlog grows by roughly 1,000 requests/s in a system with an intermediate queue at steady rates. Adding correlation fields does not speed up processing; it lets you **see** where work is sitting.

As in-flight counts climb, cap concurrency, broker capacity, connection pools, and timeouts—never generate unbounded requests merely because the manager reads fast.

## 23. Header mapper bugs: correlation vanishes across the broker

One of the hardest production issues to spot is a header present in the manager's internal message that disappears before reaching the worker after crossing a broker.

Example:

~~~text
Manager Spring Message:
    batchLogicalCorrelationId = C42

Outbound mapper:
    only copies certain allowlisted headers

Broker message:
    lacks batchLogicalCorrelationId

Worker:
    correlation missing
~~~

Possible causes include:

- Header mapper does not allowlist custom headers.
- Message converter does not support the value's data type.
- Producer and consumer configurations use different header names.
- Gateway replaces or strips certain protocol headers for request–reply.
- Payload transformer constructs a fresh message without copying required metadata.
- Multi-protocol bridges alter encoding from `String` to raw bytes.
- Header names get normalized by broker/mapper rules.
- A retried message is newly built and forgets to reattach application headers.

### Remediation steps

1. Define an explicit **header contract** per transport.
2. Use simple value types and supported encodings.
3. Verify outbound → broker → inbound with integration tests.
4. Avoid shipping **non-serializable internal** headers over the wire.
5. Log missing headers at boundaries rather than silently minting a new correlation ID and treating an old request as new.
6. Keep framework-managed correlation separate from custom audit correlation.

## 24. Java example: matching replies via application correlation in tests

The snippet below illustrates an **application-built reply**, without interfering with Spring Batch Integration's internal responses. It shows how to preserve application correlation when constructing a reply message.

~~~java
import org.springframework.messaging.Message;
import org.springframework.messaging.support.MessageBuilder;

public final class ReplyFactory {

    public static Message<String> reply(
            Message<?> request,
            String result) {

        Object correlationId = request.getHeaders().get(
                BatchCorrelationHeaders.LOGICAL_CORRELATION_ID);

        if (!(correlationId instanceof String id)
                || id.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing application correlation header");
        }

        return MessageBuilder.withPayload(result)
                .setHeader(
                    BatchCorrelationHeaders.LOGICAL_CORRELATION_ID,
                    id)
                .build();
    }
}
~~~

**Do not substitute this for the framework's remote chunking reply handler.** When the framework handles request/reply, keep its response contract intact and only attach instrumentation/headers via supported mechanisms. The code above is an application-level request–reply example demonstrating header propagation.

### Test with two out-of-order replies

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.messaging.Message;
import org.springframework.messaging.support.MessageBuilder;

class ReplyFactoryTest {

    @Test
    void repliesPreserveTheirOwnCorrelation() {
        Message<String> requestA =
                MessageBuilder.withPayload("chunk-A")
                        .setHeader(
                            BatchCorrelationHeaders.LOGICAL_CORRELATION_ID,
                            "request-A")
                        .build();

        Message<String> requestB =
                MessageBuilder.withPayload("chunk-B")
                        .setHeader(
                            BatchCorrelationHeaders.LOGICAL_CORRELATION_ID,
                            "request-B")
                        .build();

        Message<String> replyB = ReplyFactory.reply(
                requestB, "result-B");
        Message<String> replyA = ReplyFactory.reply(
                requestA, "result-A");

        // Reply B arriving before Reply A is still identified properly.
        assertEquals(
                "request-B",
                replyB.getHeaders().get(
                    BatchCorrelationHeaders.LOGICAL_CORRELATION_ID));
        assertEquals(
                "request-A",
                replyA.getHeaders().get(
                    BatchCorrelationHeaders.LOGICAL_CORRELATION_ID));
    }
}
~~~

This JUnit 5 test verifies **in-memory application header preservation**. It does **not** test brokers, gateway protocols, or transactional side effects. Real integration tests are needed to prove message converters and adapters behave properly.

## 25. Testing request/reply across real middleware

A worthwhile test plan covers these groups:

### 25.1. Round-trip header mapping

- Manager sends a request carrying application header `C42`.
- Verify the broker stores the expected property/header.
- Worker receives the request and reads `C42` with the right type/encoding.
- Worker sends a reply and manager reads correlation back per contract.
- Verify `replyChannel`/broker reply destination used by the gateway is not overwritten improperly.

### 25.2. Concurrency and out-of-order replies

- Send at least 100 requests with distinct correlations.
- Use two or more workers with randomized delays.
- Verify every response matches its exact request.
- Do not group replies solely by `jobName` or `stepName`.
- Never infer commit order from reply arrival order.

### 25.3. Failures and redelivery

| Scenario | Expected outcome |
| --- | --- |
| Worker dies before commit | Uncommitted work re-runs safely |
| Worker dies after commit before reply | Correlation stays accurate and side effects do not double |
| Reply B arrives before A | B matches B, A matches A |
| Duplicate reply A | Does not mark another work item completed |
| Request timeout | Late reply is never matched onto a different request |
| Retry builds a new message | Application correlation and business deduplication still hold |
| Job restart | Old requests do not corrupt the new execution; output is idempotent |
| Custom header stripped | Missing header is detected, never silently treated as valid |
| Manager/worker version skew | Converters and protocol stay compatible or fail loudly |
| Broker queue backlog grows | In-flight limits and appropriate metrics respond |

### 25.4. Business reconciliation

Do not check reply counts alone. Using the same dataset and business cutoff:

1. Compare valid business key counts at source vs. destination.
2. Check for duplicate or missing records.
3. Verify checksums or output values by business key.
4. Inject retries/crashes and compare outcomes against a clean run.
5. Check `StepExecution`/`JobExecution` metadata and terminal statuses.
6. Verify non-transactional side effects (HTTP/API) via idempotency or ledgers.

## 26. Real-world scenario: 20 million transactions, 16 workers

An enterprise runs a nightly job normalizing **20,000,000 transactions**. The manager reads source data and sends 500-item chunks to worker JVMs; processors call a rule service and writers upsert into the target DB.

Ideal chunk count with no filtering/skipping and full 500-item chunks:

\[
N_{\mathrm{chunks}}=
\frac{20,000,000}{500}=40,000
\]

Suppose the manager can have hundreds of requests in flight. It must match **40,000 logical outcomes** to their exact requests, even as workers finish out of order.

### Identifier design

Suppose the manager is at:

~~~text
jobExecutionId=901
managerStepExecutionId=945
businessRunKey=2026-11-25-normalization
~~~

An illustrative request:

~~~json
{
  "applicationHeaders": {
    "batchLogicalCorrelationId":
      "job-901:step-945:chunk-42",
    "batchRunKey":
      "2026-11-25-normalization",
    "batchManagerStepExecutionId": 945,
    "batchAttempt": 0
  },
  "description": "Illustrative example, not Spring Batch's wire protocol"
}
~~~

Manager/gateway still use correlation and payloads **per the actual Spring Batch Integration protocol**; the custom headers above support logging/auditing when adapters permit them.

### Simulated incident

1. Worker 5 processes chunk 42 and commits successfully.
2. Reply 42 is lost due to a broker disconnect.
3. Worker 8 finishes chunk 43 earlier; reply 43 reaches the manager.
4. Manager must never treat reply 43 as reply 42.
5. After timeout, chunk 42's metadata is checked and retried/redelivered if policy requires.
6. Writer uses business transaction IDs and proper unique/upsert semantics to avoid duplicate writes.
7. Application correlation `C42` ties logs across attempts; attempt indicates retry count, not the business transaction key.

### Hypothetical benchmark

| Workers | Output throughput | p95 request–reply latency | Orphan/late replies | Observation |
| ---: | ---: | ---: | ---: | --- |
| 1 | 3,000 items/s | 300 ms | Low | Baseline |
| 4 | 9,000 items/s | 430 ms | Low | Beneficial |
| 8 | 13,500 items/s | 650 ms | Medium | Approaching DB ceiling |
| 16 | 14,100 items/s | 1,600 ms | High | Rising contention/queuing |
| 24 | 13,800 items/s | 2,400 ms | High | Adding workers backfires |

All figures in the table are **hypothetical**. Orphan/late replies may reflect overly short timeouts, network/broker delays, slow workers, or gateway settings; root cause cannot be deduced from a single metric column alone.

At 16 workers, latency jumps while throughput barely improves over 8 workers. Correlation/tracing helps distinguish waiting on the broker from waiting on workers/DB, yet **does not increase throughput by itself**.

### Architectural decision

If the processor is the bottleneck and DB headroom remains, adding workers may help. If the manager reader or target DB is already saturated, optimize source/target or revisit the architecture. When business data splits into independent partitions, remote partitioning can reduce the need for the manager to push every item through the broker.

**Key point:** never choose a worker count based on replies/s if business outputs contain duplicates or errors after restarts.

## 27. Common misconceptions

| Claim | Accurate understanding |
| --- | --- |
| “`correlationId` is the same as `messageId`.” | Message ID identifies the envelope; correlation links a conversation/group. |
| “All chunks in the same job can share one `correlationId`.” | If the protocol needs per-request matching, sharing one ID causes reply mix-ups; group IDs serve a different purpose. |
| “`JobExecutionId` is the business deduplication key.” | Restarts get a new `JobExecution`; deduplication should use a proper business event/work identity. |
| “`sequenceNumber` dictates DB commit order.” | No. It primarily denotes logical position; workers can finish out of order. |
| “Kafka key is the correlation ID.” | Keys route partitions; they do not link requests and replies automatically. |
| “RabbitMQ reply-to and correlation ID are the same thing.” | Reply-to routes the reply; correlation ID identifies the conversation. |
| “Gateways always ship every header through the broker.” | Header mappers/converters can filter headers or alter their types. |
| “Having valid correlation makes duplicate writes impossible.” | Correlation does not replace idempotency/transactions. |
| “Receiving all replies guarantees all side effects succeeded.” | Check status and reconcile business data. |
| “A late reply can match the most recent request.” | Replies must match by ID/protocol, never by arrival timestamp. |
| “A manager timeout stopped the worker.” | The worker may still be running or may already have committed. |
| “Trace IDs can serve as business keys.” | Tracing has a different lifecycle from business identity. |
| “Just copy all Spring headers onto the wire.” | Some internal headers are non-serializable or owned by gateways. |
| “Aggregation group ID should equal each chunk's request ID.” | Two correlation levels have distinct scopes. |
| “Logging every `correlationId` as a metric label is helpful.” | Cardinality explodes; keep granular IDs in logs/traces. |

## 28. Correlation header design checklist

- [ ] Clearly identified whether correlation is for **request–reply** or an **aggregator group**.
- [ ] Know which component owns `correlationId`, `replyChannel`, `sequenceNumber`, and `sequenceSize`.
- [ ] Do not overwrite protocol headers managed by Spring Batch Integration/gateways.
- [ ] Application correlation IDs have a sufficiently unique namespace per run/step/chunk as needed.
- [ ] Do not use timestamps or a single `JobExecutionId` as the ID for every request.
- [ ] Have a separate business idempotency key for handling retries/restarts.
- [ ] Header values are simple, bounded, and contain no sensitive data.
- [ ] Header mappers verified end-to-end across transport with integration tests.
- [ ] Correlation IDs preserved/accessible across manager, worker, and reply boundaries.
- [ ] Out-of-order replies still match their exact requests.
- [ ] Duplicate/late/orphan replies have clear policies and metrics.
- [ ] Timeouts are never assumed to mean workers definitely stopped.
- [ ] Restarts do not route old messages into new executions.
- [ ] If using an aggregator, group keys isolate executions and group state has TTL/recovery.
- [ ] In-flight requests, timeouts/retries, and backpressure are bounded.
- [ ] Structured logs include correlation, `StepExecution`, worker, and attempt.
- [ ] Dynamic `correlationId`s are not exposed as high-cardinality metric labels.
- [ ] Tested worker crash after commit, lost reply, redelivery, duplicates, and broker reconnect.
- [ ] Business key/side-effect reconciliation runs after failures.
- [ ] Scale workers only after throughput, correctness, and operability are verified.

## 29. Self-check questions

**1. Why should `correlationId` and `MessageHeaders.ID` not be treated as the same thing?**

Because message ID is typically an envelope identity; a request can be rebuilt/resent in a new envelope. Correlation defines the relationship between a request, reply, or group and needs a stable contract for that purpose.

**2. If the manager sends chunk A then B, and reply B arrives first, what must happen?**

Reply B must match request B; A remains outstanding until its result arrives or timeout/reconciliation resolves it. Never assign replies by arrival order.

**3. A job has 10,000 chunks; should the same `jobExecutionId` be used as the correlation ID for every chunk?**

No, if per-chunk request/reply matching is needed. `jobExecutionId` can be part of a namespace, paired with a distinct step/chunk request identity.

**4. What do `sequenceNumber` and `sequenceSize` mean?**

They can describe position and size within a group for splitters/aggregators to manage. They do not guarantee workers commit in sequence.

**5. Why does a Kafka key not replace a correlation header?**

Kafka keys primarily handle partition routing. Request–reply needs an ID pairing responses to requests along with an appropriate reply topic/protocol.

**6. After a worker commits successfully but loses its reply, can correlation ID alone prevent duplicate writes?**

No. You need idempotent writers, unique constraints/ledgers, or API idempotency plus execution status checks.

**7. Why might an application header disappear between manager and worker?**

Header mappers/converters may filter it, alter its type, or fail to serialize it; round-trip tests with a real broker are required.

**8. If the gateway manages `correlationId` itself, what should the app do to get an ID for log tracing?**

Use a separate custom header such as `batchLogicalCorrelationId` and confirm adapters propagate it. Do not overwrite protocol correlation without understanding the protocol.

**9. When a job restarts as a new `JobExecution`, can old correlation IDs serve as idempotency keys?**

Not by default. The same data can be reprocessed in a different execution; idempotency must rely on a stable, durably persisted business operation identity.

**10. Does an aggregator receiving all expected replies guarantee the data is accurate?**

No. You still must inspect response statuses, transactions, retries/skips, business keys, and non-DB side effects.

**11. Why not expose each correlation ID as a metric label?**

Because cardinality can match the total message/chunk count, causing massive label explosion. Keep detailed IDs in logs/traces and use aggregated metrics for latency and counters.

**12. In remote partitioning, how does `StepExecutionId`'s role differ from remote chunking?**

Remote partitioning workers typically retrieve and execute a pre-created `StepExecution` from the manager; remote chunking ships chunks read by the manager. Thus, do not assume every chunk has a partitioned worker `StepExecution`.

---

**Takeaway:** **Correlation headers are a message-linking mechanism**, not an exactly-once or ordering guarantee. In Spring Batch Integration, distinguish gateway/request–reply correlation from splitter/aggregator groups, and separate both from `JobExecution`, `StepExecution`, message IDs, trace IDs, and idempotency keys. Good design leaves protocol headers with their owners, propagates application headers consistently across middleware, handles out-of-order/late replies, and protects data with transactions, checkpoints, idempotency, and post-restart reconciliation. The goal is **scaling workers without mis-matching work or corrupting data**.
