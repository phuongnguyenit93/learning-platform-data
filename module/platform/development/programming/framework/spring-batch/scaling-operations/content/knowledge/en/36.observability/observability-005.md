# Correlation ID in Distributed Flows

When a Spring Batch manager sends thousands of requests over RabbitMQ, Kafka, or JMS to multiple worker JVMs, responses rarely come back in the exact order sent. A fast worker may reply before an earlier-dispatched worker; the broker may redeliver a message after a lost ACK; the manager may restart while an old reply is still sitting in a queue. Relying on **the response's list position** to match a request, or using an overly ambiguous correlation ID like `chunk-17`, easily causes the manager to mark the wrong chunk, wait forever for a result that already arrived, or record success for a **different `JobExecution`**.

**Correlation ID in distributed flows** is an identifier used to **bind a reply/event to the exact logical request or unit of work** across an asynchronous boundary. By itself it does not guarantee exactly-once delivery, it is not a distributed lock, and it does not confirm a business transaction committed. Its real value appears when placed inside a **complete protocol**: sufficiently scoped identity, durable pending state when needed, duplicate/stale/timeout rules, business output reconciliation, and Spring Batch outcomes.

This lesson belongs to the **Observability** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module targets scaling Spring Batch for large-data workloads using multi-threaded steps, parallel steps, partitioning, and distributed processing; measuring bottlenecks, preserving thread safety, handling retry/restart, and operating jobs according to real resources. This lesson focuses on **correlation and observability of distributed flows** in **remote chunking, remote partitioning, Spring Integration, and messaging middleware**, distinguishing accurate coordination from merely printing an ID in logs.

> **Core takeaway:** **Correlation ID answers “which request does this reply belong to?”**, not “was the business effect applied exactly once?”. Those two questions require two distinct mechanisms that must still reconcile with each other.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `correlationId` from `traceId`, `messageId`, `requestId`, `JobInstanceId`, `JobExecutionId`, `StepExecutionId`, `partitionName`, `chunkSequence`, and `businessOperationId`.
2. Identify the **unit to correlate** in remote chunking and remote partitioning, and how they differ from local partitioning.
3. Design a properly namespaced key to separate jobs, executions, steps, partitions, chunks, and data sources.
4. Propagate correlation metadata cleanly across Spring Messaging/Spring Integration, AMQP/RabbitMQ, JMS, and Kafka, including reply and error paths.
5. Build a manager-side pending registry; know when an in-memory map suffices and when a **durable request/reply ledger** is required.
6. Handle **out-of-order, duplicate, late, unknown, and conflicting replies** without corrupting outcomes.
7. Analyze crash windows between broker publish, DB commit, ACK, worker reply, manager correlation, and `JobRepository` updates.
8. Combine correlation with retry/redelivery/restart and **business idempotency/fencing**, avoiding conflating transport identity with logical operation identity.
9. Include correlation in structured logs, distributed trace spans, and metrics without creating high-cardinality tags or leaking data.
10. Write JUnit/SQL/broker integration tests and runbooks to investigate timeouts, missing replies, manager restarts, or two managers competing on a reply queue.

**Example context:** Job `dailySettlement` has `JobInstanceId=819` and `JobExecutionId=845`. The manager sends 400 `ChunkRequest`s, each containing 200 records, to three worker JVMs. Chunk 18 finishes before chunk 17; the worker handling chunk 19 commits the DB and crashes before sending a reply; a late reply from execution 844 still sitting in the broker gets delivered. The manager must match **only responses belonging to execution 845**, avoid duplicating effects when chunk 19 is retried, and never let reply 844 mark the current chunk successful.

## 2. Correlation in Asynchronous Systems

In synchronous method calls, the caller holds a stack frame waiting for that exact call to return. Over messaging, the manager **dispatches requests and moves on**; replies can return on different threads, queues, nodes, and times. You need a key linking each **outbound request** to its **inbound reply**.

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Request Queue
    participant A as Worker A
    participant B as Worker B
    participant R as Reply Queue
    M->>Q: Request R17 (chunk 17)
    M->>Q: Request R18 (chunk 18)
    Q->>A: R17
    Q->>B: R18
    B->>R: Reply R18
    R-->>M: Reply R18
    Note over M: Update pending R18, R17 still waiting
    A->>R: Reply R17
    R-->>M: Reply R17
    Note over M: Update pending R17
~~~

**Never assume:** broker FIFO delivery does not imply FIFO worker completion; one slower worker automatically reorders replies. Even when a transport preserves ordering **within a single partition/session under specific conditions**, multi-worker systems and retries still complete out of order.

## 3. Distinguishing Identifier Types

| Identifier | Scope / source | Role | Never use in place of |
| --- | --- | --- | --- |
| **Correlation ID** | Request/reply protocol | Matches a response to a logical request/pending slot | Business dedup key without an explicit contract |
| **Message ID** | Broker/provider or app | Identifies a single message envelope/delivery | Logical request durable across retries/republishes |
| **Request attempt ID** | App per publish/dispatch | Audits one send attempt | Logical request when attempt changes for the same work |
| **Trace ID** | Distributed tracing SDK | Links spans to diagnose latency | Request correlation or authorization |
| **Span ID** | Tracing span | Identifies a single operation | Chunk/partition identity |
| **JobInstance ID** | Spring Batch JobRepository | Identifies a job instance by identifying JobParameters | Execution attempt or work item |
| **JobExecution ID** | JobRepository | One run/restart of a JobInstance | Stable ID across restarts |
| **StepExecution ID** | JobRepository | One run of a step/worker partition | Business operation key |
| **Partition name** | `Partitioner`/step mapping | Stable logical partition within a snapshot | Cluster-wide uniqueness without namespace |
| **Chunk sequence** | Chunk protocol/step scope | Distinguishes chunk requests within one execution | Cluster-wide uniqueness |
| **Business operation ID** | Business domain | Prevents applying the same effect twice | Tracing or routing metadata |

**Why separate them:** a logical request may be re-sent under a **new message ID** while keeping the old idempotency key. Conversely, one trace may cover hundreds of chunks, so trace ID **cannot uniquely distinguish** a specific `ChunkResponse`.

## 4. Three Identity Layers to Keep Consistent

A resilient protocol needs:

1. **Logical work identity:** `batchKey`, `sourceVersion`, `partitionName`, or chunk key per business contract. Used to reconcile outputs across retries/restarts.
2. **Execution identity:** `jobExecutionId` and `stepExecutionId`; distinguishes old vs. new runs.
3. **Transport attempt identity:** message ID, request dispatch attempt, broker delivery tag/redelivery. Used to diagnose retries without replacing logical work keys.

Example:

~~~text
Logical work:
  batchKey=2026-11-26/settlement, chunkLogicalKey=chunk-17, source=v3

Execution A:
  jobExecutionId=845, stepExecutionId=880, request=R-845-880-17
  broker messageId=M1, deliveryAttempt=1

Transport retry of same logical request:
  jobExecutionId=845, stepExecutionId=880, request=R-845-880-17
  broker messageId=M2, deliveryAttempt=2

Restart execution B:
  jobExecutionId=846, stepExecutionId=901, request=R-846-901-17
  logical work must still be reconciled against data committed from A
~~~

**Never assume chunk-17 of a new `JobExecution` equals the old chunk-17** if the reader, snapshot, or partition mapping changed. When idempotency across restarts is required, design the logical operation ID from **immutable sources and business keys**, not merely framework counters.

## 5. Two Kinds of “Correlation ID” Commonly Confused

The term *correlation ID* is often used for two distinct concepts:

- **Application request/reply correlation:** e.g., the manager keeps `R-845-880-17` in a pending registry, and the reply carries the same key so the manager finds the right request.
- **Logging/observability correlation:** e.g., putting `correlationId` into MDC/logs to find all events tied to a request.

The two mechanisms can **share the same value** when scope and access boundaries are clearly chosen, but their reliability requirements differ. Logging may sample/drop events, whereas the manager **must never depend on a log exporter** to decide whether a reply is valid. Never let user-supplied header values control state without validation.

## 6. Correlation Is Not Exactly-Once

Classic scenario:

~~~text
1. Worker receives request R17.
2. Worker writes to business DB and COMMITS successfully.
3. Worker dies before reply is published / ACK is confirmed.
4. Broker redelivers R17 or manager retries.
5. Another worker reprocesses R17.
~~~

**Correlation ID** tells the manager the final reply belongs to `R17`; it **does not prevent the DB write in step 5**. To protect correctness, you need an **idempotent writer** keyed by logical business operation, a durable ledger, unique constraints + payload verification, or a transactional outbox depending on the effect. You can have **two processing attempts with one business effect**.

A `"SUCCESS"` `ChunkResponse` is also insufficient proof if the worker sent the response before the transaction actually committed or if the reply came from a stale request. The contract must separate **commit evidence**, **reply status**, **manager correlation decision**, and **Spring Batch `StepExecution` outcome**.

## 7. Remote Chunking: Correlation at the Chunk Level

In **remote chunking**, the manager typically runs `ItemReader` and constructs a `ChunkRequest` holding multiple items; workers process/write and return `ChunkResponse`. Identity must reflect the **chunk dispatched by the manager**, not just individual items.

~~~mermaid
flowchart LR
    M["Manager ItemReader / Chunker"] --> D["ChunkRequest + correlation"]
    D --> Q[("Request Broker")]
    Q --> W["Worker ChunkProcessor / Writer"]
    W --> B[("Business DB")]
    W --> R[("Reply Broker")]
    R --> C["Manager reply correlator"]
    C --> J[("JobRepository / outcome")]
~~~

Example application envelope:

~~~json
{
  "protocolVersion": 1,
  "kind": "CHUNK_REQUEST",
  "correlationId": "settlement/845/880/chunk/17",
  "jobExecutionId": 845,
  "stepExecutionId": 880,
  "chunkSequence": 17,
  "batchKey": "2026-11-26/settlement",
  "sourceVersion": "snapshot-v3",
  "logicalOperationKey": "settlement-v3/chunk-17",
  "attemptId": "dispatch-2"
}
~~~

This is an **illustrative application-defined protocol**, not a default Spring Batch JSON structure. Spring Batch versions may expose different sequence/job identifiers in message classes; verify the exact API and integration adapter in use instead of copying an imagined envelope into framework internals.

**Key point:** the manager may send C17, C18, C19 and receive C18 first. The registry must never update in `pending.removeFirst()` order. It must look up the exact request key/sequence **within the execution scope**.

## 8. Remote Partitioning: Correlation at the StepExecution Level

In **remote partitioning**, the manager splits work into partitions; workers receive `StepExecutionRequest` (or an equivalent message per Spring Batch Integration version/topology), run the worker step with the partition's `ExecutionContext`, and report/finalize outcomes via replies or the shared `JobRepository`.

~~~text
Manager JobExecution=845
  Partition name=partition0, worker StepExecution=884
  Partition name=partition1, worker StepExecution=885
  Partition name=partition2, worker StepExecution=886

Worker partition2 finishes before partition0.
Status/response of StepExecution=886 must never be
matched to the pending slot of StepExecution=884.
~~~

**Unlike remote chunking:** partitioning workers usually own their own readers and have a **`StepExecution`** with its own checkpoint/transactions. Manager correlation generally relies on **worker step execution identity and `JobRepository` results**, rather than assuming every partition maps to a single chunk sequence.

**Do not assume all remote partitioning deployments use the exact same reply queue.** Some flows consume explicit replies, while some handlers query repository/status directly; tests and telemetry must match the actual topology.

## 9. Local Partitioning and Parallel Steps Still Need Proper Context

A local `TaskExecutorPartitionHandler` runs workers on **threads within the same JVM**, so it does not necessarily require broker request/reply correlation. Still, for **observability and testing**, keep these identifiers clear:

- `JobExecutionId`, `managerStepExecutionId`, `workerStepExecutionId`.
- `partitionName`, range/source version.
- Thread name/worker identity as supplementary info, **not as a business key**.

Never use a `StepExecution`'s position in a collection or its completion timestamp to guess which partition finished. In parallel steps/flows, flow A can finish before B normally without error; dependency logic belongs in the job flow/barrier, not in a “first callback wins” listener trick.

## 10. Minimal State Machine for Request/Reply

A durable request lifecycle can be modeled as:

~~~mermaid
stateDiagram-v2
    [*] --> PREPARED
    PREPARED --> DISPATCHING: manager publish attempt
    DISPATCHING --> IN_FLIGHT: broker accepted / recoverable publish outcome
    IN_FLIGHT --> REPLIED: valid reply received
    IN_FLIGHT --> TIMED_OUT: deadline exceeded
    IN_FLIGHT --> FAILED: explicit failure outcome
    TIMED_OUT --> RECONCILING: check worker/DB/broker
    DISPATCHING --> RECONCILING: publish outcome unknown
    RECONCILING --> IN_FLIGHT: safe retry same logical work
    RECONCILING --> REPLIED: verified durable outcome
    REPLIED --> CORRELATED: manager CAS accepted
    CORRELATED --> [*]
    FAILED --> [*]
~~~

**This is an application state machine**, not built-in states of `ChunkRequest`. `REPLIED` and `CORRELATED` may merge into one transactional transition in real implementations. More important than enum names is **the contract of each transition**: source of evidence, update authority, and CAS conditions.

### States That Must Not Be Conflated Carelessly

- **DISPATCHED**: did code call send, or did the broker confirm? Define the milestone explicitly.
- **IN_FLIGHT**: request was published, manager lacks an outcome yet; worker may already have committed.
- **TIMED_OUT**: reply did not arrive before deadline; **does not prove the worker failed**.
- **FAILED**: genuinely failed outcome per policy, not merely “trace missing.”
- **CORRELATED**: reply matched request; does not guarantee the entire job/batch is finished or published.

## 11. Designing Clearly Namespaced Correlation Keys

An ID like `chunk-17` is only unique within one specific step, not across `JobExecution`s, tenants, or worker pools. A well-structured key:

~~~text
namespace / jobExecutionId / stepExecutionId / kind / sequence
tenant-a/settlement / 845 / 880 / CHUNK / 17
~~~

In production, you can store an **opaque request UUID** as the primary key and store the fields above as immutable metadata columns. Both styles are functionally equivalent if **uniqueness/validation is enforced in the state store**:

| ID style | Pros | Risks / caveats |
| --- | --- | --- |
| Human-readable composite key | Fast debugging and `JobRepository` cross-checks | Exposes internal metadata; separator/escaping; length limits |
| Opaque UUID/ULID | Independent of business field formats | Must query durable ledger to inspect request context |
| Per-step sequence | Cheap and tracing-friendly | Collides across `JobExecution`s/`StepExecution`s |
| Broker-generated message ID | Convenient at transport level | Can change on retry/republish; provider-specific |
| Business key | Durable across restarts | One operation may need multiple request attempts; not always a pending slot |

**Recommendation:** keep two independent columns `request_id` and `logical_operation_key`. `request_id` tracks **one pending request inside one execution**, while `logical_operation_key` supports **business reconciliation/dedup across retries/restarts**. If a logical request is re-sent within the same execution, keep `request_id` and issue a new `dispatch_attempt_id` for auditing.

## 12. Java 17 Request and Reply Envelope Pattern

~~~java
record WorkIdentity(
        String namespace,
        long jobExecutionId,
        long stepExecutionId,
        String workKind,
        long sequenceNo) {

    WorkIdentity {
        Objects.requireNonNull(namespace);
        Objects.requireNonNull(workKind);
        if (namespace.isBlank() || workKind.isBlank()
                || jobExecutionId <= 0 || stepExecutionId <= 0
                || sequenceNo < 0) {
            throw new IllegalArgumentException("Invalid work identity");
        }
    }
}

record WorkerRequest(
        String requestId,
        WorkIdentity identity,
        String sourceVersion,
        String logicalOperationKey,
        String dispatchAttemptId,
        byte[] payload) {}

record WorkerReply(
        String requestId,
        WorkIdentity identity,
        String logicalOperationKey,
        String resultStatus,
        String resultHash,
        String workerAttemptId) {}
~~~

**These records are illustrative DTOs**, not Spring Batch's internal constructors. Note that on a Java `record` containing `byte[]`, default `equals` compares **array references**, not contents. In real systems, use an immutable bytes wrapper, a message codec, and explicit validation/hashing; **never rely directly on `record.equals` to verify payloads**.

Requirements:

1. `requestId` must be unique within the request registry and unguessable/unforgeable so unauthorized senders cannot alter state.
2. `identity` must match the **pending slot** created by the manager; never blindly trust peer-supplied headers.
3. `sourceVersion` and `logicalOperationKey` must be persisted durably before dispatch.
4. `dispatchAttemptId` may change on republish, while `requestId` for the same logical request attempt may stay constant per protocol.
5. `resultStatus` is merely the worker's claim; validate enums, payload integrity, and business outcomes before marking manager final success.

## 13. Put Correlation in the Payload or Header?

**Headers** let adapters/brokers/gateways route or inspect which request a message belongs to without parsing the payload. **Payloads** suit domain protocol validation and versioning. Many systems include **both**, provided they verify the two do not conflict.

~~~text
Spring Message Headers:
  correlationId = R-845-880-17
  requestId = R-845-880-17
  traceparent = ...      (observability only)

Payload:
  requestId = R-845-880-17
  jobExecutionId = 845
  stepExecutionId = 880
  sequence = 17
~~~

**Verification rule:** the inbound adapter maps headers; the worker validator verifies the header request ID **equals** the payload ID and matches authorization/source rules. On mismatch, reject/quarantine and audit; **never pick whichever value “looks more valid.”**

Never assume a `correlationId` message header survives every converter and adapter untouched. Test **wire-level** behavior per transport, not just `MessageHeaders` before sending.

## 14. Spring Messaging and Spring Integration: Header Attachment Example

An example at the internal messaging layer:

~~~java
import org.springframework.messaging.Message;
import org.springframework.messaging.support.MessageBuilder;
import org.springframework.integration.IntegrationMessageHeaderAccessor;

Message<WorkerRequest> toSpringMessage(WorkerRequest request) {
    return MessageBuilder.withPayload(request)
            .setHeader(
                IntegrationMessageHeaderAccessor.CORRELATION_ID,
                request.requestId())
            .setHeader("batch.requestId", request.requestId())
            .setHeader("batch.jobExecutionId",
                       request.identity().jobExecutionId())
            .setHeader("batch.stepExecutionId",
                       request.identity().stepExecutionId())
            .build();
}
~~~

**This is illustrative application code**; exact constant names and Spring Integration mappings must be verified on your target version. Spring Messaging's `MessageHeaders.ID` is a **per-message-object UUID** that typically changes whenever a new message is constructed; it is not a durable request ID across retries/restarts. `replyChannel` and `errorChannel` are routing headers/channels, **not correlation IDs**.

When sending messages across a broker:

- The Spring Integration outbound adapter must map custom `batch.*` and correlation headers per provider.
- Converters/serializers must preserve the payload's request identity.
- The worker reply builder must **copy the original logical request ID**, never substituting the new reply message's ID as the request ID.
- The manager inbound reply flow must validate `requestId`/execution identity **before** mutating pending state.

**Never blindly copy all headers**: `replyChannel` may be an unserializable in-JVM channel object; tracing baggage may hold sensitive data; brokers enforce header name, type, and size limits.

## 15. RabbitMQ/AMQP: correlationId and replyTo

In AMQP, message properties can carry `correlationId` and `replyTo` alongside custom headers. `correlationId` typically matches RPC requests/replies; `replyTo` specifies where to send responses. When Spring AMQP/Spring Integration converts messages, verify how these properties map into/out of Spring Message headers in your adapter/mapper.

~~~text
Request:
  routingKey = batch.chunk.requests
  AMQP correlationId = R-845-880-17
  AMQP replyTo = batch.chunk.replies.manager-A
  app headers: jobExecutionId=845, stepExecutionId=880

Reply:
  AMQP correlationId = R-845-880-17
  delivery route = batch.chunk.replies.manager-A
  payload: requestId=R-845-880-17, outcome=...
~~~

**Never assume RabbitMQ populates `correlationId` automatically** on every message. Producer/protocol and adapter configuration govern it. **Direct Reply-to**, temporary reply queues, and shared reply queues each have distinct semantics and limits; test the exact topology.

Brokers can redeliver requests, workers can publish a reply twice, or a manager can consume a reply after losing its pending registry on restart. **The AMQP `correlationId` property alone does not guarantee exactly-once reply processing**.

## 16. JMS: JMSCorrelationID, JMSMessageID, and JMSReplyTo

In JMS:

- `JMSMessageID` is typically assigned by the provider per message; it is not guaranteed to remain stable on republish.
- `JMSCorrelationID` links replies back to requests per protocol; some RPC patterns copy the request `JMSMessageID` into the reply's `JMSCorrelationID`, **while others use an application-generated ID**.
- `JMSReplyTo` specifies the reply destination.

Never mix both conventions in the same flow: if the manager expects `response.JMSCorrelationID` to equal `request.JMSMessageID` while the worker sends `request.applicationRequestId`, the manager will time out even though the worker committed.

**Mapping test must verify:** which ID the manager registers before sending, which ID the worker sees on the provider-delivered message, and which ID the worker writes onto the reply. Because a request `JMSMessageID` is unknown before publish, a manager-side pending registry must handle post-send provider ID assignment carefully; an **application-generated `requestId`** is often simpler when designed intentionally.

## 17. Kafka: Record Headers and Reply Topics

Kafka records lack built-in RPC reply-to/correlation properties like some AMQP/JMS patterns. Applications can define:

~~~text
Request topic: batch.chunk.requests
  key = partition/batch routing key
  headers["batch.requestId"] = UTF-8 bytes of R-845-880-17
  payload = WorkerRequest(...)

Reply topic: batch.chunk.replies
  key = manager/response routing key
  headers["batch.requestId"] = same requestId
  payload = WorkerReply(...)
~~~

**Key distinction:** Kafka provides **offsets and ordering per topic-partition** under producer/consumer settings; an offset is not a request correlation ID. Across multiple partitions/consumers, processing completions and replies still arrive out of request order.

Header values are raw byte arrays. Custom encoders/decoders must agree on character encoding, size limits, and schema versions. Consumer group rebalances and broker retention mean pending replies can be re-read; the manager must **deduplicate by request ID and execution identity**, not by a single receive offset.

## 18. Crossing Multiple Transports

A system might follow `HTTP → Kafka → Worker → AMQP reply → Manager`. If one adapter passes `correlationId` as a JMS property, HTTP uses `x-request-id`, and Kafka uses `batch.requestId`, define a **mapping contract** at every boundary:

| Boundary | Name / representation | Validation |
| --- | --- | --- |
| HTTP ingress | `X-Batch-Request-Id` or body field | Validate length, namespace, auth, provenance |
| Spring Message | `correlationId` and `batch.requestId` | Header and payload agree |
| AMQP request/reply | Basic properties `correlationId` | Header mapper preserves exact value |
| JMS request/reply | `JMSCorrelationID` | Do not switch conventions between sender/receiver |
| Kafka record | UTF-8 bytes in application header | Consistent serializer/mapping |
| Business DB | `logical_operation_key` | Unique constraint + payload verification |
| Trace/log | Correlation attribute/log context | Never used for commit decisions |

**Failure points:** converters dropping headers, adapters allowlisting only specific headers, invalid JMS property names per provider, Kafka encoding mismatches, or a worker building a new reply using `MessageHeaders.ID` instead of the original request ID. Integration tests must inspect **messages on the broker**.

## 19. In-JVM Pending Registry: When Is It Enough?

A test or demo might keep:

~~~java
record RequestKey(String namespace,
                  long jobExecutionId,
                  long stepExecutionId,
                  long sequenceNo) {}

record PendingRequest(String requestId, RequestKey key) {}

final class InMemoryPendingRegistry {
    private final ConcurrentMap<String, PendingRequest> pending =
            new ConcurrentHashMap<>();

    void register(PendingRequest request) {
        PendingRequest previous = pending.putIfAbsent(
                request.requestId(), request);
        if (previous != null && !previous.equals(request)) {
            throw new IllegalStateException(
                    "Duplicate requestId with different identity");
        }
    }

    PendingRequest lookup(String requestId) {
        return pending.get(requestId);
    }
}
~~~

`ConcurrentHashMap` prevents data races among **handler threads inside one JVM**, yet it does not provide:

- Durable pending state across manager restarts.
- Distributed coordination between two manager nodes.
- Shared transactions with broker publishing or the business DB.
- Guarantee that a reply is accepted only once if state updates lack CAS.

When the manager process dies, the in-memory map vanishes while workers may still commit and reply. **For critical workloads and remote messaging**, use a durable ledger or framework-provided recoverable state verified for your needs.

## 20. Durable Pending Ledger in PostgreSQL

Illustrative schema:

~~~sql
CREATE TABLE batch_request_ledger (
    request_id          VARCHAR(180) PRIMARY KEY,
    namespace           VARCHAR(120) NOT NULL,
    job_instance_id     BIGINT NOT NULL,
    job_execution_id    BIGINT NOT NULL,
    step_execution_id   BIGINT NOT NULL,
    work_kind           VARCHAR(20) NOT NULL
                        CHECK (work_kind IN ('CHUNK','PARTITION')),
    work_sequence       BIGINT NOT NULL,
    logical_operation_key VARCHAR(220) NOT NULL,
    source_version      VARCHAR(160) NOT NULL,
    state               VARCHAR(24) NOT NULL
                        CHECK (state IN (
                            'PREPARED','DISPATCHING','IN_FLIGHT',
                            'TIMED_OUT','RECONCILING','CORRELATED',
                            'FAILED','QUARANTINED')),
    expected_result_hash VARCHAR(128),
    correlated_result_hash VARCHAR(128),
    owner_epoch         BIGINT NOT NULL DEFAULT 0,
    attempt_count       INTEGER NOT NULL DEFAULT 0,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    deadline_at         TIMESTAMPTZ,
    completed_at        TIMESTAMPTZ,
    UNIQUE (namespace, job_execution_id, step_execution_id,
            work_kind, work_sequence)
);

CREATE INDEX idx_batch_request_pending
    ON batch_request_ledger(state, deadline_at);
~~~

**Note that this is an application schema**, not tables created by Spring Batch. `logical_operation_key` may repeat across `JobExecution`s due to restarts: manage it via a dedicated **business operation ledger** and dedup policy rather than placing a unique constraint here if valid restarts need new requests. To audit multiple attempts, create a `batch_request_attempt` table instead of overwriting history when incrementing `attempt_count`.

### Which Source of Truth Wins?

`JobRepository` owns `JobExecution`/`StepExecution` state and checkpoints; `batch_request_ledger` owns the **pending/correlation protocol**; the business DB/ledger confirms **committed effects**. Whenever all three are not updated in a single transaction, reconciliation is required. Never use a custom request table to “fake” a `COMPLETED` `StepExecution` when the framework has no matching outcome.

## 21. Durable Reply Inbox: Recording Abnormal Replies Too

Storing only accepted replies makes investigating duplicates and stale responses difficult. You can maintain an **inbox/audit table**:

~~~sql
CREATE TABLE batch_reply_inbox (
    reply_event_id     VARCHAR(180) PRIMARY KEY,
    request_id         VARCHAR(180) NOT NULL,
    job_execution_id   BIGINT NOT NULL,
    step_execution_id  BIGINT NOT NULL,
    payload_hash       VARCHAR(128),
    worker_attempt_id  VARCHAR(180),
    outcome            VARCHAR(24) NOT NULL,
    classification     VARCHAR(30) NOT NULL,
    received_at        TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_batch_reply_request
    ON batch_reply_inbox(request_id, received_at);
~~~

**A transport delivery may lack a globally unique event ID**, so the application must generate/maintain `reply_event_id` per protocol. If a broker redelivers the same message, event ID dedup may catch it; if a worker **republishes** the logically identical reply under a new message ID, you must still deduplicate the **outcome** by `request_id + execution identity + payload hash`, not just by the inbox primary key.

Illustrative `classification` values:

~~~text
ACCEPTED
DUPLICATE_IDENTICAL
CONFLICTING_DUPLICATE
STALE_EXECUTION
UNKNOWN_REQUEST
MALFORMED
RECONCILE_REQUIRED
~~~

If transport receives an invalid reply (bad schema/auth), never loop parsing it or dump raw sensitive payloads into the DB. Audits should store a reason code, validated request ID, and payload digest where appropriate.

## 22. Reply Acceptance Rules: Validate Before Changing State

A manager-side inbound handler should execute in order:

1. **Authenticate source/trust boundary** of the message; enforce namespace/tenant authorization if applicable.
2. Validate schema/`protocolVersion`, field lengths, and types; prevent malformed input from crashing parsers or DB queries.
3. Read `requestId` from both header and payload; verify they match when the protocol includes both.
4. Fetch the **matching pending row** by `requestId` from the durable registry.
5. Compare `jobExecutionId`, `stepExecutionId`, `workKind`, `workSequence`, `sourceVersion`, and `logicalOperationKey`.
6. Verify active execution/owner or classify as **stale/late** per restart policy.
7. Verify reply outcome and required **business evidence**; in particular, never treat a worker claiming `COMPLETED` as reconciled DB commit.
8. Use a **transaction/CAS** to record the accepted outcome exactly once.
9. Persist audit/inbox records in the same transaction where possible; across separate broker/DB resources, apply outbox/reconciliation.
10. Notify the manager `StepExecution`/`JobRepository` per contract only **after correlation is confirmed**.

If any step fails, classify and audit it. **Never call `Map.remove(requestId)` before validating the payload**, permanently losing the pending entry upon receiving an invalid reply.

## 23. Atomic Compare-and-Set for the CORRELATED Transition

Illustrative SQL for a verified request:

~~~sql
UPDATE batch_request_ledger
SET state = 'CORRELATED',
    correlated_result_hash = :verifiedHash,
    completed_at = CURRENT_TIMESTAMP
WHERE request_id = :requestId
  AND namespace = :namespace
  AND job_execution_id = :jobExecutionId
  AND step_execution_id = :stepExecutionId
  AND work_kind = :workKind
  AND work_sequence = :workSequence
  AND source_version = :sourceVersion
  AND state IN ('IN_FLIGHT','RECONCILING')
RETURNING request_id, completed_at;
~~~

**This is the post-validation transition step**, not the whole handler: `verifiedHash` must correspond to a verified reply/business effect; a **failed reply status** must not execute this SQL as a successful outcome. If `UPDATE` returns **0 rows**, it may be a duplicate reply, wrong execution, unresolved timeout, uncommitted publish, or conflict — **query the current state and classify**, rather than assuming 0 rows always means success.

### When Timeouts and Replies Race

~~~text
Thread A: timeout scanner attempts TIMED_OUT.
Thread B: inbound reply handler attempts CORRELATED.

If both use CAS UPDATE against the current state:
  Only one transition wins per state.
  The loser re-reads state and applies follow-up policy.
~~~

Timeout example:

~~~sql
UPDATE batch_request_ledger
SET state = 'TIMED_OUT'
WHERE request_id = :requestId
  AND state = 'IN_FLIGHT'
  AND deadline_at <= CURRENT_TIMESTAMP;
~~~

A reply arriving after a `TIMED_OUT` transition must not arbitrarily update `CORRELATED` from any state; it must transition through **`RECONCILING`**, checking commit evidence, execution liveness, and restart policy. **Timeout is not rollback.**

## 24. A `@Transactional` Handler to Classify Duplicates

The code below illustrates the concept; helper interfaces/DAOs must be implemented against your real schema and transaction manager:

~~~java
enum CorrelationDecision {
    ACCEPTED, DUPLICATE_IDENTICAL, STALE,
    UNKNOWN, CONFLICT, RECONCILE_REQUIRED
}

final class DurableReplyCorrelator {
    private final RequestLedgerDao ledger;
    private final BusinessOutcomeVerifier verifier;
    private final ReplyAuditDao audit;

    DurableReplyCorrelator(RequestLedgerDao ledger,
                           BusinessOutcomeVerifier verifier,
                           ReplyAuditDao audit) {
        this.ledger = ledger;
        this.verifier = verifier;
        this.audit = audit;
    }

    @Transactional
    public CorrelationDecision correlate(WorkerReply reply) {
        // lockForUpdate locks one pending request row in current transaction.
        RequestState row = ledger.lockForUpdate(reply.requestId());
        if (row == null) {
            audit.recordUnknown(reply);
            return CorrelationDecision.UNKNOWN;
        }
        if (!row.sameExecutionAndWork(reply)) {
            audit.recordStale(reply);
            return CorrelationDecision.STALE;
        }
        if (row.isCorrelated()) {
            boolean identical = row.acceptedHash()
                    .equals(reply.resultHash());
            audit.recordDuplicate(reply, identical);
            return identical
                    ? CorrelationDecision.DUPLICATE_IDENTICAL
                    : CorrelationDecision.CONFLICT;
        }
        if (!row.canReconcileNow()) {
            audit.recordReconcileRequired(reply);
            return CorrelationDecision.RECONCILE_REQUIRED;
        }
        if (!verifier.isBusinessOutcomeValid(reply)) {
            audit.recordReconcileRequired(reply);
            return CorrelationDecision.RECONCILE_REQUIRED;
        }
        ledger.markCorrelated(row, reply.resultHash());
        audit.recordAccepted(reply);
        return CorrelationDecision.ACCEPTED;
    }
}
~~~

**`RequestLedgerDao`, `BusinessOutcomeVerifier`, `ReplyAuditDao`, and `RequestState` are hypothetical application interfaces**, not built-in Spring Batch APIs. The example assumes the **same transactional datasource** for ledger/audit, `lockForUpdate` acquiring a real row lock, and a stable business verifier. Across separate non-DB resources, no single atomic transaction exists; use reconciliation/outbox instead. Production implementations must also validate headers/payloads, `sourceVersion`, worker authorization, and the **reply outcome enum** before invoking this method.

**Key point:** the code never calls `ledger.markCorrelated` before the outcome is verified. Persisting audits inside the same transaction can roll back if an exception occurs; poison-reply/quarantine handling needs an explicit policy to prevent infinite retry loops.

## 25. Publisher Outbox: Pending Request and Message Send Do Not Share a Transaction

If the manager runs `INSERT batch_request_ledger` and crashes before broker publish, the request gets stuck in `PREPARED`. If it publishes and crashes before updating to `IN_FLIGHT`, the message may **already be processed by a worker** while the ledger looks unsent.

The **transactional outbox** pattern:

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant DB as Request DB + Outbox
    participant P as Outbox Publisher
    participant Q as Broker
    participant W as Worker
    M->>DB: TX: INSERT pending request + outbox event
    DB-->>M: COMMIT
    P->>DB: Claim unsent outbox row
    P->>Q: Publish request (same requestId)
    Q-->>P: Publish outcome/confirm
    P->>DB: Mark published (idempotent)
    Q->>W: Deliver request
~~~

Because DB commit and broker publish do not share a distributed transaction by default, the publisher may **redeliver** after a successful publish if the confirm or DB update is lost. **Outbox turns “lost requests” into “possible duplicate sends backed by idempotency”** — it does not magically deliver exactly once.

### Conceptual SQL

~~~sql
CREATE TABLE batch_request_outbox (
    event_id           VARCHAR(180) PRIMARY KEY,
    request_id         VARCHAR(180) NOT NULL,
    payload_ref        VARCHAR(400) NOT NULL,
    state              VARCHAR(20) NOT NULL
                       CHECK (state IN ('READY','SENDING','SENT')),
    attempt_count      INTEGER NOT NULL DEFAULT 0,
    last_attempt_at    TIMESTAMPTZ,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Inside the same transaction where manager creates pending request:
INSERT INTO batch_request_ledger (...);
INSERT INTO batch_request_outbox (
    event_id, request_id, payload_ref, state)
VALUES (:eventId, :requestId, :payloadRef, 'READY');
~~~

`INSERT INTO batch_request_ledger (...)` is shorthand, not directly runnable SQL. In production, outbox claiming/leases, poison handling, publisher confirms, `sourceVersion` pinning, and retry limits must be explicitly designed.

## 26. Worker Inbox and Idempotent Business Effects

A worker may receive the **same `requestId`** twice. If the writer runs:

~~~sql
UPDATE account_balance
SET balance = balance + :delta
WHERE account_id = :accountId;
~~~

then redelivery can **credit the balance twice**. You need a stable **business idempotency key**, such as `(batchKey, sourceRecordId, businessRuleVersion)` or a producer-assigned `operationId` with domain semantics.

Example ledger:

~~~sql
CREATE TABLE applied_business_operation (
    operation_id   VARCHAR(220) PRIMARY KEY,
    payload_hash   VARCHAR(128) NOT NULL,
    applied_at     TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Within the **same DB transaction**:

1. `INSERT` `operation_id` with its payload hash under the unique constraint.
2. If newly inserted, apply the business update and commit in the same transaction.
3. On conflict, read and compare `payload_hash`; if identical, return “already applied” per protocol; if different, **fail/quarantine**.
4. Return a substantiated worker outcome only after the transaction is durable per setup.

**Never use `ON CONFLICT DO NOTHING` and treat every conflict as success**: the same operation ID with a different payload indicates corruption or ID reuse and must be caught.

### Relationship Between Request ID and Operation ID

~~~text
Attempt A:  request=R845-C17, businessOperation=settlement/record-9001
Attempt B:  request=R845-C17, businessOperation=settlement/record-9001
Restart C:  request=R846-C17, businessOperation=settlement/record-9001

Request ID may change across executions.
Business operation key stays stable for the same logical record/version.
~~~

**Never use a bare `chunkSequence` as the per-record operation ID**: a chunk holds multiple records, and partition/chunk boundaries can shift if configuration changes. Choose keys by the **logical effect allowed to apply once**, not by network packets.

## 27. Differences Between Retry, Redelivery, and Restart

| Mechanism | Initiated by | Can correlation identity change? | Business idempotency needed? |
| --- | --- | --- | --- |
| **Spring Batch retry** | Fault-tolerant chunk/step | Same StepExecution/request or item re-processed | Yes, for replayable side effects |
| **Broker redelivery** | Broker after NACK/ACK uncertainty | Transport attempt/message ID may change; logical request stays | **Yes** |
| **Manager republish** | Timeout/reconciliation/outbox | Dispatch attempt changes; request ID may stay per protocol | **Yes** |
| **Job restart** | `JobOperator`/launcher per policy | `JobExecution`/`StepExecution` IDs are usually new | **Yes**, stable key per logical data |
| **Business correction** | Intentional new batch/version | Logical work ID may be new | Correction rules differ from dedup |

**Never sum all four attempt types and report them as four successful business operations**. A single logical record can pass through the processor multiple times, cross the broker multiple times, and span two `JobExecution`s after a restart while still producing **one valid effect**.

## 28. Late Replies After Restart: Verify the Active Execution

~~~mermaid
sequenceDiagram
    participant M1 as Manager Execution 845
    participant A as Worker StepExecution 880
    participant M2 as Manager Execution 846
    participant B as Worker StepExecution 901
    M1->>A: R845-C17
    Note over A: Network pause / may still commit
    M2->>B: R846-C17
    B-->>M2: Reply R846-C17
    A-->>M2: Reply R845-C17 (late)
    Note over M2: Reject stale correlation, reconcile old effects
~~~

Manager execution 846 must **never** record `R845-C17`'s outcome into pending slot `R846-C17`. Yet rejecting the reply **does not automatically roll back** worker A's business DB commits. You need:

- Inspection of `JobRepository` state and the business ledger for the logical work.
- Fencing/quiescence if worker A can still write after worker B takes ownership.
- Idempotency keyed by source version/business key for replays.
- Auditing `stale_reply` without destroying evidence.
- Updating the active request's outcome only after verifying exact scope.

**A timeout never proves a worker is dead**. A GC pause or network partition can delay a reply by minutes. Never treat “deadline expired” as permission for two workers to apply non-idempotent effects concurrently.

## 29. Fencing Differs from Correlation

Correlation answers **who a reply belongs to**; fencing stops **an old worker from continuing to write after ownership changes**. The two mechanisms are independent:

~~~text
Owner epoch 7: Worker A receives partition P0.
Lease A expires, epoch bumps to 8 for Worker B.
A can still wake up and send an old reply.

Correlation rejecting A's reply does not mean
the business sink automatically rejects writes from A.
~~~

For strong protection, enforce **resource-side fencing** or serialize publishes/commits through a trusted coordinator:

- In a shared PostgreSQL DB, the chunk transaction can lock the owner/epoch row and validate it in-transaction before business writes.
- For external APIs or filesystems, a DB row lock does not directly fence the external resource; use conditional writes, versioned immutable outputs, a single publisher, or compensating protocols.
- Idempotency keys remain essential even with active fencing, since duplicate deliveries can occur under the **same owner**.

**Never embed `leaseEpoch` in a correlation ID and assume a stale worker cannot write**. An epoch only protects you if the write sink **verifies and rejects** stale tokens.

## 30. Two Managers Sharing One Reply Queue

When Manager A and Manager B act as **competing consumers** on the same reply queue:

~~~text
Manager A is waiting for R-A-17.
Worker publishes reply for R-A-17.
Broker delivers that reply to Manager B.
B has no pending R-A-17 -> UNKNOWN.
A keeps waiting -> TIMEOUT.
~~~

**Correlation can detect the bug**, but **cannot reroute replies by itself**. You need:

1. Per-manager/execution reply destinations or broker routing via `replyTo`, depending on topology.
2. If using a shared reply stream, design **ownership/partitioning** so the right manager reads the result, or process through a durable registry enabling cooperative correlation.
3. Durable pending lookups and a policy for unknown/late responses; never blindly ACK/drop a reply that might belong to another manager under competing consumers.
4. Handling for manager crash/restart and stale reply destinations.
5. Error flows/channels with audits and alerts for misrouted messages and missing correlations.

**In Kafka**, consumer group assignment and partition keys behave differently from RabbitMQ shared queues; choose and test actual routing. Never assume `replyTo` is always present or shares identical semantics across providers.

## 31. Correlation ID in Structured Logs and Distributed Tracing

**Correlation ID** serves **request/reply correctness**. **Trace ID** serves end-to-end operation path tracking. One request can have multiple delivery attempts/spans while keeping one pending key; at the same time, one trace can span multiple requests.

~~~json
{
  "event": "worker_reply_received",
  "service": "settlement-manager",
  "requestId": "R-845-880-17",
  "jobInstanceId": 819,
  "jobExecutionId": 845,
  "stepExecutionId": 880,
  "chunkSequence": 17,
  "workerAttemptId": "worker-b/attempt-2",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "outcome": "RECONCILE_REQUIRED",
  "reasonCode": "DB_COMMIT_UNKNOWN"
}
~~~

`traceId` should come from the **actual tracing context** managed by instrumentation, never fabricated from request ID. With RabbitMQ/JMS/Kafka, W3C `traceparent` typically carries the distributed trace; it is **not** the request correlation key. If `traceparent` is dropped by an adapter, the system can **lose trace linkage while still correlating replies properly**.

### Span Milestones to Include

~~~mermaid
flowchart LR
    A["manager.request.prepare"] --> B["broker.publish"]
    B --> C["worker.message.receive"]
    C --> D["worker.business.process"]
    D --> E["db.commit outcome"]
    E --> F["worker.reply.publish"]
    F --> G["manager.reply.receive"]
    G --> H["manager.reply.correlate"]
~~~

**Never attach a `COMMITTED` span inside `ItemWriter.write` before the transaction commits**. For Spring-managed DB transactions you can instrument `TransactionSynchronization.afterCommit`; still distinguish DB commit from broker ACK, `StepExecution` status, and `JobRepository` metadata.

## 32. Logging MDC Must Be Cleaned Up in Thread Pools

When workers use a `TaskExecutor` or message listener container, threads get reused for subsequent requests:

~~~java
void withCorrelationLogging(
        String requestId, Runnable work) {
    String previous = MDC.get("requestId");
    try {
        MDC.put("requestId", requestId);
        work.run();
    } finally {
        if (previous == null) {
            MDC.remove("requestId");
        } else {
            MDC.put("requestId", previous);
        }
    }
}
~~~

This example uses SLF4J `MDC`; add appropriate imports and log correlation policy. In systems with Micrometer Tracing/Context Propagation, prefer framework-managed scope propagation so you do not maintain **two independent context mechanisms**. Thread-local MDC **never crosses the network automatically**, and `MDC.put` on the manager thread **does not mean** a worker thread received the value.

### Cardinality Budget

**Putting `requestId` into logs/traces with governed retention and access controls** makes sense. Putting request IDs as **metric labels** for every `ChunkRequest`, however, can spawn millions of time series. Metrics should use bounded values like `batch.mode`, `worker.role`, `outcome`, `reasonCode`, and queue category.

## 33. Security: Correlation Does Not Prove Identity

An inbound reply carrying `correlationId=R845-C17` **does not prove** it came from an authorized worker. If an attacker or misbehaving service can craft an ID and reply `COMPLETED`, a manager performing mere string matching may accept a forged outcome.

**Combine these controls:**

1. Broker authentication/authorization, TLS/mTLS where appropriate; restrict which producers can publish to reply destinations.
2. Validate `tenant/namespace` and execution/work identity against the durable registry, never solely from untrusted payloads.
3. Bound length, charset, and cardinality of request IDs; never pass IDs directly into filesystem paths, SQL string concatenation, or metric tags.
4. Schema/version validation, checksums/content hashes, and business outcome verification.
5. Keep raw PII/credentials/full payloads out of correlation IDs, `baggage`, logs, and span attributes.
6. Never let upstream callers pick arbitrary `replyTo` destinations that enable exfiltration or cross-namespace reply routing.
7. Audit all `UNKNOWN, STALE, CONFLICT, MALFORMED` rejections; cap log volume and guard against log injection.
8. Distinguish legitimate replays of the same request ID from spoofed requests: correlation **does not** replace authorization, integrity, or replay protection.

**Never rely on an “unguessable” UUID as your sole security boundary**. A request ID is a coordination key, not an authentication token.

## 34. Metrics to Track by Logical Request vs. Attempt

| Metric | Meaning | Must not be equated with |
| --- | --- | --- |
| `batch_requests_prepared_total` | Logical requests created and persisted | Broker receipt |
| `batch_request_publish_attempts_total` | Publish invocations | New logical work |
| `batch_request_published_total` | Broker acknowledged publish per confirm semantics | Worker DB commit |
| `batch_requests_inflight` | Requests without a final outcome | Exact active worker count |
| `batch_reply_received_total` | Reply deliveries reaching manager | Unique accepted completions |
| `batch_reply_correlated_total` | Replies matching valid pending slots | Valid business DB without reconciliation |
| `batch_reply_duplicate_total` | Content-identical duplicates | Duplicate effects |
| `batch_reply_conflict_total` | Same request, different outcome/hash | Safe to ignore |
| `batch_reply_stale_total` | Replies from expired executions | Old worker stopped writing |
| `batch_reply_unknown_total` | No matching pending request found | Proof request never existed |
| `batch_request_timeout_total` | Deadlines exceeded | Worker rollback |
| `batch_request_recovery_lag_seconds` | Time to recover a request | Network latency alone |
| `batch_worker_business_committed_total` | Newly committed logical effects | Message ACK count |
| `batch_correlation_db_latency_seconds` | Is CAS/ledger DB congested? | Worker processing duration |

**Categorization:** transport attempts, logical requests, and logical business effects must be three separate counters. A request redelivered three times might yield `reply_received_total=2`, `publish_attempts_total=1`, and `business_committed_total=1`; that is not necessarily an error.

### Alerts Based on Operational Thresholds

- Oldest pending request age exceeds deadline for the job/workload class.
- `UNKNOWN/STALE/CONFLICT` replies spike after a deploy or restart.
- Manager receives replies while correlated counts stay persistently low; check routing and pending registry.
- Worker DB commits normally while reply publish failures spike.
- Reply inbox/backlog grows while manager reply consumers are unhealthy.
- Request timeouts rise together with broker queue age or DB lock waits.

Keep `STALE` and other metric classification labels consistent; never build reason labels from raw exception messages.

## 35. Unit Test: Out-of-Order Replies Never Miscorrelate

A hypothetical model for brokerless unit testing:

~~~java
record ReplyKey(long jobExecutionId,
                long stepExecutionId,
                long chunkSequence) {}

record ReplyEnvelope(
        ReplyKey key, String requestId,
        String status, String payloadHash) {}

final class ReplyRegistry {
    private final Set<ReplyKey> expected;
    private final ConcurrentMap<ReplyKey, ReplyEnvelope> received =
            new ConcurrentHashMap<>();

    ReplyRegistry(Set<ReplyKey> expected) {
        this.expected = Set.copyOf(expected);
    }

    void accept(ReplyEnvelope reply) {
        if (!expected.contains(reply.key())) {
            throw new IllegalArgumentException("Unknown or stale reply");
        }
        ReplyEnvelope prior =
                received.putIfAbsent(reply.key(), reply);
        if (prior != null && !prior.equals(reply)) {
            throw new IllegalStateException(
                    "Conflicting reply for same work identity");
        }
    }

    boolean allReceived() {
        return received.keySet().containsAll(expected);
    }

    int uniqueReplyCount() {
        return received.size();
    }
}
~~~

Test:

~~~java
@Test
void outOfOrderAndDuplicateRepliesRemainCorrelated() {
    ReplyKey c17 = new ReplyKey(845, 880, 17);
    ReplyKey c18 = new ReplyKey(845, 880, 18);
    ReplyRegistry registry = new ReplyRegistry(Set.of(c17, c18));

    ReplyEnvelope r17 =
            new ReplyEnvelope(c17, "R17", "COMPLETED", "hash17");
    ReplyEnvelope r18 =
            new ReplyEnvelope(c18, "R18", "COMPLETED", "hash18");

    registry.accept(r18); // Delivered first.
    assertFalse(registry.allReceived());
    registry.accept(r17);
    registry.accept(r18); // Identical duplicate.

    assertTrue(registry.allReceived());
    assertEquals(2, registry.uniqueReplyCount());
    assertThrows(IllegalStateException.class,
            () -> registry.accept(new ReplyEnvelope(
                    c18, "R18", "COMPLETED", "DIFFERENT")));
}
~~~

**Note:** `allReceived()` only means **one response was received per expected key**; it does not prove every response succeeded or business effects committed. `ReplyKey` here works only within an isolated test namespace; production requires `requestId/namespace/workKind/sourceVersion` and database transactions. An in-memory registry **never** replaces durable recovery.

## 36. Concurrency Test: Two Simultaneous Replies

A data race can accept the same request twice if code splits `if (notReceived)` and `markReceived` into two separate operations:

~~~text
Thread A: check pending=true
Thread B: check pending=true
Thread A: mark completed
Thread B: mark completed again
~~~

**Use CAS/unique constraints**, not local `synchronized` blocks to protect across two manager JVMs. For an in-memory unit test, force two inbound handlers to collide concurrently:

~~~java
@Test
void twoThreadsCannotCreateTwoLogicalCompletions() throws Exception {
    ReplyKey key = new ReplyKey(845, 880, 17);
    ReplyRegistry registry = new ReplyRegistry(Set.of(key));
    ReplyEnvelope reply = new ReplyEnvelope(
            key, "R17", "COMPLETED", "hash17");
    CountDownLatch start = new CountDownLatch(1);
    ExecutorService pool = Executors.newFixedThreadPool(2);

    try {
        Callable<Void> task = () -> {
            start.await();
            registry.accept(reply);
            return null;
        };
        Future<Void> one = pool.submit(task);
        Future<Void> two = pool.submit(task);
        start.countDown();
        one.get(10, TimeUnit.SECONDS);
        two.get(10, TimeUnit.SECONDS);
        assertEquals(1, registry.uniqueReplyCount());
    } finally {
        start.countDown();
        pool.shutdownNow();
    }
}
~~~

**Test limitation:** this proves concurrent map logic in **one JVM**, not DB CAS across two managers or broker redelivery semantics. Write a separate PostgreSQL integration test with two DB connections/threads and unique constraints; assert exactly **one accepted transition/event**, with duplicates properly classified.

## 37. Testing the Timeout vs. Reply Race Deterministically

Goal: force the manager timeout scanner and reply handler to compete for the same row. How to test:

~~~text
Setup: request R17 state=IN_FLIGHT, deadline already passed.
Thread A: wait at barrier then UPDATE -> TIMED_OUT.
Thread B: wait at barrier then validate + UPDATE -> CORRELATED.

Assert:
  database ends in one valid state after the race,
  never double-count success and timeout as two final effects,
  if timeout wins first then reply routes through RECONCILING,
  if reply wins first then timeout never overwrites CORRELATED,
  business outcome is still reconciled.
~~~

**Never use `Thread.sleep` to “create a race” and tolerate flaky tests**; use `CountDownLatch` to synchronize start points, transaction hooks, or test-specific pauses in the DAO to force interleaving. Testing **two real connections** against PostgreSQL exercises row locking/CAS far more realistically than an in-memory fake.

### Evidence Required to Conclude Passing

Inspect both the **ledger row** and the **audit inbox** after transactions commit. If DB state is right while success metrics incremented twice because callbacks fired before commit, the test suite must still fail or flag **broken instrumentation semantics**.

## 38. Wire-Level Testing with RabbitMQ/JMS/Kafka

End-to-end test outline:

1. Start a real broker in a test/container environment alongside PostgreSQL for `JobRepository`, business tables, and the ledger.
2. Run a manager and at least **two worker JVMs/processes** if testing remote interaction.
3. Register `requestId`/execution identity in the durable pending ledger **before dispatch**.
4. Manager publishes requests C17 and C18 with headers/payloads carrying correlation IDs.
5. Inspect **wire message headers** at a consumer/broker probe; verify the header mapper neither strips nor alters IDs.
6. Block worker C17 at a failpoint; let worker C18 commit and reply first.
7. Manager receives C18 and updates only **C18**; C17 stays pending.
8. Release C17, receive its reply, and reconcile `JobRepository`/business DB.
9. Repeat with duplicate replies, unknown replies, stale replies from old executions, and killing a worker after DB commit before reply.
10. Stop/restart the manager and verify the pending ledger/outbox/reply inbox can reconcile without losing requests across restarts.

### Indispensable Negative Tests

| Case | Injected fault | Expected outcome |
| --- | --- | --- |
| N01 | Reply header `requestId` differs from payload ID | Reject/quarantine; pending state unchanged |
| N02 | Reply lacks correlation ID | `MALFORMED`/`UNKNOWN`; never match by order |
| N03 | Reply has right chunk sequence but wrong `JobExecution` | `STALE`; never update the new execution |
| N04 | Reply duplicated with a different `messageId` | Single logical outcome; audit duplicate |
| N05 | Same `requestId` with different payload hash | `CONFLICT`; never last-write-wins |
| N06 | Broker redelivery after ACK uncertainty | Business effect applied only once |
| N07 | Worker commits then crashes before reply | Replay-safe recovery; no fake failure or success |
| N08 | Manager crashes after publish before ledger update | Outbox recovery; zero lost requests |
| N09 | Another manager consumes reply from wrong queue | Misrouting/unknown correlation detected |
| N10 | Trace context lost while correlation remains intact | Workflow succeeds; only distributed tracing breaks |
| N11 | New reply from execution 846 arrives before old reply 845 | Only current execution is accepted |
| N12 | Business outcome unknown after network cut | `RECONCILE_REQUIRED`; never blindly mark `COMPLETED` |

**Transport-specific:** RabbitMQ tests must verify ACK/NACK, publisher confirms, and `replyTo`; JMS tests verify `JMSCorrelationID`/provider mapping; Kafka tests verify record headers, consumer groups, and replay/offset semantics. Never extrapolate broker guarantees from an in-JVM `DirectChannel` test.

## 39. Error Channels and Poison Replies

Not every message arriving on a reply queue parses cleanly:

~~~text
Reply deserialization fails
  -> requestId missing
  -> header mapper stripped correlation field
  -> unsupported payload schema version
  -> jobExecutionId mismatch
  -> resultHash conflicts
~~~

In Spring Integration, asynchronous flow errors may route to `errorChannel` or an adapter error handler depending on topology. **Error channels handle exceptions; they do not replace correlation protocols**. A malformed reply may lack complete request identity; you need:

- **Dead-lettering/quarantine** by error class with a bounded retry policy; prevent poison replies from redelivering forever and exhausting consumer capacity.
- **Safe auditing** with reason codes and validated metadata, without logging sensitive full payloads.
- **Never blindly ACK/drop** an unprocessed reply when the protocol still needs recovery and transport ACK semantics allow reprocessing.
- Never `catch(Exception.class)` and emit a fake `COMPLETED` `ChunkResponse`.
- Separate observability errors (missing `traceparent`) from workflow errors (missing `correlationId`).

**For unknown replies:** they may belong to another manager, a retired `JobExecution`, or a ledger bug. DLQ/forwarding/reconciliation rules must come from your routing topology rather than a blanket “always delete unknown” rule across all architectures.

## 40. Timeline of an Incident Analysis

Suppose the manager is waiting on `R-845-880-17`:

~~~text
02:00:00.010 MANAGER_REQUEST_PREPARED      request=R-845-880-17
02:00:00.025 BROKER_PUBLISH_CONFIRMED     request=R-845-880-17
02:00:02.310 WORKER_RECEIVED              request=R-845-880-17
02:00:03.500 BUSINESS_DB_COMMIT_CONFIRMED  logicalOperation=settlement-v3/record-9001
02:00:03.510 WORKER_CRASH_BEFORE_REPLY     request=R-845-880-17
02:00:10.000 MANAGER_TIMEOUT              request=R-845-880-17
02:00:11.000 BROKER_REDELIVERY            request=R-845-880-17
02:00:11.200 WORKER_DEDUP_VERIFIED         logicalOperation=settlement-v3/record-9001
02:00:11.240 REPLY_PUBLISHED              request=R-845-880-17
02:00:11.300 MANAGER_RECONCILING           request=R-845-880-17
02:00:11.350 CORRELATION_ACCEPTED          request=R-845-880-17
~~~

Timestamps are **illustrative**; emit `BUSINESS_DB_COMMIT_CONFIRMED` only after verified resource commit. If comparing timestamps across hosts to estimate queue wait, account for clock skew or use broker/trace durations under controlled measurement conditions.

**Investigation conclusion:** the manager timeout indicated **the reply did not arrive in time**, not that the chunk rolled back; Worker B verified the operation already existed and skipped re-applying it. Correlation was finally accepted once the outcome was reconciled.

## 41. Runbook: Manager Not Receiving Replies

1. **Identify scope:** `namespace`, `JobInstanceId/JobExecutionId`, manager/worker `StepExecutionId`, `chunkSequence/partitionName`, `requestId`, and source version.
2. **Inspect the ledger:** is the request `PREPARED, IN_FLIGHT, TIMED_OUT, RECONCILING`, or `CORRELATED`? Check deadline, `attempt_count`, and `owner_epoch`.
3. **Inspect the outbox:** was the request published with broker confirmation? Were there uncertain publishes after a crash?
4. **Inspect the request queue:** message backlog/oldest age, routing, `replyTo`, consumer count, DLQ, and redeliveries.
5. **Inspect the worker:** which process received it, did headers parse properly, what is `StepExecution` doing, are there serialization/transaction errors?
6. **Inspect the business DB:** did the operation commit or roll back; was the payload/key deduplicated; do output values and source version match?
7. **Inspect the reply path:** did the worker publish a response, which reply queue/topic, which manager consumes it, does the reply carry `correlationId`/execution fields?
8. **Inspect the inbox/audit:** are there `UNKNOWN/STALE/CONFLICTING_DUPLICATE` entries, or did replies land on another manager?
9. **Verify restarts/ownership:** did a new `JobExecution` start, is an old worker still alive after timeout? Does the sink enforce fencing/idempotency?
10. **Act conditionally:** retry the same logical work via outbox, reroute replies per protocol, reconcile and CAS pending state, or fail/quarantine on identity/payload conflicts.
11. **Verify final outcome:** `JobRepository` matches, business keys/values are accurate, no pending items remain orphaned, and replies matched the right execution.
12. **Close the incident:** document reason, dispatch/delivery attempts, latency breakdown, reconciliation evidence, and missing tests to add.

### Scenario A — Broker Has Not Published Yet

~~~text
Request ledger = PREPARED
Outbox = READY
Broker has no message
Business DB lacks the operation

=> Outbox publisher can dispatch the same requestId
   when no conflicting owner exists; check publisher liveness.
~~~

### Scenario B — Broker Delivered, Worker Committed Then Crashed

~~~text
Request ledger = TIMED_OUT
Outbox = SENT
Broker redelivered = true
Business ledger = COMMITTED, matching payload hash
Reply not yet accepted by manager

=> Reconcile business outcome; retry/reply per protocol.
   Do not delete business data or apply the operation twice.
~~~

### Scenario C — Reply Arrived But Does Not Match

~~~text
Reply requestId = R-844-880-17
Manager pending = R-845-880-17
Payload chunkSequence = 17
TraceId may match or differ depending on span context

=> STALE_EXECUTION or UNKNOWN per registry.
   Do not match solely by chunkSequence or traceId.
~~~

**Never manually edit `JobRepository` to `COMPLETED`, purge reply queues to clear dashboards, or fall back to FIFO reply matching**. Those actions hide real data correctness incidents.

## 42. Mistakes That Easily Break Distributed Correlation

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Correlation is just `chunk-17` | Collides across jobs/restarts | Scoped request key/execution identity |
| Using `MessageHeaders.ID` as logical request ID | Changes when rebuilding messages | Application-generated stable request ID |
| Using `traceId` as correlation | One trace spans many requests; sampling drops it | Protocol ID independent of tracing |
| Matching replies by arrival order | Out-of-order replies update the wrong chunk | Lookup by request ID/execution key |
| Using `replyTo` as correlation | Only identifies reply destination, not request | Keep two separate fields |
| Rebuilding reply without copying correlation | Manager times out even though worker finished | Header mapping + payload validation |
| Testing correlation only on local Spring channel | Adapter drops headers at broker | Wire-level tests |
| Pending map only in JVM memory | Lost on manager restart | Durable ledger/`JobRepository` recovery |
| `SELECT` then `UPDATE` without CAS | Two handlers both accept | DB transaction/row lock/CAS |
| `TIMEOUT = FAILED/ROLLBACK` | Worker may already have committed | `RECONCILING` + business evidence |
| “Duplicate reply” checked by broker message ID | Redelivery/reply republish gets a new ID | Dedup by logical request + content hash |
| `ON CONFLICT DO NOTHING` everywhere | Hides duplicates with differing payloads | Conflict verification/alerting |
| Old execution's reply updates new execution | False success after restart | Execution identity + stale reply policy |
| No fencing | Stale worker keeps writing even if reply rejected | Sink-side epoch enforcement/quiescence |
| Shared reply queue without routing | Wrong manager consumes reply | Reply ownership/topology integration |
| Counting replies/s = DB commits/s | Ignores duplicates, failures, pending work | Separate attempt/outcome metrics |
| Using `correlationId` as an auth token | Can be spoofed | Broker auth + validation |
| Putting full headers/payloads in traces | PII/secret leaks, cardinality blowup | Allowlist/retention |
| Testing only fake `DirectChannel` | Misses ACK/routing/redelivery bugs | Broker + multi-JVM tests |
| Treating writer callback as commit | Rollback still logged as success | Transaction outcome verification |

## 43. Comprehensive Lab Exercise

**Assignment:** build a simulated Spring Batch 5.x/Java 17+ remote chunking pipeline importing **80,000 records**, chunk size 200, using RabbitMQ (or Kafka/JMS with an equivalent contract), a manager and two worker JVMs, and PostgreSQL for business output and the correlation ledger. Each record carries `batchKey`, `recordId`, `sourceVersion`, and a stable business operation key.

### Part A — Identity and Request Ledger

1. Create two `JobExecution`s with distinct source snapshots; verify `requestId` never collides between them.
2. Persist `requestId, jobExecutionId, stepExecutionId, chunkSequence, sourceVersion` in the DB before publishing.
3. Attach the request ID in both Spring Message headers and payload; verify mapping across a real broker.
4. Implement a transactional outbox; verify crashing after DB outbox commit and before broker publish loses no requests.
5. Trigger a duplicate publish of the same logical request; verify workers never apply the effect twice.

### Part B — Correlation Under Concurrency

6. Make a worker finish chunk C18 faster than C17; manager receives C18's reply first and completes only C18.
7. Have two threads receive C17's reply simultaneously; DB CAS accepts only one logical transition.
8. Send C17's reply a second time with the same hash and a third time with a different hash; classify duplicate vs. conflict.
9. Send mismatched header ID vs. payload ID; verify rejection never deletes the pending row.
10. Route a reply to another manager's queue; test routing/unknown-reply handling.

### Part C — Retry, Restart, and Crash

11. Kill a worker after DB commit but before reply/ACK; observe redelivery and idempotent ledger behavior.
12. Race the manager timeout scanner against the reply handler; test CAS competition and reconciliation.
13. Restart the same `JobInstance` (per recovery policy) to obtain a new `JobExecution`; deliver a late reply from the old execution.
14. Verify the old reply never updates new pending state while old execution business effects remain reconciled.
15. Disable the tracing exporter; confirm the correlation protocol still works and logs/metrics remain intact.

### Part D — Observability and Operations

16. Measure oldest pending age, reply correlation latency, duplicate/stale/unknown totals, and broker queue wait.
17. For a failed request, trace the path via `requestId` → DB ledger → broker/worker logs → `JobRepository` → business effect.
18. Write a runbook for `TIMED_OUT + business COMMITTED` without issuing non-idempotent replays.

**Passing criteria:** zero miscorrelated replies, zero missing or duplicated logical business effects, requests/replies remain traceable across process restarts, wire headers stay intact, status transitions are CAS-protected, and operators have enough evidence to explain timeouts, late replies, and unknown replies.

## 44. Production Readiness Checklist

- [ ] **Correlation unit** clearly defined per remote chunking/remote partitioning and actual topology.
- [ ] `requestId` properly namespaced/unique; never using bare `chunkSequence` or partition name cluster-wide.
- [ ] `requestId`, `dispatchAttemptId`, `traceId`, `messageId`, and `businessOperationId` kept distinct.
- [ ] Header and payload IDs verified consistently; missing/mismatched replies never matched FIFO.
- [ ] Spring Integration adapters/header mappers preserve correlation IDs on both request **and** reply paths.
- [ ] AMQP `correlationId/replyTo`, JMS `JMSCorrelationID`, or Kafka headers verified **on a real broker**.
- [ ] Pending requests persisted durably per workload/recovery SLA; never relying solely on an in-memory map.
- [ ] Request + outbox persisted in the same DB transaction; publisher retries can safely republish the same request.
- [ ] Inbox/dedup separates identical duplicates, conflicting duplicates, unknown replies, and stale replies.
- [ ] Handler validates execution/work/source identity and business evidence before final success transition.
- [ ] Transaction/CAS prevents timeout scanner and reply handler from overwriting each other's state.
- [ ] `TIMEOUT` never implies business `FAILED`/`ROLLBACK`; `RECONCILING` path exists.
- [ ] Worker business writer is idempotent per logical operation and detects payload conflicts.
- [ ] Sink enforces fencing/quiescence if an old worker can still write after ownership change.
- [ ] `JobRepository`/`ExecutionContext` remain the source of checkpoints/restarts, never replaced by the correlation ledger.
- [ ] Restarts with a new `JobExecution` never accept late replies from old executions into new pending slots.
- [ ] Multi-manager reply routing and unknown correlation handling tested.
- [ ] Broker ACK, publisher confirms, reply receipt, and DB commit emit separate signals.
- [ ] W3C tracing context kept separate from protocol correlation; exporter loss never breaks business flow.
- [ ] Logs/MDC carry accurate IDs with cleanup on pooled threads; metrics avoid high-cardinality request IDs.
- [ ] Header/payload validation, tenant authorization, broker credentials/TLS, and PII policies enforced.
- [ ] Unit tests cover out-of-order/duplicates, DB CAS concurrency tests, and multi-JVM broker + crash tests.
- [ ] Alerts configured for oldest pending age, correlation conflicts, stale replies, publisher failures, and unknown commits.
- [ ] Runbook covers manager → outbox/broker → worker/DB → reply/inbox → `JobRepository`.
- [ ] Never manually edit `JobRepository` metadata or purge queues to “resolve” unreconciled missing replies.

**Key takeaway:** **Correlation ID in distributed flows** is the key to matching **the right response to the right pending request** when Spring Batch dispatches parallel chunks/partitions across middleware. Correlation must be **namespaced, preserved across headers/payloads/transports, durable across recovery, and guarded by identity checks and CAS**, because out-of-order, duplicate, timed-out, and late replies happen in reality. Yet correlation **never replaces business idempotency, transaction outcomes, fencing, `JobRepository`, or distributed tracing**; safe architectures combine these layers so you can both **recover data accurately** and **know exactly what happened**.
