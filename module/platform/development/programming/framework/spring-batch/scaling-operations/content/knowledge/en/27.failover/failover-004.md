# Broker Restart and Redelivery

In a distributed Spring Batch system, the message broker may have to **restart** due to upgrades, process crashes, power loss, leader failover, or infrastructure incidents. When the broker returns, some messages may be **redelivered**, some requests remain queued, some replies arrive late, and some publish/ACK operations stay in an **unconfirmed state**. Specifically, a worker may have **already committed business data** before the broker disconnected. Therefore, the goal is not trying to prevent every redelivery, but **recovering under control, losing no work, and never duplicating business effects**.

This lesson belongs to the **Failover** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module focuses on scaling Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and appropriate distributed models, while measuring bottlenecks, ensuring thread safety, managing retry/restart, operating jobs, and choosing architectures based on real resource constraints. Here, we focus on **broker restarts and redelivery** across **remote chunking**, **remote partitioning**, and request–reply messaging flows.

> **Core principle:** redelivery is expected behavior in reliable messaging, not necessarily an application bug. **A message delivered twice does not mean a business effect may be applied twice.** A correct system must tolerate having processed work without sending an ACK in time, having committed without delivering a reply, or having published without receiving a publisher confirm.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **broker restart**, **worker crash**, **network partition**, **broker failover**, and **manager restart**.
2. Explain **ready**, **delivered/unacked**, **acknowledged**, **requeued**, and **dead-lettered** states in an ACK-based queue model.
3. Distinguish **durable queue**, **persistent message**, **publisher confirm**, and **consumer acknowledgment**, along with the limits of each mechanism.
4. Trace the paths of `ChunkRequest`/`ChunkResponse` and `StepExecutionRequest`/reply during broker interruptions.
5. Explain why **DB commit and broker ACK are not atomic** without a coordinated transaction protocol.
6. Design workers using **business keys**, unique constraints, transactional outbox, and idempotent processing to prevent duplicates.
7. Handle **late, duplicate, missing, or old-`JobExecution`** replies without miscorrelating requests.
8. Configure retry/redelivery limits, backoff, dead-letter/quarantine, and poison message handling.
9. Write broker-restart test scenarios at controlled checkpoints and reconcile data before and after incidents.
10. Measure backlog, redeliveries, unacked counts, oldest message age, reply timeouts, and recovery time.

**Running scenario:** the manager sends chunks of 200 transactions over RabbitMQ to four workers. Each worker computes results and writes to PostgreSQL. The broker restarts while 40 requests remain in flight, including several chunks already committed by workers but not yet ACKed. Once the broker comes back online, workers may receive some chunks **a second time**. The goal is to ensure the final output contains exactly one record per `(batchKey, transactionId)` with accurate values, and Spring Batch never reports job success while any chunk lacks a valid outcome.

## 2. Broker Restart Does Not Mean Every Message Redelivers

When a broker restarts, each message may be in a different state. Recovery outcomes depend on broker type, queue/topic type, durability settings, publish timing, ACK state, retention, replication, and client configuration.

| State Before Restart | Possible Post-Restart Behavior | What Must Be Verified |
| --- | --- | --- |
| Publish not yet completed | No message on broker, or unknown outcome | Publisher confirms, deduplicated retries |
| Accepted and durably stored by broker, still **ready** | Can continue being delivered after recovery | Storage, queue durability, retention |
| Delivered to consumer, **unACKed** | May be requeued/redelivered when old connection drops | Broker ACK/recovery policy, poison handling |
| ACKed and ACK durably processed by broker | Normally not redelivered from that delivery | Did the ACK truly reach the broker before the crash? |
| ACK sent, connection died, outcome unknown | May redeliver because broker never received ACK | Worker idempotency |
| Already moved to DLQ or TTL expired | Does not automatically return to request queue like a normal message | DLQ/retention/replay policy |
| Reply published, manager hasn't received it | Reply may persist, be lost, or redeliver | Reply destination durability and correlation |

**Do not infer** that "broker back online means all messages rerun" or "broker back online means every ACKed message is definitely gone." Inspect infrastructure state and test against the specific broker and adapter you run.

### Incidents Commonly Lumped Together

- **Planned restart:** broker closes connections gracefully; consumers/publishers reconnect.
- **Abrupt crash:** broker dies before flushing messages or ACKs to disk.
- **Leader failover:** leader node dies, replica becomes leader; brief interruption and replication-governed replay may occur.
- **Network partition:** broker stays alive, while workers/manager do not know whether ACKs/confirms arrived.
- **Worker crash:** broker keeps running, while unACKed deliveries from that worker return to the queue.
- **Manager crash:** workers may finish requests while the manager loses its in-RAM reply tracking state.

Resilience design must account for **both transaction outcome ambiguity** and **message durability**.

## 3. Remote Chunking Flow During a Broker Interruption

In **remote chunking**, the manager owns the `ItemReader`, reads items, and constructs `ChunkRequest`s. Workers receive chunks, run `ItemProcessor`/`ItemWriter`, and return `ChunkResponse`s. Request and reply paths may use separate queues/destinations.

~~~mermaid
flowchart LR
    subgraph Manager["Manager JVM"]
        RD["ItemReader"]
        MS["Remote chunk manager"]
        MI["Reply input"]
        RD --> MS
        MI --> MS
    end
    subgraph Broker["Broker"]
        RQ[("Request queue")]
        PQ[("Reply queue")]
    end
    subgraph Workers["Worker JVMs"]
        W["Processor + Writer"]
        DB[("Business DB")]
        W --> DB
    end
    MS -->|"ChunkRequest"| RQ
    RQ -->|"Delivery/redelivery"| W
    W -->|"ChunkResponse"| PQ
    PQ --> MI
~~~

A broker restart can sever both the **request path** and the **reply path**. Even when the **business DB has committed**, the manager may not have received the response. Therefore, checking only that the request queue is empty is insufficient.

### Questions You Must Answer After an Incident

1. Which requests did the manager publish successfully?
2. Which requests were durably persisted by the broker?
3. Which workers received requests and whether they committed to the DB?
4. Which requests remain unACKed and eligible for redelivery?
5. Did workers emit `ChunkResponse`s, and are those replies still on the broker?
6. Did the manager correlate and record responses for the right execution/sequence?
7. Are stale messages from an earlier `JobExecution` still lingering across a restart?

**Difference from remote partitioning:** remote partitioning delegates **reading partition slices** to workers, typically dispatching `StepExecution` requests; remote chunking sends **already-read items** by chunk. Replay units and checkpoint storage differ, though idempotent business effects remain equally mandatory.

## 4. Four Guarantees That Must Never Be Conflated

| Layer | Meaning | What It Does Not Guarantee Automatically |
| --- | --- | --- |
| **Durable queue/destination** | Queue definition survives a broker restart per the broker contract | That every message in the queue is persistent |
| **Persistent message** | Producer asks the broker to persist the message when supported by queue/topic | That the producer knows the publish was saved |
| **Publisher confirm** | Broker confirms the publish per configured mode | That a worker processed it, DB committed, or manager got the reply |
| **Consumer ACK** | Consumer notifies broker that a delivery was handled per policy | That the business DB and reply were written atomically |

To protect **both requests and replies**, inspect **topology and message attributes** in **both directions**. A non-durable reply queue can vanish on broker restart even when the request queue survives. Persistent messages placed in a non-durable queue likewise do not keep the queue alive across restarts.

**Note:** even when durable queues, persistent messages, and publisher confirms are all properly configured, **duplicate deliveries** can still occur. These features improve reliability against **message loss under the broker contract**; they do not create exactly-once business processing.

### Durability Choices in RabbitMQ

Common RabbitMQ concepts include:

- **Durable queue**: queue metadata is persisted and survives routine broker restarts.
- **Persistent delivery mode**: messages are published requesting persistence; actual durability still depends on broker storage and queue type.
- **Publisher confirms**: producer learns the broker confirmed a publish.
- **Manual consumer ACK**: broker considers a delivery finished only upon receiving ACK; if the connection/channel drops before ACK, the message can be requeued.
- **Quorum queue**: queue type with its own replication/leader election mechanics; failover and delivery-limit behavior must be tested for your version and policy.

**Do not treat `autoAck=true` as safe for critical workloads:** the broker can mark a request consumed upon delivery before the worker commits to the DB.

## 5. Delivery State Machine

For an ACK-based queue, the lifecycle can be modeled as:

~~~mermaid
stateDiagram-v2
    [*] --> READY: publish accepted
    READY --> DELIVERED: broker delivers to consumer
    DELIVERED --> ACKED: broker receives ACK
    DELIVERED --> REQUEUED: nack/reject requeue or connection loss
    REQUEUED --> DELIVERED: redelivery
    DELIVERED --> DEAD_LETTERED: reject/limit policy
    READY --> EXPIRED: TTL/retention
    ACKED --> [*]
    DEAD_LETTERED --> [*]
    EXPIRED --> [*]
~~~

This is a **conceptual model**, not a literal state enum or a claim that every broker follows identical transitions. Some systems use **offsets/consumer groups** rather than per-delivery ACKs like RabbitMQ.

### Ready, Unacked, and Redelivered Are Not Three Separate Queues

- **Ready:** messages available to deliver to consumers.
- **Unacked:** deliveries sent to consumers for which the broker has not yet recorded an ACK.
- **Redelivered:** messages re-sent by the broker after a prior delivery did not complete per policy.

The sum `ready + unacked` indicates work sitting in the queue or in-flight at sampling time. It **does not** represent all logical operations, because unpublished requests, pending replies, DLQ items, or DB-committed-but-unrecorded manager items may also exist.

**Do not use a `redelivered` flag alone to decide whether to skip processing:** the flag reflects a previous delivery attempt, not whether the business transaction committed. Conversely, its absence does not prove a business item was never processed via a different request.

## 6. Typical Broker Restart and Redelivery Sequence

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant B as Broker
    participant A as Worker A
    participant D as Business DB
    participant C as Worker B
    M->>B: Publish chunk C42
    B->>A: Deliver C42 (unacked)
    A->>D: Commit C42 outcome
    Note over B: Broker restart / connection lost
    B--xA: ACK unconfirmed
    Note over B: Recover durable queue/messages
    B->>C: Redeliver C42
    C->>D: Write using idempotency key
    D-->>C: Same outcome already present / dedup
    C->>B: ACK per protocol
    C->>B: Publish corresponding reply
    B->>M: Reply C42
~~~

This diagram depicts **one possibility**. Exact ordering between ACK and reply publishing depends on integration adapters and transaction configuration; the broker may or may not have received the ACK, and the producer may have received a confirm or lost connection first. **There is no default ACID transaction spanning the DB, request queue, reply queue, and `JobRepository`.**

The hardest problem lies in the **window where outcome cannot be determined**:

~~~text
Worker: DB COMMIT succeeds
Worker: sends ACK
Broker: restarts while ACK is in transit
Worker: receives no definitive signal
Broker comes back: may redeliver the request
~~~

The right behavior is that the new worker **may reprocess the request**, while previously applied business effects are **detected and not wrongly duplicated**.

## 7. Failure-Timing Decision Matrix

| Failure Point | Possible Business DB State | Possible Request State | Safe Recovery |
| --- | --- | --- | --- |
| Before broker accepts publish | No outcome yet | Message absent or publish outcome unknown | Publisher retry with stable business key |
| Broker accepted request, not yet delivered | No outcome yet | Ready if durably persisted | Continue delivery after recovery |
| Worker received, hasn't started write | Uncommitted | Unacked, may requeue | Redelivery and process from scratch |
| Worker mid-DB transaction | Committed or rolled back depending on exact instant | Unacked, connection may drop | Check DB outcome + idempotency |
| Worker committed, before ACK | **Outcome already exists** | May requeue/redeliver | Business-key dedup, emit proper reply |
| Worker ACKed, before sending reply | Outcome already exists | Request likely removed from queue | Reply reliability/timeout/reconcile |
| Worker sent reply, no confirm yet | Outcome already exists | Reply may or may not exist | Controlled publish retry, manager reply dedup |
| Reply persisted, manager hasn't received | Outcome already exists | Reply may sit ready/unacked | Consumer reconnect, proper correlation |
| Manager matched reply, reply ACK lost | Outcome already exists | Reply may redeliver | Do not increment completion twice |

**This table does not promise every broker recovers identically.** It highlights what to test and which evidence to collect.

## 8. RabbitMQ: ACK, NACK, and Redelivery After Reconnect

In RabbitMQ/AMQP, deliveries carry a `deliveryTag` scoped to a **specific channel**. ACKs use that tag and channel; once the old channel/connection closes during a broker restart, **never reuse an old `deliveryTag` on a new channel**.

- `basicAck(deliveryTag, false)`: confirms the delivery on the current channel.
- `basicNack(deliveryTag, false, true)`: requests requeuing if policy permits.
- `basicReject(deliveryTag, false)` or `basicNack(..., false)`: does not requeue; may route to a dead-letter exchange if configured, or drop per broker policy.
- **Auto ACK:** the broker marks delivery complete immediately upon dispatch, eliminating redelivery if the worker dies post-receipt.

With Spring AMQP/Spring Integration, the **listener container** can manage ACKs according to transaction/acknowledge mode. **Never invoke `basicAck` manually inside a handler** if the container already owns ACKs under another setting; doing so causes double-acks or channel errors.

### Do Not Confuse Redelivery with "Order Preservation"

After requeuing, a broker can reinsert a message into a position affected by active consumers, priorities, prefetch, and contention. With multiple workers, **never depend on completion order**. If per-account serialization is needed, pick an ordered owner/partition key or serialize by business key.

### Quorum Queues and Delivery Limits

Quorum queues implement specific protections and delivery-count/delivery-limit rules. When a message repeatedly requeues, it can **hit the redelivery limit** and be dead-lettered or handled per queue policy. Exact defaults and delivery-count headers depend on RabbitMQ version and deployment config. Verify your deployment's policy instead of assuming infinite redeliveries.

Never convert a queue from classic to quorum mid-incident without a migration/durability plan; queue type is not an attribute you can change ad-hoc without data impact.

## 9. JMS and Kafka: Do Not Apply AMQP Terms Mechanically

Other messaging systems share recovery goals but operate with different primitives:

| Technology | Progress Unit | On Broker/Consumer Restart | Watch Out For |
| --- | --- | --- | --- |
| RabbitMQ | Per-channel delivery ACK/NACK | UnACKed messages can redeliver per policy | Queue durability, persistence, confirms, prefetch |
| JMS provider | Provider-defined ACK or transacted session | Unfinished persistent messages can redeliver | `JMSRedelivered`, delivery count, transaction/consumer config |
| Kafka | Offset within partition and consumer group | Records past **committed offset** can be re-read if offset wasn't committed or commit is uncertain | Offset commit is not atomic with an external DB without coordination |

**Kafka has no per-message `basicAck` like RabbitMQ.** Consumers read records by partition/offset; writing DB results and committing offsets are two separate operations when using independent resources. If the DB commits before the offset commits, consumer restarts can reprocess the record. If the offset commits before the DB write, business effects can be lost.

Kafka's transactional APIs provide guarantees for **Kafka-internal** read/write pipelines under specific configurations and contracts, yet **do not automatically make an external PostgreSQL transaction atomic**. For Spring Batch remote chunking over a Kafka bridge, explicitly specify request/reply, partition/key, and offset semantics—never assume an AMQP-like protocol just by swapping queue names.

Similarly, JMS persistent delivery and transacted sessions do not cover the business DB unless transaction coordination is properly configured.

## 10. When Should a Worker ACK?

No single ACK setting fits every system, yet a general business principle holds: **never acknowledge delivery completion until the required effect is durably recoverable**.

### ACK Before DB Commit: Risk of Lost Work

~~~text
Worker receives request R
Worker immediately ACKs R
Broker removes/marks delivery complete
Worker crashes before DB COMMIT

No request remains to redeliver from that delivery.
Business DB holds no outcome.
~~~

### ACK After DB Commit: Risk of Duplicates, Which Can Be Guarded

~~~text
Worker receives request R
Worker COMMITs DB
Worker sends ACK R
ACK fails to reach broker due to network drop
Broker redelivers R

New worker detects business effect already exists,
skips applying it a second time, and replies per protocol.
~~~

**Post-commit ACK is not magic**: in remote chunking, the manager still expects a reply. A worker could ACK the request and die before publishing the reply. To make **reply intent** recoverable, use a **transactional outbox** or a publish/reply/recovery mechanism guaranteed by your framework and adapter contract under test.

### Proper Boundaries Go Beyond ACK Alone

Design all four boundaries:

1. **Business effect**: did the DB commit?
2. **Request delivery**: does the broker still consider the message unACKed?
3. **Reply intent/transport**: is there durable evidence to construct and send the response?
4. **Manager state**: is the response correlated to the right `JobExecution`/`StepExecution`?

Without a global transaction, the design must accept **windows of ambiguity** and recover via replay, idempotency, outboxes, and reconciliation.

## 11. Defining the Right Idempotency Key

A request may be redelivered by the broker as the original message, or the manager may generate a **brand-new request** to reprocess the same data upon restart. Therefore:

- Broker **Message ID** is not a business key; republishing can assign a new ID.
- **Correlation ID** pairs a request with a reply; a retried request may carry a new correlation ID.
- **Chunk sequence** can shift if reader/chunk boundaries change on restart.
- **JobExecution ID** changes across restarts of the same `JobInstance`.
- **Worker hostname** or thread ID does not identify a business operation.

The deduplication key must reflect the **logical effect**, for example:

~~~text
batchKey       = daily-settlement-2026-11-26
transactionId  = tx-1001
operationType  = normalize

idempotencyKey = (batchKey, transactionId, operationType)
~~~

When `tx-1001` arrives via a redelivered old request or a fresh request from manager replay, the sink recognizes **the exact same logical operation**.

### Do Not Equate "Same Key" with "Same Content"

If a new request carries the same business key with a different `amount`, snapshot, or rule version, silently running `ON CONFLICT DO NOTHING` masks inconsistencies. Persist a `payloadHash`/rule version and **fail or quarantine** if a duplicate key carries mismatched values.

## 12. PostgreSQL Example: Writing Outcomes and Deduping in One Transaction

Suppose each transaction normalizes into one outcome and optionally emits an event. Use a **business operation ledger** alongside output tables:

~~~sql
CREATE TABLE applied_operation (
    batch_key      VARCHAR(100) NOT NULL,
    operation_id   VARCHAR(160) NOT NULL,
    payload_hash   VARCHAR(128) NOT NULL,
    PRIMARY KEY (batch_key, operation_id)
);

CREATE TABLE normalized_sale (
    batch_key      VARCHAR(100) NOT NULL,
    transaction_id VARCHAR(100) NOT NULL,
    net_amount     NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (batch_key, transaction_id)
);

CREATE TABLE outbox_event (
    event_id       VARCHAR(200) PRIMARY KEY,
    batch_key      VARCHAR(100) NOT NULL,
    transaction_id VARCHAR(100) NOT NULL,
    payload        JSONB NOT NULL,
    state          VARCHAR(20) NOT NULL DEFAULT 'NEW'
);
~~~

Within the **same business DB transaction**, per item:

~~~text
1. Attempt INSERT into applied_operation(batch_key, operation_id, payload_hash).
2. If INSERT succeeds: write normalized_sale and outbox_event.
3. If operation already exists: verify existing payload_hash matches.
   - Duplicate and identical: do not reapply effect.
   - Duplicate with mismatch: FAIL and investigate data/snapshot.
4. COMMIT ledger + output + outbox together.
5. Only after a clear commit outcome, handle ACK/request reply per protocol.
~~~

Operation-level SQL example:

~~~sql
-- Runs INSIDE the transaction of the same business resource.
INSERT INTO applied_operation(batch_key, operation_id, payload_hash)
VALUES (:batchKey, :operationId, :payloadHash)
ON CONFLICT (batch_key, operation_id) DO NOTHING
RETURNING operation_id;
~~~

If one row returns, this is a new operation and the transaction proceeds to write the business effect; if no row returns, **read and verify the stored `payload_hash`** before skipping. Perform business writes inside the **same transaction** so everything rolls back if an error happens after inserting the ledger row.

The unique constraint arbitrates when two workers receive the same operation due to redelivery. Never run `SELECT COUNT(*)` prior to `INSERT` in a separate transaction: two workers can both see zero rows and apply the effect twice.

### Working Within a Chunk

Keep the ledger and writer inside the **chunk transaction** if that matches your business boundary; when one item error rolls back the chunk, those ledger inserts roll back too. If retry/skip is configured, test interactions with transactions and `ItemStream` checkpoints. Never assume a processor runs only once; items can be reprocessed before or after rollback.

## 13. Transactional Outbox for Replies or Emitted Events

If a worker commits to the business DB and a broker restart blocks **sending the reply**, a stronger pattern persists the **intent to publish** in the same transaction as the business effect:

~~~mermaid
flowchart TD
    R["Worker receives request"] --> T["Business DB transaction"]
    T --> B["Write outcome + dedup ledger"]
    B --> O["Write reply/event outbox"]
    O --> C["DB COMMIT"]
    C --> P["Independent outbox publisher"]
    P --> Q[("Broker reply destination")]
    Q --> M["Manager correlates result"]
~~~

The outbox publisher can retry when the broker is unavailable. Every **outbox event ID** must be stable for the **logical message** it represents. The publisher must also tolerate:

~~~text
publish reply succeeds
broker accepts message
publisher crashes before marking outbox SENT
publisher restarts and republishes the same reply
~~~

Consequently, **duplicate replies can appear**; the manager must correlate properly and never record a chunk complete twice. An outbox closes the gap of **"DB committed, no evidence left to publish,"** though it does not by itself guarantee downstream exactly-once.

### Special Note for Spring Batch Integration

A `ChunkResponse` or `StepExecution` result carries **protocol structure, sequence numbers, and execution metadata** expected by Spring Batch. When using an outbox for replies, preserve and reconstruct the **exact framework message protocol**—never substitute an arbitrary JSON `{"status":"SUCCESS"}`. Adapting the integration flow to your exact library version may be required; verify in a real test environment first.

A **new** request for the same business operations may expect a reply under a **new correlation** once the ledger recognizes the data is already complete. Deduplicating business effects **must not suppress replying to a new request**. Distinguish **operation completed** from **request reply satisfied**.

## 14. Broker Restart and Lost, Duplicate, or Late Replies

The reply path can also suffer a broker restart. Consider three scenarios:

### A. Reply Fails to Publish

Worker commits, then the reply adapter throws an error. If the application ACKs the request and forgets the reply, the manager stalls/times out. You need **publish retries**, an outbox, or a durable reconciliation/restart path.

### B. Reply Published, Confirm Never Reached Worker

The worker cannot tell whether the broker stored the reply. If it retries publishing, the manager may receive **two replies**. Never count `SUCCESS` replies blindly to double-increment counters or mark two requests done.

### C. Reply from Previous JobExecution Arrives After Manager Restart

Example:

~~~text
JobInstance = settlement-2026-11-26
JobExecution 845: dispatches request R42
Broker restarts; reply R42 hasn't arrived
Manager restarts -> JobExecution 846
Old reply from 845 finally arrives
~~~

Manager 846 must never mistake reply 845 as a valid response for a different request merely because both share `chunkSequence=42`. Preserve **execution/correlation metadata** and Spring Batch Integration's contract. For custom RPCs, validate `jobExecutionId`, `stepExecutionId`, request attempt, and logical work before accepting.

**Never purge the entire reply queue during recovery** before classifying stale vs. valid replies and reconciling outcomes. Purging can erase proof of committed requests.

## 15. Remote Chunking vs. Remote Partitioning Recover Differently

| Aspect | Remote Chunking | Remote Partitioning |
| --- | --- | --- |
| Dispatched unit | Chunks of items read by manager | Command to run a worker `StepExecution`/partition |
| Does worker have an `ItemReader`? | Typically **no** | **Yes**; reads assigned slice |
| Where reader checkpoint lives | Usually on manager | In worker `StepExecution` in `JobRepository` |
| Broker restart causes | Chunk requests/replies may redeliver/timeout | Partition dispatch/replies may repeat/timeout |
| Replay protection | Per-item business key, request correlation/reply handling | Stable partition mapping + checkpoints + idempotent writer |
| Special risk | Chunk committed while reply lost; re-chunking on restart | Two workers running the same partition if old owner hasn't stopped |

### Risk of Two Workers on One Partition

In remote partitioning, the manager must not re-dispatch partition P7 to Worker B while Worker A **might still be running** after a network partition. A broker restart or timeout does not prove A stopped. If both A and B write concurrently, unique business keys curb duplicates, yet **conflicting writes** or non-idempotent side effects can still happen.

Architecture-dependent safeguards:

1. Use a shared `JobRepository` with accurate `StepExecution` states/identities.
2. Enforce **ownership/lease** checks before reassigning.
3. Enforce **fencing tokens/versions** at the sink when an old writer must be blocked.
4. Keep worker checkpoints and source snapshots fixed on restart.
5. Never directly edit `JobRepository` to force `COMPLETED` or rerun an uncertain partition.

In remote chunking, the manager tracks `ChunkRequest`/`ChunkResponse`, reader state, and protocol outcomes—never create a separate `StepExecution` per chunk as if it were remote partitioning.

## 16. Spring Batch Integration: Replies and Correlation Must Stay Intact

When using `RemoteChunkingManagerStepBuilder` and `RemoteChunkingWorkerBuilder`, the framework expects **responses matching its requests**. Internal Spring Integration channels are not broker queues:

~~~java
@Bean
MessageChannel managerRequests() {
    return new DirectChannel();
}

@Bean
MessageChannel managerReplies() {
    return new DirectChannel();
}

@Bean
MessageChannel workerRequests() {
    return new DirectChannel();
}

@Bean
MessageChannel workerReplies() {
    return new DirectChannel();
}
~~~

Actual wiring path:

~~~text
MANAGER:
  RemoteChunkingManagerStepBuilder
    .outputChannel(managerRequests)
    .inputChannel(managerReplies)

  managerRequests -> broker request outbound adapter
  broker reply inbound adapter -> managerReplies

WORKER:
  broker request inbound adapter -> workerRequests
  RemoteChunkingWorkerBuilder
    .inputChannel(workerRequests)
    .outputChannel(workerReplies)
  workerReplies -> broker reply outbound adapter
~~~

**What to verify on broker restart:**

- Do inbound/outbound adapters **reconnect, redeclare topology, and resubscribe** properly?
- Do request/reply messages use appropriate **delivery modes and queue durability**?
- Do payloads and headers required by `ChunkRequest`/`ChunkResponse` survive converters intact?
- Do workers route replies to the **right manager** when multiple `JobExecution`s run concurrently?
- When the manager restarts, are stale replies classified rather than miscorrelated?

**Never replace the framework payload with a raw `String "SUCCESS"`.** Spring Batch correlation can depend on sequence/execution metadata inside both payload and headers depending on version; a standalone `correlationId` header does not necessarily replace the full protocol.

## 17. Broker Reconnect: A Live Consumer Isn't Guaranteed to Be Working

After a broker restart, a client may reconnect at the TCP layer yet still fail to:

- Redeclare queues/exchanges/bindings per topology.
- Re-register consumers/subscriptions.
- Restore publisher confirm mode.
- Apply compatible converters/header mappers.
- Attach the right reply routing key/destination.
- Restore required prefetch and ACK modes.

Hence **healthy TCP connectivity** is insufficient. You need a **functional readiness check**: can a valid test request be published, received by a worker, replied to, and correlated by the manager—without unintended business data mutations?

When reconnecting creates a new channel, old delivery tags and old channel consumer state are invalid. Never store an old `Channel` object in a singleton and keep reusing it post-failover. Rely on client/adapter lifecycle and recovery mechanisms configured for your deployment.

### Do Not Let Reconnect Storms Overload the Recovering Broker

When many managers and workers drop simultaneously, they can reconnect and retry publishes all at once. Use **backoff with jitter**, cap connections/consumers, and monitor connection churn. Never run tight zero-delay retry loops on worker threads.

## 18. Prefetch, Ordering, and Backpressure When Backlog Returns

Once the broker recovers, ready messages can surge while consumers catch up. With a high prefetch setting, one worker can hold many **unacked** deliveries in memory waiting on the DB, starving idle peer workers.

Example:

~~~text
Request backlog after restart: 10,000 chunks
Worker consumer threads:        4
Prefetch per consumer:          50
Chunk size per execution:       200 items

Many deliveries can sit at a consumer before finishing.
This does not mean 4 * 50 chunks commit to the DB in parallel.
~~~

**Prefetch** throttles unACKed deliveries at the consumer; **concurrency** sets active worker threads; **chunk size** governs items per request/transaction per contract. These three numbers are not interchangeable.

Post-restart:

1. Measure request queue `ready`, `unacked`, oldest age, and redelivery rate.
2. Measure active workers, DB connection waits, and commit latency.
3. Avoid scaling consumers/concurrency unboundedly and exhausting DB pools.
4. Bound in-flight publishes and retry backlogs to avoid request inflation.
5. Never assume redelivery preserves order; enforce constraints by business key.

**A durable broker queue is not a substitute for backpressure.** Queues keep growing if the manager publishes faster than aggregate worker capacity right after recovery.

## 19. Retries, Poison Messages, and Dead-Lettering After Restart

Not every redelivered message should retry forever. If a chunk carries permanently invalid data, the broker can loop endlessly redelivering that chunk and stall the queue.

| Error Type | Example | Recommended Policy |
| --- | --- | --- |
| Transient broker/network | Broker briefly unavailable, reconnecting | Bounded retry/backoff, no busy spinning |
| Transient DB | Short deadlock/timeout | Transactional chunk retry, exponential backoff |
| Permanent data | Invalid schema, missing business ID | Monitored quarantine/DLQ, no infinite requeue |
| Incompatible deployment | Manager/worker serializer mismatch | Stop consumer, fix version; prevent retry storm |
| Valid duplicate request | DB already holds same business operation | Verify payload hash, skip effect, still send reply |
| Duplicate key **with different content** | Same transaction ID, different amount | Fail/alert; never overwrite to hide error |
| Unknown outcome | DB commit may have succeeded, reply/ACK lost | Idempotency + reconciliation, never assume unprocessed |

### DLQ Is Not a COMPLETED State

A message dead-lettered after exhausting retries **does not mean** its data succeeded. In remote chunking, the manager may still wait for `ChunkResponse`; when a request lands in the DLQ without a response, the job must fail/timeout per contract. In remote partitioning, the manager must detect partitions missing outcomes.

Configure:

- **Bounded retry/redelivery counts** matched to error types and SLAs.
- **Backoff and jitter** so workers do not retry in lockstep after broker restart.
- **DLQ/quarantine** retaining enough context to trace request, job, and business keys without leaking PII.
- **Replay procedures** with authorization, immutable snapshots, and idempotency.
- **Alerts** on DLQ depth, oldest age, retry counts, and impacted `JobExecution`s.

Never `purge` request, reply, or DLQ queues just to clear dashboards before knowing business status. Purging can destroy the only messages needed to recover the job.

## 20. JobRepository and Restarts Do Not Solve Lost Messages Alone

`JobRepository` stores `JobInstance`, `JobExecution`, `StepExecution`, and `ExecutionContext`. It lets Spring Batch evaluate progress and restarts per step contract, but **does not turn the broker queue into DB transaction storage**.

When restarting the manager after a broker restart:

1. Determine whether it is the **same `JobInstance`** or a new job via identifying `JobParameters`.
2. Keep **snapshot/input, partition mapping, and business rule version** stable.
3. Inspect which `StepExecution`s are `COMPLETED`, `FAILED`, `STARTED`, or `UNKNOWN`.
4. Check whether old requests/replies still sit on the broker and who owns them.
5. Never allow two workers on the same partition if the old worker might still run.
6. Rely on sink idempotency so chunk/record replays stay safe.
7. Report job success only after **all required outcomes** are recorded by the framework and business data reconciles cleanly.

### Metadata Can Lag Behind the Business DB

Suppose a worker commits to the business DB and disconnects before sending its reply or updating `JobRepository`. Metadata may show the chunk incomplete even though output exists. Never hand-edit metadata tables to `COMPLETED` just because you spotted some rows. Instead, **preserve the recovery protocol and reconcile** so the framework completes safely.

When metadata and business DB live in separate resources/transactions, explicitly test **"business DB committed, metadata update failed."** Do not assume worker `@Transactional` wraps both databases and the broker.

## 21. Measuring Correctness: Reconcile Business Keys, Not Just Queue Depth

Suppose a batch expects 1,000,000 transactions, and after the broker restarts the request queue shows 0 messages. That **does not prove** all items succeeded; requests could have been ACKed pre-commit, expired, dead-lettered, or misrouted.

Given `staged_sale` holding the input snapshot and `normalized_sale` holding outputs:

~~~sql
-- Expected inputs missing an output.
SELECT s.transaction_id
FROM staged_sale AS s
LEFT JOIN normalized_sale AS n
  ON n.batch_key = s.batch_key
 AND n.transaction_id = s.transaction_id
WHERE s.batch_key = :batchKey
  AND n.transaction_id IS NULL;

-- Outputs not belonging to the snapshot.
SELECT n.transaction_id
FROM normalized_sale AS n
LEFT JOIN staged_sale AS s
  ON s.batch_key = n.batch_key
 AND s.transaction_id = n.transaction_id
WHERE n.batch_key = :batchKey
  AND s.transaction_id IS NULL;
~~~

Combine these with:

- Checking **business values** per rule version, not only `COUNT(*)`.
- Aggregating by tenant, date, partition, and legitimately skipped/filtered items.
- Checking `source_hash`/`payload_hash` to catch replays with differing content.
- Checking DLQ/unacked/reply backlogs and requests awaiting outcomes.
- Checking external non-DB side effects, outbox lag, and consumer deduplication.

**When business rules permit skipping/filtering**, define expected output sets using those rules with explicit audits. Never assume every input always yields one output.

## 22. Controlled Broker Restart Test Scenarios

Run tests against a **real broker or equivalent infrastructure setup**; plain `DirectChannel` tests cannot simulate durability, ACKs, or redelivery.

### Setup

1. Create an immutable data snapshot with a fixed `batchKey` and unique business keys.
2. Declare request/reply destinations with proper durability/persistence.
3. Connect manager + at least two workers using manual or container-managed ACKs per design.
4. Capture `JobExecutionId`, `StepExecutionId`, logical work IDs, request correlations, and business keys.
5. Add **latches/barriers** in the worker to pause precisely before commit, after commit, or before reply publish.
6. Retain DB and broker data volumes across restarts **within the same test run**.

### Test Matrix

| Test | Injection Point | Required Verification |
| --- | --- | --- |
| A. Restart while request is ready | Publish confirmed, no worker received yet | Message survives and delivers per durability contract |
| B. Restart while consumer is unacked | Worker received, pre-commit | Redelivery or explicit failure, no lost effect |
| C. Restart post-DB commit, pre-ACK | Worker committed and paused before ACK | Redelivery creates zero duplicate business effects |
| D. ACK reached broker pre-restart | Worker ACKed successfully | Delivery is not blindly reprocessed |
| E. Lost publisher confirm | Publish may be saved, confirm dropped | Retry produces zero duplicate logical effects |
| F. Restart post-reply publish, pre-manager receive | Durable reply sits ready | Manager receives and correlates accurately |
| G. Duplicate/late reply | Worker republishes after ambiguous confirm | Completion counter is not double-incremented |
| H. Two concurrent managers | Shared broker, overlapping sequences | Reply routing never crosses jobs/executions |
| I. Poison request | Worker repeatedly fails payload | Bounded retry, DLQ/alert, never fake `COMPLETED` |
| J. Manager restart after broker recovery | Requests/replies persist from prior run | Same `JobInstance` restarts and reconciles fully |

### Latch Helper to Hit Exact Fault Windows

~~~java
final class BrokerRestartProbe {
    final CountDownLatch beforeBusinessCommit =
            new CountDownLatch(1);
    final CountDownLatch allowBusinessCommit =
            new CountDownLatch(1);
    final CountDownLatch afterBusinessCommit =
            new CountDownLatch(1);
    final CountDownLatch allowReply =
            new CountDownLatch(1);

    void pauseBeforeCommit() throws InterruptedException {
        beforeBusinessCommit.countDown();
        if (!allowBusinessCommit.await(20, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Timeout before commit");
        }
    }

    void pauseBeforeReplyAfterVerifiedCommit()
            throws InterruptedException {
        // Call ONLY AFTER the business transaction has truly COMMITTED.
        afterBusinessCommit.countDown();
        if (!allowReply.await(20, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Timeout before reply");
        }
    }
}
~~~

The test harness waits on `afterBusinessCommit`, verifies the DB commit externally, then restarts the broker or cuts the network at the exact window. **Never call `afterBusinessCommit.countDown()` right after `writer.write()` inside an still-open transaction**; that does not prove commit occurred.

Testing caveat: **restarting a process/container over the same storage** differs from **deleting and recreating a fresh broker**. If the test harness wipes volumes, lost messages demonstrate storage destruction—not durability failure across restarts.

## 23. Spring Batch Integration Test After Broker Recovery

A convincing integration test validates both **metadata** and **business output**:

1. Run remote chunking across multiple chunks, pausing one chunk after DB commit.
2. Restart the broker while the worker still withholds its ACK/reply at the target probe point.
3. Let the broker and adapters reconnect without changing `batchKey` or the snapshot.
4. Observe redelivery and reply correlation (without asserting a hardcoded redelivery count across all setups).
5. Verify business output has exact per-business-key records, accurate values, and no duplicated side effects.
6. Verify `JobExecution`/`StepExecution` report accurate status; if incomplete, status must be **`FAILED`/timeout or actionable** per contract, never faked success.
7. If manager restart is needed, restart the same `JobInstance` using durable metadata.
8. Verify zero unresolved orphan messages remain in reply/DLQ queues for that batch.

**ID-dedup unit tests do not replace broker integration tests**, and mock-ACK integration tests do not replace **process crash tests**. For critical production workloads, test planned broker restarts, broker `SIGKILL`, network cuts, and leader failovers (if clustered).

### Why `Thread.sleep` Is Not Enough

A test using `Thread.sleep(500)` before restarting the broker cannot guarantee a request actually sits in **unacked** state or that the DB committed. Use `CountDownLatch`, post-transaction hooks, metrics, and direct broker state confirmation prior to injection. Only that reliably reproduces the ambiguity window.

## 24. Monitoring and Alerting After Broker Restart

| Metric / Signal | What It Shows | When Abnormal |
| --- | --- | --- |
| Broker uptime / leader changes | Did broker restart or fail over? | Multiple flips in a short window |
| Connection / channel churn | Are clients reconnecting steadily? | Reconnect storms, lost consumer subscriptions |
| Request queue ready | Undelivered messages | Sustained growth post-recovery |
| Request queue unacked | UnACKed deliveries | Climbing without draining, stalled worker/slow DB |
| Redelivery count / rate | Re-sent requests | Post-restart spike, retry storm |
| Reply queue depth / oldest age | Is manager consuming replies in time? | Aged replies left unconsumed |
| Publisher confirm latency / timeouts | Are producers receiving confirms? | Many ambiguous publish outcomes |
| DLQ depth / oldest age | Failed messages needing intervention | Any new poison messages |
| In-flight chunks / partitions | How many outcomes is manager awaiting? | Continuously rising or stuck long-term |
| `StepExecution` status | Which partitions are `FAILED`/`UNKNOWN`/`STARTED`? | Restart stalled or prolonged states |
| DB commit / rollback / duplicate counts | Is worker reprocessing safe? | Content-mismatched duplicates, rising rollbacks |
| Business reconciliation mismatch | Any missing, duplicate, or wrong outputs? | Never certify job until resolved |

**Never attach per-message correlation IDs as metric tags** across millions of requests; store them in traces/logs with proper retention and access controls, while aggregating metrics by job, step, error class, and infrastructure layer.

A practical recovery metric to track:

~~~text
recovery_time =
    timestamp when system can process and reconcile steadily
    - timestamp when broker interruption began
~~~

**Broker healthy** does not equal **batch recovered**. Measure broker startup time, consumer reconnect time, backlog drain, time until manager collects all replies, and business output reconciliation duration.

## 25. Runbook Immediately After a Broker Restart

When alerted to a broker restart or rising request redeliveries:

1. **Contain:** record broker stop/recovery timestamps, affected cluster/node, queues/topics, and impacted manager/worker deployments.
2. **Verify broker durability:** confirm topology exists, storage/replicas are healthy, request/reply destinations match, and no queue changed type or TTL.
3. **Verify connectivity:** confirm client reconnect/resubscribe, consumer counts, publisher confirms, routing keys, and converter/header mappings.
4. **Measure backlog:** inspect ready/unacked counts, oldest age, redelivery rate, DLQ depth, reply latency, and manager in-flight count.
5. **Inspect `JobRepository`:** find which `JobExecution`/`StepExecution` records are `RUNNING`, `FAILED`, or `UNKNOWN`; check whether any partitions/workers are genuinely active.
6. **Identify ambiguous outcomes:** isolate requests that may have committed to DB without ACK/reply vs. requests showing no execution evidence.
7. **Reconcile business DB:** verify business keys, values, source snapshot, and outbox/side effects—never rely solely on queue depth.
8. **Throttle replay:** cap consumers, prefetch, publish retries, and DB pools to avoid a retry storm right as the broker comes up.
9. **Recover per protocol:** fix routing/adapter or data issues, handle DLQs safely, restart the right `JobInstance` when appropriate, and avoid double-dispatching while old workers remain active.
10. **Confirm completion:** verify Spring Batch metadata reaches a valid state, business data reconciles, and no orphan/stale messages require intervention.
11. **Close incident:** document root cause, recovery time, metrics, reproduction tests, and operational improvements.

**Never purge queues/DLQs, delete committed output data, or manually flip `StepExecution` to `COMPLETED`** just to clear alerts. Those actions hide missing data or trigger double side effects.

## 26. Common Design Mistakes

| Symptom | Typical Root Cause | Fix |
| --- | --- | --- |
| Broker restart drops requests | Non-durable queue, non-persistent message, unconfirmed publishes | Fix durability and publisher confirms, verify with tests |
| Worker committed yet request reran | Lost ACK, consumer reconnect, or broker redelivery | Business-key idempotency; stop treating redelivery as an anomaly |
| Duplicate data after restart | Writer uses additive updates or wrong key | Transactional dedup ledger + unique constraints |
| Reply queue empty while manager waits | Lost reply, misrouting, ACKed by wrong consumer | Audit reply destination/correlation, reconcile |
| Broker receives reply twice | Publisher lost confirm and retried | Manager deduplicates replies per protocol |
| Worker fails to reconnect though broker healthy | Broken listener subscription/adapter lifecycle | End-to-end health/readiness, recovery config |
| Messages redeliver continuously | Poison payload or perpetual worker rollback | Bounded retry, DLQ, and alerting |
| Ready queue drains yet outputs missing | Early auto-ACK, TTL expiry, or buggy writer | Fix ACK policy, reconcile DB, inspect DLQ |
| Unacked queue stays huge | High prefetch, slow DB or workers | Lower prefetch/concurrency, fix bottleneck |
| Two workers run same partition | Re-dispatched while old owner stayed alive | Lease/fencing/ownership + `JobRepository` |
| Manager restart miscorrelates old reply | Relied solely on chunk sequence without execution ID | Preserve protocol/correlation, filter stale replies |
| Kafka consumer replays on restart | DB committed before offset commit | Idempotent sink, aligned offset/transaction policy |
| Job `COMPLETED` yet double-charged | Side effect lacked idempotency | External API operation keys, outbox/dedup |
| Unknown outcome post-broker failover | Missing logs, confirms, ledger, or correlation | Tracing, publish/reply metrics, reconciliation |

## 27. End-of-Lesson Lab

**Lab exercise:** build a Spring Batch remote chunking setup where the manager reads 20,000 records from an immutable snapshot with chunk size 200, two workers, and a RabbitMQ broker with request/reply destinations. The writer uses key `(batchKey, transactionId)` plus content-conflict detection.

Execute in sequence:

1. **Baseline:** run cleanly and verify full outputs and valid replies.
2. **Durability:** publish requests then restart the broker before workers consume; compare queue/persistence/confirm setups.
3. **Unacked redelivery:** pause a worker post-receive and pre-commit, restart the broker, and verify recovery.
4. **Commit–ACK gap:** pause post-DB commit and pre-ACK/reply, restart the broker; replay must not increase business effects.
5. **Reply gap:** worker commits and reply is blocked; verify manager timeout/restart and clean recovery.
6. **Poison message:** inject one schema-invalid item; verify bounded retries, DLQ routing, job status, and runbook.
7. **Multiple consumers:** scale workers from 2 to 4; inspect prefetch, redelivery, ordering, and concurrency.
8. **Manager restart:** restart the same `JobInstance` with requests in-flight; verify snapshot and idempotency hold.
9. **Intentional misconfiguration:** enable auto-ACK and kill a worker pre-DB commit to observe lost-work risk.
10. **Load test:** measure broker recovery time, queue drain, DB pool usage, reply latency, and total job duration.

### Production Implementation Checklist

- [ ] Clearly distinguished broker restart, broker failover, worker crash, manager crash, and network partition.
- [ ] Request **and reply** destinations have SLA-appropriate durability/persistence verified by integration tests.
- [ ] Producers use publisher confirms and handle ambiguous publish states with safe retries.
- [ ] Consumer ACK/transaction policies never confirm work before durable outcome evidence exists.
- [ ] Never assumed DB commit, request ACK, reply publish, and manager match share one transaction.
- [ ] Workers are idempotent on stable business keys and detect mismatched-content duplicates.
- [ ] Where needed, an outbox guards replies/events and the manager tolerates duplicate replies.
- [ ] Spring Batch Integration correlation/sequence/`JobExecution` metadata survives converters and adapters intact.
- [ ] Retry caps, backoff/jitter, DLQs, quarantine, and explicit replay policies are configured.
- [ ] Readiness checks test end-to-end health post-reconnect rather than TCP reachability alone.
- [ ] Prefetch, worker concurrency, in-flight requests, and DB/API capacity are bounded.
- [ ] Tested restarts at ready, unacked, post-commit, pre-reply, and manager-restart checkpoints.
- [ ] Input/output reconciliation plus `JobRepository`/side-effect checks run before certifying job success.
- [ ] Runbooks and dashboards cover redeliveries, ACKs, publisher confirms, backlogs, reply timeouts, and recovery time.

**Key takeaway:** During a broker restart, **redelivery is a normal recovery mechanism**, not proof of whether a worker committed. Distributed Spring Batch must protect the entire chain: **publish → durable transport → worker transaction → ACK/reply → manager correlation → `JobRepository`**. Broker durability lowers message-loss risk; **idempotent business effects, immutable input snapshots, protocol-compliant retry/restart, and reconciliation** are what keep final results trustworthy when components fail at different instants.
