# Request Correlation ID

In a distributed Spring Batch system, a **request** sent over a message broker may take several seconds or minutes to receive a **reply**. Hundreds of requests from different jobs, steps, chunks, or partitions can be in flight simultaneously. Replies may also arrive **out of order**, be **redelivered**, arrive **after timeout**, or show up after the manager has restarted. Therefore, the sender needs a reliable way to determine **which request this reply belongs to**: that is the role of the **correlation ID**.

This lesson belongs to the **Distributed Messaging** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module explores scaling Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and distributed models, while measuring bottlenecks, preserving thread safety, designing retry/restart, operating jobs, and choosing architectures suited to available resources. This lesson focuses on **request Correlation IDs** when manager and workers exchange messages, especially in **remote chunking**, **remote partitioning**, and request/reply integration flows.

**Core principle:** a correlation ID helps **match a reply to the right request**, yet **does not by itself guarantee** the message was processed once, the transaction committed, the reply is trustworthy, or business data was not duplicated.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the request–reply matching problem when multiple workers execute concurrently and replies return out of send order.
2. Distinguish **correlation ID**, **broker message ID**, **request ID**, **trace ID**, **business key/idempotency key**, **chunk sequence**, and **StepExecution identity**.
3. Design a request/reply contract with an unambiguous identifier scoped to the job and execution run.
4. Understand how Spring Batch remote chunking/remote partitioning must **preserve correlation/protocol metadata** across Spring Integration and the broker.
5. Handle replies that are **late, duplicate, from the wrong source, from the wrong execution, missing headers, or schema-mismatched**.
6. Set timeouts and manage pending request lists without leaking memory or falsely marking success.
7. Combine correlation with **retry, redelivery, restart, and idempotent business effects**.
8. Test out-of-order request/reply, concurrent managers, worker crashes before/after commit, and lost replies.
9. Measure message age, in-flight requests, correlation misses, and reply latency to choose the right distributed architecture.

**Running scenario:** a Spring Batch manager sends three chunks to a queue; worker A processes the first chunk slowly, worker B finishes the second chunk quickly, and worker C processes the third chunk and then retries. If the manager only receives a message saying `SUCCESS`, it cannot tell which chunk that result belongs to. Correlation IDs and execution/sequence identifiers let the manager update the right work without mistaking a reply from a prior run for the current run.

## 2. Why Can't Replies Be Matched by Arrival Order?

Consider a manager sending three requests:

~~~text
09:00:00 send request A -> worker 1, correlation = req-a
09:00:01 send request B -> worker 2, correlation = req-b
09:00:02 send request C -> worker 3, correlation = req-c

09:00:03 receive reply B (SUCCESS, correlation = req-b)
09:00:07 receive reply C (SUCCESS, correlation = req-c)
09:00:15 receive reply A (SUCCESS, correlation = req-a)
~~~

If the manager matched the first reply to the first request, statuses A and B would be swapped. Across millions of records, such a mix-up can falsely report `COMPLETED`, double-count outcomes, or miss failures on unfinished chunks.

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Request broker
    participant A as Worker A
    participant B as Worker B
    participant R as Reply broker
    M->>Q: Request A / corr-A
    M->>Q: Request B / corr-B
    Q->>A: A / corr-A
    Q->>B: B / corr-B
    B->>R: Reply B / corr-B
    R->>M: Reply B / corr-B
    A->>R: Reply A / corr-A
    R->>M: Reply A / corr-A
~~~

A **Correlation ID** is the value the reply receiver uses to link an outcome back to a previously sent request. In a request/reply system, the request receiver must typically **preserve or echo back the exact correlation value required by the protocol**.

Do not rely on:

- Manager publish order: brokers/consumers do not guarantee processing or completion order across multiple workers.
- DB commit order: a small chunk can commit before a larger chunk sent earlier.
- Thread name or hostname: one worker handles many requests, and a request may redeliver to another worker.
- Reply receipt count: a reply can be duplicated, and a request may receive no reply within the wait window.

## 3. Distinguishing Easily Confused Identifiers

| Identifier | Question It Answers | Lifecycle / Scope | Use as Business Dedup Key? |
| --- | --- | --- | --- |
| **Correlation ID** | **Which request** does this reply belong to? | Per request/reply exchange, or per protocol contract | **Not by default** |
| **Request ID** | Which specific request/send is this? | Per request; can double as correlation ID if conventions align | Insufficient if an operation is resent under a new request |
| **Broker message ID** | How is the message tagged by broker/producer? | Per message/delivery, broker-dependent | No: republishing can yield a new ID |
| **Reply ID** | Which specific reply message is this? | Per reply | No: the same reply can be re-emitted |
| **Trace ID** | Which distributed flow do spans/logs belong to? | May span multiple services, requests, and retries | No: primarily for observability |
| **Chunk sequence** | Which chunk index is this in the protocol? | Typically within step/execution scope; check framework | No: a record may be replayed in a different chunk |
| **StepExecution ID** | Which step execution is being recorded? | One StepExecution; changes on restart | No: does not uniquely identify a record |
| **JobInstance / JobExecution ID** | Which logical job and specific run? | JobInstance across restarts; JobExecution per run | Insufficient to identify a single request |
| **Business key** | Which business record/operation is being processed? | Domain-scoped, e.g., `(batchKey, transactionId)` | **Yes**, when designed properly |
| **Idempotency key** | Has this business effect already been applied? | Stable across retries/redeliveries of the same logical operation | **Yes**, when sink enforces dedup contract |

A system can **choose the same string** for both request ID and correlation ID. That is valid when both sides agree on usage, yet the two **roles** remain distinct. Conversely, a trace ID should span multiple operations and is usually **unsuitable** for uniquely identifying individual requests.

### Complete Example of Identifier Levels

~~~text
jobName           = nightly-settlement
jobInstanceKey    = settlement-2026-11-26
jobExecutionId    = 845
stepExecutionId   = 1092
logicalChunkKey   = settlement-2026-11-26/chunk-0042
requestId         = 19744df7-718b-49db-a2f2-19ef23c0f93c
correlationId     = 19744df7-718b-49db-a2f2-19ef23c0f93c
brokerMessageId   = broker-generated-id-xyz
traceId           = trace-for-entire-workflow
businessKey       = settlement-2026-11-26/tx-1001
~~~

If a worker commits transaction `tx-1001` yet the reply is lost, the manager may generate a **new requestId/correlationId** on resend. The **business key must stay the same**, because it represents the same business effect.

## 4. What Scope Does a Correlation ID Have?

A correlation ID must be **unambiguous across all requests that could coexist**. Common choices:

1. **Random UUID per request**: easy to generate, low collision risk; manager stores the mapping to logical work.
2. **Structured ID**: combines execution ID, step, and sequence, e.g., `run-845/step-1092/request-42`; requires normalization, uniqueness checks, and protecting sensitive info.
3. **Orchestration framework ID**: if the framework already defines a correlation/sequence protocol, **use that exact contract** instead of inventing a replacement ID.

A design supporting multiple managers sharing a reply queue can treat the lookup key as:

~~~text
(protocolVersion, managerInstanceScope, correlationId)
~~~

Or use a globally unique correlation ID and **also validate** job/step metadata in the reply. Never rely solely on `chunkSequence=42`, because two jobs or two steps can both have sequence 42.

### Should Old Correlation IDs Be Reused on Restart?

There is no single answer for every protocol:

- **Broker redelivers the same message**: headers/payload normally retain the original correlation ID per transport contract; the worker should return that same correlation.
- **Manager explicitly creates a new request** to retry a logical operation: it can choose a **new correlation ID** for the new exchange while preserving the **old business/idempotency key**.
- **Remote chunking/partitioning frameworks** may manage sequences, execution contexts, and outstanding state themselves; follow the exact library version's protocol.

**Never arbitrarily alter the correlation ID of an in-flight request** inside an adapter, as the reply may no longer match. Likewise, never take an expired correlation ID and reuse it for a new request with different meaning.

## 5. Remote Chunking: Correlation for Requests Holding Many Items

In **Spring Batch remote chunking**, the manager reads items, builds a `ChunkRequest`, and dispatches it to workers; workers perform processing/writing and return a `ChunkResponse`. The manager must determine **which response corresponds to which chunk request** to track remaining chunks and aggregate status.

~~~mermaid
flowchart LR
    M["Manager reader + chunk writer"] --> O["Request outbound adapter"]
    O --> Q[("Request queue")]
    Q --> W["Worker processor + writer"]
    W --> R[("Reply queue")]
    R --> I["Manager inbound adapter"]
    I --> M
~~~

In Spring Batch Integration, reply matching may rely on **metadata/protocol inside `ChunkRequest`/`ChunkResponse`** (such as sequence/execution identity depending on version) alongside transport headers. **Do not assume a header named `correlationId` is Spring Batch's sole mechanism**, nor assume an external correlation ID can replace the framework-managed sequence.

A system using the official builders/flows must:

- Preserve the **payload classes** and metadata required by the remote chunking protocol.
- Ensure compatible serialization between manager and workers.
- Preserve **routing and correlation headers** across outbound/inbound message converters.
- Never replace `ChunkResponse` with a raw string like `"SUCCESS"`, which strips the metadata the manager needs for matching.
- Have clear contracts for timeouts, worker failures, duplicate replies, and manager restarts.

**One success reply does not mean the whole job is done.** The manager may still have pending chunks awaiting replies, an unfinished reader, or a failure response waiting to be handled.

### Manager/Worker Configuration Skeleton

Example oriented toward Spring Batch Integration 5.x, focusing on the exchange path; wire appropriate broker adapters:

~~~java
@Bean
MessageChannel chunkRequests() {
    return new DirectChannel();
}

@Bean
MessageChannel chunkReplies() {
    return new DirectChannel();
}

// These channels are internal connectors. Integration flows are required:
// chunkRequests -> broker request queue
// broker reply queue -> chunkReplies
//
// Worker app:
// broker request queue -> worker inbound channel
// worker outbound channel -> broker reply queue
//
// Do not alter or drop ChunkRequest/ChunkResponse metadata
// or headers needed by adapters/protocol to match responses properly.
~~~

This is a **channel wiring diagram**, not a runnable job built from just two `DirectChannel` beans. Versions of Spring Batch Integration, Spring Integration, and broker adapters must align. When extending to Kafka/JMS/RabbitMQ, inspect message types and which headers mappers actually pass through.

## 6. Remote Partitioning: Correlation at Worker StepExecution Level

In **remote partitioning**, the manager sends requests to execute **partitions**; each worker reads its assigned data slice, runs a **worker step**, and reports execution results. Here, correlation is tied to the **partition/StepExecution execution request**, not individual chunks read by the manager.

| Attribute | Remote Chunking | Remote Partitioning |
| --- | --- | --- |
| What does the manager send? | `ChunkRequest` containing items or protocol payload | Request for a worker to process a StepExecution/partition with context |
| Does the worker read data? | Typically **no**; receives items from manager | **Yes**; reads its assigned data slice |
| Reconciliation granularity | Request/reply per **chunk** | Request/reply or outcome per **partition execution** |
| Key metadata | Chunk sequence, execution identity, correlation headers | Job/StepExecution identity, partition name, status |
| Restart | Reader usually on manager; output may commit before reply | Worker step maintains state/checkpoints; partition can restart |

**Do not confuse `StepExecutionId` in remote partitioning with `chunkSequence` in remote chunking.** One worker step might read hundreds of internal chunks while the manager orchestrates only **one partition request**.

If two partitions share the same name across two different JobInstances, `partitionName="partition0"` alone is insufficient to match responses. Combine execution identity or use the framework's identification protocol and verify replies belong to the right run.

## 7. From Spring Integration Message to Broker: Headers Must Map Intact

A Spring Integration `Message<T>` has a **payload** and **headers**. Crossing a broker, adapters usually translate headers or application metadata into transport properties, and restore them in the shape handlers expect upon receipt.

| Transport | Commonly Involved Fields | What to Verify |
| --- | --- | --- |
| AMQP/RabbitMQ | `correlationId`, `replyTo`, message properties/headers | Correlation/reply address published and restored properly across converters; queues/bindings match |
| JMS | `JMSCorrelationID`, `JMSReplyTo`, `JMSMessageID` | Never confuse correlation ID with broker-assigned message ID; reply destination type matches |
| Kafka | Record key, application headers, reply topic | Record key is **not automatically** a correlation ID; reply consumers need explicit headers/contracts |
| Spring Integration | Message headers like `correlationId`, flow reply-channel routing | Header mapper preserves/does not alter metadata; channel objects are not mis-serialized |

Exact property names and default mappers **depend on the Spring Integration adapter and version**. Some frameworks carry correlation metadata inside the **payload**, others in transport properties, or both. Test request/reply end-to-end **through a real broker**, not only over an in-JVM `DirectChannel`.

### Watch Out for Reply Channels

`MessageHeaders.REPLY_CHANNEL` in Spring Messaging may contain a `MessageChannel` reference or an internal integration channel name. **Never serialize a Java `MessageChannel` object and send it to another JVM.** Across a broker, the reply address is typically a destination/queue/topic name or metadata mappable by gateways/adapters. Ensure workers know where replies go, which manager is waiting, and which request is correlated.

**Example symptom:** worker logs `Processed chunk successfully`, the reply queue grows, yet the manager times out. One possible cause is a converter stripping correlation headers. Other causes include misrouted replies, undeserializable payloads, or responses belonging to a different execution than the manager is tracking.

## 8. Illustrative Request/Reply Contract

If **building a custom business request/reply flow** with Spring Integration (rather than using Spring Batch Integration's wire protocol directly), define an explicit envelope:

~~~json
{
  "protocolVersion": 1,
  "correlationId": "9713a084-f0d7-4b4b-875f-7f30c033f970",
  "requestId": "9713a084-f0d7-4b4b-875f-7f30c033f970",
  "jobExecutionId": 845,
  "stepExecutionId": 1092,
  "logicalWorkId": "settlement/chunk-0042",
  "attempt": 1,
  "snapshotId": "snapshot-2026-11-26",
  "replyDestination": "batch-reply-v1",
  "payload": {
    "transactionIds": ["tx-1001", "tx-1002"]
  }
}
~~~

Reply:

~~~json
{
  "protocolVersion": 1,
  "correlationId": "9713a084-f0d7-4b4b-875f-7f30c033f970",
  "requestId": "9713a084-f0d7-4b4b-875f-7f30c033f970",
  "jobExecutionId": 845,
  "stepExecutionId": 1092,
  "logicalWorkId": "settlement/chunk-0042",
  "attempt": 1,
  "outcome": "SUCCEEDED",
  "processedItems": 2
}
~~~

**This is not the official JSON protocol of Spring Batch `ChunkRequest`/`ChunkResponse`.** It illustrates the fields a custom request/reply protocol may need. When using the framework's remote chunking/partitioning builders, **keep the framework protocol**, adding auxiliary metadata only when adapters are configured to preserve it.

### Validation on the Reply-Receiving Side

The manager must not simply do:

~~~java
// WRONG: relying only on correlation string and a boolean/string status.
if (pending.containsKey(reply.correlationId())
        && reply.outcome().equals("SUCCEEDED")) {
    markChunkCompleted();
}
~~~

A controlled matching step should:

1. **Look up the pending request** by correlation ID (and namespace if required by the protocol).
2. Check **protocol version** and reply type.
3. Cross-check **job/step execution**, logical work, and attempt against the sent request.
4. Validate source/broker authenticity; never blindly trust headers sent by unauthorized clients.
5. Mark the request complete **once** via an atomic transition or equivalent mechanism.
6. Only then wake the waiter, aggregate results, and update appropriate metadata.

If a reply is duplicate, from the wrong execution, or matches no request, **never** silently use it to complete another request.

## 9. Generating Correlation IDs and Registering Before Publishing

In a custom request/reply flow, a common pattern is generating a UUID and registering state **before sending**:

~~~java
record WorkRequest(
        String correlationId,
        long jobExecutionId,
        long stepExecutionId,
        String logicalWorkId,
        String snapshotId) {}

record WorkReply(
        String correlationId,
        long jobExecutionId,
        long stepExecutionId,
        String logicalWorkId,
        boolean success) {}

String correlationId = UUID.randomUUID().toString();
WorkRequest request = new WorkRequest(
        correlationId,
        jobExecutionId,
        stepExecutionId,
        logicalWorkId,
        snapshotId);

// Before publishing:
// 1. Register correlationId -> expected execution/work.
// 2. Then publish the request.
// 3. If publishing fails, handle pending state per contract.
~~~

**Why register before publishing?** A fast worker can reply before the publishing thread finishes registering the mapping. That turns a valid reply into "no waiting request found." This race condition often surfaces in fast in-memory tests yet is hard to reproduce in production.

If mappings live only in RAM, a manager crash wipes the pending list. Protocols requiring crash recovery need a **durable request ledger** or must leverage Spring Batch's metadata/restart protocol; a `ConcurrentHashMap` alone cannot solve distributed recovery.

### Should Timestamps or Counters Be Used as IDs?

`System.currentTimeMillis()` alone can collide across two requests in the same millisecond; in-JVM counters reset on restart or collide across multiple managers. UUIDs or namespaced IDs with unique allocation are generally safer. Never assume a "timestamped ID" is globally monotonic, or use a List index as correlation across multiple managers.

## 10. Pending Request Registry: Controlled Java Example

In a **custom RPC** (not the Spring Batch remote chunking protocol), an in-memory registry can correlate replies by correlation ID. The example below illustrates **thread-safe lookup and validation**, not recovery across JVM crashes:

~~~java
final class PendingReplyRegistry {
    private final ConcurrentMap<String, Pending> pending =
            new ConcurrentHashMap<>();

    record Expected(long jobExecutionId,
                    long stepExecutionId,
                    String logicalWorkId) {}

    private record Pending(
            Expected expected,
            CompletableFuture<WorkReply> future) {}

    CompletableFuture<WorkReply> register(
            String correlationId, Expected expected) {
        var future = new CompletableFuture<WorkReply>();
        Pending created = new Pending(expected, future);
        if (pending.putIfAbsent(correlationId, created) != null) {
            throw new IllegalArgumentException(
                    "Duplicate pending correlation ID");
        }
        return future;
    }

    boolean acceptReply(WorkReply reply) {
        Pending entry = pending.get(reply.correlationId());
        if (entry == null) {
            // Late, duplicate, or does not belong to waiting manager/execution.
            return false;
        }
        Expected x = entry.expected();
        boolean sameExecution =
                x.jobExecutionId() == reply.jobExecutionId()
                && x.stepExecutionId() == reply.stepExecutionId()
                && x.logicalWorkId().equals(reply.logicalWorkId());
        if (!sameExecution) {
            // Prevent spoofed/wrong-execution reply from completing pending entry.
            return false;
        }
        if (pending.remove(reply.correlationId(), entry)) {
            entry.future().complete(reply);
            return true;
        }
        // Another thread already completed or canceled this pending entry.
        return false;
    }

    void expire(String correlationId, Throwable reason) {
        Pending entry = pending.remove(correlationId);
        if (entry != null) {
            entry.future().completeExceptionally(reason);
        }
    }

    int outstanding() {
        return pending.size();
    }
}
~~~

**Strengths:** `putIfAbsent` prevents two pending entries with the same ID, `remove(key, value)` atomically checks/removes that exact entry, and `CompletableFuture` wakes the waiter upon a valid reply.

**Critical limitations:** this is strictly a **single-JVM illustration**, not a complete production mechanism:

- No **persistence** or pending recovery after a manager crash.
- No automatic scheduler/TTL: the caller must **explicitly invoke `expire`** on timeout, cancellation, or job failure.
- Needs explicit semantics for reply-vs-timeout races, publish failures, Future cancellation, or manager shutdown.
- Does not verify message signatures/ACLs; registry field checks **do not replace broker/worker authentication**.
- If the broker redelivers a reply after entry removal, the method returns `false`; separate logs/metrics and late/duplicate handling are required.
- `success=true` does not prove DB commit; worker contracts, transactions, and business reconciliation are still necessary.

Do not attach this custom class onto Spring Batch remote chunking merely to replace its built-in response correlation. Apply a custom registry only when building **a custom protocol** backed by sound design rationale, tests, and persistence.

## 11. Timeouts, Late Replies, and Uncertain State

A timeout means **the manager did not receive a matching reply within the wait limit**—it does **not** mean the worker never processed the work or never committed the DB.

~~~text
T0: manager sends req-42
T1: worker receives req-42
T2: worker commits business DB
T3: reply delayed by broker/network
T4: manager times out req-42
T5: manager creates req-43 for same logicalWorkId (per policy)
T6: req-42 reply finally arrives
~~~

At T6, if the manager used only `logicalWorkId` to wake the new request, the old reply could be misread as req-43's reply. Using per-attempt correlation and execution validation classifies req-42's reply as a **late reply**. However, req-43's worker may still be running while T2's business effect is already applied. Hence, you need **idempotency keys at the sink**.

### A Simple State Machine for Custom RPC

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> SENT: publish accepted
    CREATED --> FAILED: publish failed
    SENT --> SUCCEEDED: valid success reply
    SENT --> FAILED: valid error reply
    SENT --> TIMED_OUT: timeout
    TIMED_OUT --> RECONCILING: unknown outcome
    RECONCILING --> SUCCEEDED: evidence of completed effect
    RECONCILING --> RETRYING: replay permitted
    RETRYING --> SENT: new request/correlation
~~~

This is an **illustrative state machine**, not Spring Batch's built-in enum states. On timeout, do not simply transition `TIMED_OUT -> FAILED` and delete prior output; verify policy and worker-side truth. You can enforce a TTL on old replies, yet discarding/ignoring replies must accompany logical operation reconciliation.

## 12. Retry, Redelivery, and Correlation ID: Three Distinct Cases

| Scenario | What Is Repeated? | How Should Correlation ID Be Interpreted? | Business Correctness |
| --- | --- | --- | --- |
| Broker redelivers **the same request message** | A delivery occurs again | Retains original request metadata per transport contract | Idempotent worker, proper ACK/commit |
| Manager explicitly **creates a new retry request** | A new request for the same work | May carry a new correlation; linked to same logical work | Business key/idempotency key must remain stable |
| Manager **restarts JobInstance** | New JobExecution may replay items/partitions | Must not mistake replies from old JobExecution; follow framework protocol | Stable snapshot, checkpoint, and replay-safe writer |

With remote chunking, an `ItemProcessor` may be invoked again for the same item after rollback or redelivery. **Never use a per-chunk correlation ID as the sole idempotency key** when a business operation could move into a different chunk.

SQL example for an idempotent effect keyed by batch and transaction:

~~~sql
CREATE TABLE normalized_transaction (
    batch_key       VARCHAR(100) NOT NULL,
    transaction_id  VARCHAR(100) NOT NULL,
    net_amount      NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (batch_key, transaction_id)
);

INSERT INTO normalized_transaction (
    batch_key, transaction_id, net_amount)
VALUES (:batchKey, :transactionId, :netAmount)
ON CONFLICT (batch_key, transaction_id)
DO UPDATE SET net_amount = EXCLUDED.net_amount;
~~~

UPSERT guarantees two **rows** with the same key will not be created; if source data or rules can change, `DO UPDATE` may mask business conflicts. For strict requirements, store a checksum/rule version and **reject mismatches**. For payment APIs or events outside DB transactions, use idempotency keys at the receiving system, a dedup ledger, or a transactional outbox.

## 13. ACK, Commit, Reply, and Correlation: Four Different Things

~~~text
Manager                       Broker                  Worker
   | publish request corr-X      |                       |
   |---------------------------->|                       |
   |                             | deliver corr-X        |
   |                             |---------------------->|
   |                             |                       | DB transaction
   |                             |                       | COMMIT
   |                             |  ACK request delivery  |
   |                             |<----------------------|
   |                             |  publish reply corr-X |
   |                             |<----------------------|
   |  reply corr-X               |                       |
   |<----------------------------|                       |
~~~

The diagram shows **one illustrative ordering**; in practice, ACK and reply publish may happen in a different order depending on listeners/adapters. There is no default distributed ACID transaction spanning the manager DB, broker, and worker business DB.

| Event | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| Broker publisher confirm | Broker confirmed publish per configuration | Worker processed/committed DB |
| Consumer ACK | Delivery acknowledged per policy | Reply reached manager or DB transaction definitely committed |
| DB COMMIT | Changes inside DB transaction were persisted | Broker knows the result or manager received reply |
| Reply `SUCCEEDED` with matching correlation | Worker/protocol reported success for the designated request | Does not prove all external side effects outside DB |
| StepExecution `COMPLETED` | Framework considers step done per batch rules | Final data is guaranteed right if SQL/idempotency has bugs |

### Dangerous Case: Committed Yet Unreplied

If a worker commits and dies before ACK/reply, the broker may redeliver the request per config. Correlation ID identifies **a request's reply**, yet **cannot lock business transactions** across two different workers. Even a `synchronized` Java lock fails across two JVMs. Use unique constraints, idempotent operations, or a durable deduplication protocol.

## 14. Multiple Managers Sharing a Broker or Reply Queue

When multiple manager instances/jobs run concurrently, mis-matching risk rises:

~~~text
Manager A: jobExecutionId=845, request sequence=12
Manager B: jobExecutionId=846, request sequence=12

Shared reply queue:
  reply sequence=12, belonging to job 846
~~~

Using only sequence 12 lets Manager A get confused. You need **execution identity/namespace** and verified routing or correlation contracts. Options:

- Generate globally unique correlation IDs and additionally validate execution/step.
- Use dedicated reply destinations per manager/execution where broker/adapters permit, with proper lifecycle and cleanup.
- Use a shared reply queue with consumer groups/selectors/routing ensuring only the owning manager consumes its replies.
- If a reply lands on the wrong manager, **do not blindly ACK and drop it** if the contract expects rerouting; distinguish routing bugs from truly orphan replies.

**Note:** in a queue with competing consumers, **attaching a correlation ID alone does not make the broker route replies to the right manager**. Another consumer can pull a different manager's message. Design routing/selectors/handlers per broker semantics; if the wrong consumer pulls and ACKs it, the rightful manager will never see that reply.

### Avoid Leaking Data via Correlation IDs

An ID like `tenant-secret-123/customer-email@example.com/request-42` leaks data into broker logs, tracing, dashboards, and DLQs. Use opaque IDs; tenant/business context belongs in properly protected fields masked in logs. Never place access tokens, passwords, or credentials in correlation headers.

## 15. Preserving Headers Across Adapters and Serialization Issues

A request can traverse many layers:

~~~text
Spring Integration Message
   -> outbound adapter
   -> broker properties/headers
   -> inbound adapter
   -> worker integration flow
   -> reply outbound adapter
   -> broker
   -> manager reply inbound adapter
~~~

Every conversion step is a point where correlation/metadata can be **dropped or mutated**.

**Check in order:**

1. Did the manager generate/retain IDs per protocol?
2. After outbound mapping, does the broker message carry the correlation property/header?
3. Does the worker's inbound adapter restore that property?
4. Does the worker copy the exact correlation onto the reply, or mistakenly generate a new ID?
5. Does the reply outbound adapter map the broker property properly?
6. Does the manager inbound adapter restore correlation into the right header/protocol?
7. Is the reply payload a version/class the manager understands?

If an adapter maps only an allowlist of headers, custom fields can be dropped. Never patch Spring Batch core code to "work around" it; configure compatible mappers/converters and run round-trip tests.

**Recommendation:** write an integration test running across **the actual broker** you use (RabbitMQ, JMS, or Kafka with the appropriate bridge/protocol). A unit test passing a `Message` over `DirectChannel` does not prove headers survive the network and return intact.

## 16. Duplicate, Wrong-Execution, or Unknown-Source Replies

When receiving replies, distinguish four outcome categories:

| Reply Group | Signs | Handling |
| --- | --- | --- |
| **Matched** | Valid correlation, matching execution/sequence/type, currently pending | Transition state once, complete request |
| **Duplicate** | Same reply/request was already processed earlier | Do not double-count status/completions; record metric |
| **Late/orphan** | No longer pending, possibly due to timeout/restart | Check ledger and reconciliation policy; never assign to a new request |
| **Invalid/mismatched** | Bad correlation, wrong job/step, corrupt payload, unauthorized | Reject, alert, and investigate; do not mutate batch metadata |

**Never** use a catch-all handler returning success on deserialization errors or missing correlations. That can mark an unprocessed partition/chunk as "done" and silently lose data.

### How to ACK an Erroneous Reply?

It depends on the broker, listener container, and application responsibilities. If a reply mismatches due to **bad routing**, ACKing and discarding it can leave the rightful manager hanging forever. If it is an **already-processed duplicate**, keeping and redelivering it endlessly is also wrong. Define explicit policies for each category: retry/reroute, dead-letter, store orphans for reconciliation, or ACK after durably recording state. Never write `catch(Exception) { ack(); }` for all cases.

## 17. Building a Durable Ledger for Custom Protocols

If the system builds a custom request/reply protocol outside Spring Batch Integration, you may need persisted request state to recover after manager crashes. Example PostgreSQL table:

~~~sql
CREATE TABLE request_correlation (
    run_key          VARCHAR(120) NOT NULL,
    correlation_id   VARCHAR(120) NOT NULL,
    logical_work_id  VARCHAR(160) NOT NULL,
    attempt_no       INTEGER NOT NULL,
    state            VARCHAR(20) NOT NULL,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (run_key, correlation_id),
    UNIQUE (run_key, logical_work_id, attempt_no)
);
~~~

`run_key` can be an execution/namespace identifier defined by your application protocol; `logical_work_id` ties back to the operation to complete. Example compare-and-set state update:

~~~sql
UPDATE request_correlation
SET state = 'SUCCEEDED',
    updated_at = CURRENT_TIMESTAMP
WHERE run_key = :runKey
  AND correlation_id = :correlationId
  AND logical_work_id = :logicalWorkId
  AND state = 'PENDING';
~~~

Check **updated row count**: 1 means the transition won; 0 means state already changed, correlation does not exist, or fields mismatched. Yet a successful state transition **does not replace validating payload, business outcomes, and transaction boundaries**.

For Spring Batch using its official protocol, **do not add this table automatically as a default requirement**. `JobRepository` and integration components already have their own state contract; add an auxiliary ledger only when needed at the orchestration/side-effect layer, and avoid creating two conflicting sources of truth.

## 18. Observability and Correlation ID Tracing

Correlation IDs shine when stitching together logs across manager, broker, worker, and reply consumer:

~~~text
manager  SEND     corr=req-42 step=workerStep exec=845
broker   ROUTED   corr=req-42 queue=batch.requests
worker-2 RECEIVE  corr=req-42 attempt=1
worker-2 COMMIT   corr=req-42 items=200
worker-2 REPLY    corr=req-42 result=SUCCEEDED
manager  MATCHED  corr=req-42 result=SUCCEEDED
~~~

This is an illustrative log format, not built-in framework event names.

Metrics to track:

| Metric | Meaning | When Abnormal |
| --- | --- | --- |
| `requests_sent_total` | Requests published per contract | Rises while workers receive nothing |
| `requests_in_flight` | Requests lacking a clear outcome | Rises continuously, backlog risk |
| `reply_latency_seconds` | Elapsed time from publish to valid reply | p95/p99 spikes, DB/broker congestion |
| `reply_correlation_miss_total` | No matching request found | Dropped headers, late replies, or bad routing |
| `reply_duplicate_total` | Replies emitted/delivered multiple times | Redelivery or duplicate publish |
| `reply_mismatch_total` | Mismatched job/step/attempt/protocol | Wrong execution, mapping bug, or security suspect |
| `reply_timeout_total` | Requests exceeding wait timeout | Slow workers, lost replies, or broker outage |
| `request_redelivery_total` | Broker redelivered request | ACK/DB failure or consumer crash |
| `dead_letter_messages` | Messages needing intervention | Unhandled poison/mismatch messages |
| DB commit/rollback/connection wait | True worker capacity | Sink bottleneck |

**Never use individual correlation IDs as time-series metric tags**, as that creates massive cardinality. Keep them in logs/traces with retention, sampling, and PII scrubbing; aggregate metrics by job/step/error type. Trace IDs link multiple spans and requests; correlation IDs pinpoint **one specific request/reply exchange**.

### A Pragmatic Rule About Timing

`replyLatency = timeReceivedReply - timePublishedRequest` is purely a **manager-side observation**, encompassing queue wait, worker processing, network, and reply path. Do not equate it with DB transaction time. To break down latency, instrument publish, dequeue, process, commit, reply, and matched timestamps with appropriate clocks/traces.

## 19. Unit Test: Matching Out-of-Order Replies Without Mismatches

Using Section 10's example registry, we can test without a broker. Assume `WorkReply` and `PendingReplyRegistry` are already declared:

~~~java
@Test
void outOfOrderRepliesMatchOnlyTheirRequests() throws Exception {
    PendingReplyRegistry registry = new PendingReplyRegistry();
    var expectedA = new PendingReplyRegistry.Expected(
            845L, 1092L, "work-A");
    var expectedB = new PendingReplyRegistry.Expected(
            845L, 1092L, "work-B");

    CompletableFuture<WorkReply> a =
            registry.register("corr-A", expectedA);
    CompletableFuture<WorkReply> b =
            registry.register("corr-B", expectedB);

    WorkReply replyB =
            new WorkReply("corr-B", 845L, 1092L, "work-B", true);
    WorkReply replyA =
            new WorkReply("corr-A", 845L, 1092L, "work-A", true);

    assertTrue(registry.acceptReply(replyB)); // B arrives before A.
    assertSame(replyB, b.get(1, TimeUnit.SECONDS));
    assertFalse(a.isDone());

    assertTrue(registry.acceptReply(replyA));
    assertSame(replyA, a.get(1, TimeUnit.SECONDS));
    assertEquals(0, registry.outstanding());
}

@Test
void duplicateOrWrongExecutionCannotCompletePending() {
    PendingReplyRegistry registry = new PendingReplyRegistry();
    var expected = new PendingReplyRegistry.Expected(
            845L, 1092L, "work-A");
    var pending = registry.register("corr-A", expected);

    // Right correlation but wrong JobExecution.
    assertFalse(registry.acceptReply(
            new WorkReply("corr-A", 846L, 1092L, "work-A", true)));
    assertFalse(pending.isDone());

    WorkReply correct =
            new WorkReply("corr-A", 845L, 1092L, "work-A", true);
    assertTrue(registry.acceptReply(correct));
    assertFalse(registry.acceptReply(correct)); // Duplicate reply.
}
~~~

This test proves **correlation + execution validation** inside one JVM, not that workers committed or brokers preserved headers. Use `CountDownLatch`/barriers and test executors to exercise concurrent reply handling instead of relying on `Thread.sleep` to hope races appear.

## 20. Integration Testing with a Real Broker and Spring Batch

Test on your actual environment's transport (RabbitMQ/JMS/Kafka bridge as applicable), manager, workers, and test `JobRepository`/DB. A high-value test suite covers:

1. **Header round-trip:** send a request, capture the message on the worker and the reply on the manager; verify correlation/protocol metadata crosses all adapters unchanged.
2. **Out-of-order:** hold worker A with a latch so B finishes first; verify manager marks only the right chunk/partition.
3. **Two managers:** run two `JobExecution`s concurrently with identical sequences using proper reply routing; zero cross-manager matches.
4. **Duplicate reply:** republish/redeliver an already-handled reply; completions do not double-increment and sinks do not duplicate.
5. **Lost correlation:** strip header/metadata in test; system must clearly report mismatch/timeout instead of falling back to positional matching.
6. **Worker crashes before commit:** verify retry/redelivery per broker ACK policy and accurate output.
7. **Worker crashes after commit before reply:** same business operation safely replays; old/new correlations follow contract.
8. **Manager restart:** restart same `JobInstance` with snapshot; handle stale replies/in-flight requests without duplicating business effects.
9. **Poison reply/schema mismatch:** fail/route to DLQ per policy; never swallow deserialization errors.
10. **Shutdown and backlog:** bounded outstanding count, timeouts, metrics, and registry/ledger cleanup without losing work.

### Behavior Matrix to Record

| Scenario | Correlation Expectation | Business Expectation |
| --- | --- | --- |
| Valid reply arriving later than others | Matches original request | Each unit of work aggregated properly |
| Duplicate reply | Does not complete twice | No duplicate side effects |
| Reply from old JobExecution | Never mis-matched to new execution | Safe reconciliation/replay |
| Broker redelivers request | Preserves request protocol metadata | Idempotent writer |
| Manager sends new retry request | Per-attempt ID contract, same logical work | Same idempotency key |
| Missing correlation header | Fails explicitly, never matches by order | Never reports false success |
| Wrong tenant/job/step | Rejects/alerts, preserves isolation | Zero cross-written data |

**Testing solely with `DirectChannel` is insufficient**: broker converters/mappers may drop headers only when crossing JVM boundaries. Likewise, killing a real worker container reveals ACK, reply, and DB commit timing that a unit test throwing an exception cannot fully simulate.

## 21. Common Errors and Diagnostics

| Symptom | Possible Cause | Fix / Action |
| --- | --- | --- |
| Worker reports success yet manager keeps waiting | Misrouted reply, dropped correlation header, incompatible schema | Inspect every adapter/hop and payload protocol |
| Manager receives reply yet matches wrong chunk | Un-namespaced sequence, positional matching | Use full correlation/protocol identity |
| Fails only with concurrent managers | Shared reply queue fails to route to owner | Selector/destination/routing per manager or execution |
| Late post-timeout reply marks new request successful | Reused correlation ID or naive lookup by logical work only | Per-attempt correlation + reconcile late replies |
| Completion counter increments twice | Duplicate reply not filtered out | Atomic transitions, dedup replies against request state |
| Duplicate data after worker crash | Mistaking correlation ID for idempotency | Unique business keys, transactional outbox/dedup |
| Restart skips records | Input snapshot shifted, incompatible checkpoint | Lock snapshot/JobInstance, reconcile |
| Memory leak on large jobs | Pending registry never expires/cleans up | TTL, cancellation, and durable ledger if needed |
| Kafka key right yet replies still miss | Record key not mapped to correlation header | Explicit header/protocol mapping, round-trip tests |
| Worker receives yet fails deserialization | DTO/schema/version or converter mismatch | Manager–worker compatibility, DLQ, and alerts |
| Duplicate correlation IDs in logs | Counter reset, low-resolution timestamp IDs | UUID/namespacing and uniqueness checks |
| Spoofed/cross-tenant reply detected | Trusting headers from unauthenticated sources | Broker auth/ACLs, execution/tenant validation, avoid PII |

## 22. Runbook for Lost Correlation

When the manager shows abnormally high pending requests or timeouts:

1. **Scope the incident**: `JobInstance`/`JobExecution`, manager node, step, broker request/reply destinations, and start time.
2. **Pick a sample request** by correlation or protocol sequence; trace publish logs and worker receipt events.
3. **Inspect hop-by-hop**: message before outbound adapter, on broker, after worker inbound, before worker reply outbound, and after manager reply inbound.
4. **Verify metadata**: correlation ID, job/step execution, logical work, schema, reply destination—never compare just a `"SUCCESS"` string.
5. **Inspect broker**: depth, oldest age, DLQ, unacked counts, redeliveries, selector/consumer routing, and permissions.
6. **Inspect worker DB**: did results commit, did transactions roll back/time out, or is the sink congested?
7. **Classify outcome**: unprocessed, committed with lost reply, late reply, wrong-job reply, or indeterminate.
8. **Controlled recovery**: fix mappers/routes/config; if replaying, preserve snapshots, idempotency keys, and restart contracts.
9. **Final reconciliation**: business key sets and values, `StepExecution` status, orphan/stale replies; never rely solely on queue depth reaching 0.
10. **Prevent recurrence**: add round-trip integration tests, alert on correlation misses, timeouts, and duplicates; update runbooks/incident notes.

**Never manually edit `JobRepository` to mark a reply-missing chunk/step `COMPLETED`**, nor purge the entire reply queue just to reset metrics to 0 before verifying which business outcomes committed.

## 23. Exercise and Checklist

**Exercise:** build a manager sending at least 20 logical work requests through a broker to three workers. Each request carries a unique correlation ID, execution identity, logical work ID, snapshot, and business key. With real Spring Batch remote chunking, use the official protocol to send `ChunkRequest`/`ChunkResponse`; if building a custom RPC test harness, use this lesson's illustrative envelope/registry.

Test runs:

1. **Normal path:** replies arrive in arbitrary order yet match right requests; all business records output cleanly.
2. **Out-of-order:** hold the first request with a latch so two later requests finish earlier; manager still matches accurately.
3. **Duplicate:** emit a duplicate reply or redeliver a request; completions do not double-count and sink does not duplicate.
4. **Late reply:** time out one request, issue a new attempt, then release the old reply; block the old reply from falsely completing the new attempt.
5. **Multi-manager:** two concurrent `JobExecution`s share identical chunk sequences; reply queue/routing never mixes jobs.
6. **Header loss:** deliberately drop correlation in one test adapter; must fail/alert clearly, never fall back to arrival order.
7. **Crash:** kill worker before commit and after commit before reply; verify retry/redelivery/ACK and DB output.
8. **Restart:** restart the same `JobInstance` with an immutable snapshot; reconcile outputs and handle stale messages.
9. **Performance:** measure in-flight requests, p95/p99 reply latency, broker backlog, redeliveries, and correlation misses.

### Pre-Production Checklist

- [ ] Correlation ID, message ID, trace ID, chunk/StepExecution identity, and idempotency key are clearly distinguished.
- [ ] Request/reply contracts are versioned; correlations are namespaced/unique and carry no sensitive data.
- [ ] If using Spring Batch Integration, protocol metadata is preserved rather than replacing `ChunkRequest`/`ChunkResponse` with custom payloads.
- [ ] Manager/worker adapters preserve correlation and reply routes across the broker; verified with round-trip tests.
- [ ] Replies are validated against both correlation and execution/work identity; completion transitions happen atomically once.
- [ ] Timeouts, late/duplicate/orphan reply handling, registry cleanup, and persistence (if custom protocol requires restart) are implemented.
- [ ] Bounded retries/redelivery policies, transaction-aligned ACKs, and idempotent writers are in place.
- [ ] Replies route cleanly to owning managers when multiple jobs/managers share a broker.
- [ ] Broker/worker authentication, tenant authorization, and PII scrubbing in headers, logs, and DLQs are enforced.
- [ ] Metrics track in-flight counts, reply latency, timeouts, correlation misses, duplicates, and target data reconciliation.
- [ ] Tested against worker/manager crashes, missing headers, execution mismatches, out-of-order replies, retries, and restarts.

**Key takeaway:** **Correlation ID answers "which request is this reply for?"**, not "was the business record applied exactly once?". In distributed Spring Batch, you must **preserve protocol metadata across middleware, verify matching executions, tolerate late/duplicate replies, and enforce separate idempotency on business effects**. Reliable scalability comes from combining message routing, transactions, `JobRepository`, retry/restart, and real-broker testing—not from a UUID header alone.
