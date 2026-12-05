# Worker Reply Channel

In Spring Batch **remote chunking**, the manager reads items, creates `ChunkRequest`s, and sends them through middleware. A worker receives a chunk, processes/writes the data, and emits a **response** through a **reply channel** so the manager knows the outcome of the request it sent. If a worker writes successfully yet fails to emit the reply, or emits the reply yet the manager fails to receive it, the work may have produced business side effects while the manager's view remains indeterminate. Thus, the reply channel is part of the **work completion protocol**, not merely a message pipe.

This lesson belongs to the **Distributed Messaging** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module focuses on scaling Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and distributed models, while measuring bottlenecks, preserving thread safety, handling retry/restart, operating jobs, and selecting architectures for actual resources. This topic dives into **the role, configuration, routing, durability, correlation, error handling, and observability of the worker reply channel**.

> **Keep this in mind first:** `workerReplies` is where the worker **outputs results from the integration flow inside the worker application**; it does not automatically become a broker queue. For a manager in another JVM to receive replies, you need an **outbound adapter from the worker to middleware** and an **inbound adapter from middleware to the manager's input channel**, with compatible payloads and metadata.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the path **manager request → broker → worker → reply channel → broker → manager reply input** in Spring Batch Integration.
2. Distinguish the worker's `outputChannel`, the **broker reply destination**, and the manager's `inputChannel`.
3. Build a remote chunking skeleton on Java 17+/Spring Batch 5.x using `RemoteChunkingWorkerBuilder` and `RemoteChunkingManagerStepBuilder`.
4. Understand why replies must preserve proper **protocol metadata/correlation**, rather than just sending a `SUCCESS` flag.
5. Distinguish **DB commit, request ACK, reply publish, publisher confirm, and manager receipt of the reply**.
6. Evaluate direct/async reply channels, durable broker queues, consumer routing, timeouts, retries, and duplicates.
7. Prevent workers from hanging or jobs from falsely reporting success when replies are lost, late, misrouted, or from the wrong execution.
8. Test end-to-end with a real broker, post-commit worker failures, duplicate/out-of-order replies, manager restarts, and business output reconciliation.
9. Establish metrics, alerts, and runbooks for incidents along the reply path.

**Running scenario:** a settlement job processes one million transactions. The manager reads the source and dispatches 200-item chunks to RabbitMQ/JMS or supported middleware; four workers process/write into PostgreSQL. At times, a worker commits 200 items yet loses connection to the reply broker immediately afterward. The manager must never treat those 200 items as "never processed"; upon replay, the writer must prevent duplicate writes and replies must match the right requests.

## 2. Three Concepts Often Lumped Together as "Reply Channel"

| Component | Where It Lives | Who Writes / Reads | Nature |
| --- | --- | --- | --- |
| **Worker output channel** (e.g., `workerReplies`) | Spring Integration inside the worker app | Remote chunk worker flow **sends** responses here; outbound adapter **consumes** | `MessageChannel`, typically an **in-JVM** connector |
| **Reply queue/topic/destination** (e.g., `batch.chunk.replies`) | Middleware/message broker | Worker outbound adapter **publishes**; manager inbound adapter **consumes** | Transport infrastructure; durable or non-durable depending on config |
| **Manager input channel** (e.g., `managerReplies`) | Spring Integration inside the manager app | Manager inbound adapter **pushes** replies here; manager step/gateway **receives** | `MessageChannel` feeding replies back into Spring Batch aggregation logic |

These three components must be wired in the exact direction. Simply declaring:

~~~java
@Bean
MessageChannel workerReplies() {
    return new DirectChannel();
}
~~~

**does not mean** the worker sent a single byte over the network. By default, `DirectChannel` dispatches messages to an in-process subscriber on the calling thread (if subscribed)—it does not create a broker queue, provides no cross-JVM durability, and throws an error if no valid subscriber exists.

### Path of a Reply

~~~mermaid
flowchart LR
    subgraph Manager["Manager JVM"]
        MS["Remote chunk manager step"]
        MQ["managerRequests"]
        MR["managerReplies"]
    end
    subgraph Broker["Middleware"]
        RQ[("Request queue")]
        PQ[("Reply queue")]
    end
    subgraph Worker["Worker JVM"]
        WR["workerRequests"]
        WF["Remote chunk worker flow"]
        WP["workerReplies"]
    end
    MS --> MQ
    MQ -->|"request outbound adapter"| RQ
    RQ -->|"worker inbound adapter"| WR
    WR --> WF
    WF --> WP
    WP -->|"reply outbound adapter"| PQ
    PQ -->|"manager inbound adapter"| MR
    MR --> MS
~~~

If you omit **`workerReplies → reply outbound adapter → reply queue`**, the worker builds responses that never reach the manager. If you omit **`reply queue → manager inbound adapter → managerReplies`**, the broker holds responses while the manager waits forever.

## 3. What Does the Reply Channel Do in Remote Chunking?

In remote chunking, the manager is typically responsible for:

- Using `ItemReader` to read the source.
- Grouping items into chunks and sending processing requests.
- Tracking requests awaiting results per Spring Batch Integration's protocol.
- Receiving `ChunkResponse`s, aggregating contributions/status or errors, and driving job progress.
- Managing read metadata/checkpoints and appropriate `StepExecution` status.

The worker is typically responsible for:

- Receiving a `ChunkRequest` containing items already read by the manager.
- Invoking `ItemProcessor` and `ItemWriter` within the configured flow/transaction.
- Returning a `ChunkResponse` or raising protocol errors rather than emitting an arbitrary custom message.
- Not re-reading the entire source from scratch unless the architecture explicitly defines a snapshot reference.

In **remote partitioning**, by contrast, a worker has its own **worker StepExecution**, reads its assigned data slice, and returns the partition/`StepExecution` outcome to the manager. Both models can have reply channels, yet **payload types, granularity, and completion criteria differ**.

| Criterion | Remote Chunking | Remote Partitioning |
| --- | --- | --- |
| Work dispatched by manager | Chunk containing already-read items | Partition/`StepExecution` with `ExecutionContext` |
| Does worker read source data? | Typically no | Yes, reads its assigned slice |
| Reply tied to | `ChunkRequest`/chunk sequence or protocol metadata | Partition execution/`StepExecution` |
| Impact of lost reply | Manager cannot determine chunk outcome | Manager cannot determine worker step outcome |
| Replay capability | May reprocess already-written items | Can restart worker step/partition |

**Do not** use a remote chunking flow's reply channel to send a custom `StepExecution` and expect the manager to correlate it properly. Preserve the exact contract required by your Spring Batch Integration version.

## 4. Request/Reply Cycle Seen from the Worker

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant B as Request broker
    participant W as Worker
    participant DB as Business DB
    participant R as Reply broker
    M->>B: ChunkRequest / protocol identity
    B->>W: Deliver chunk
    W->>W: Processor + Writer
    W->>DB: Commit or roll back
    DB-->>W: DB outcome
    W->>R: Publish ChunkResponse
    R-->>W: Publisher confirmation, if configured
    R->>M: Deliver response
    M->>M: Match reply and update step
~~~

**This diagram only shows logical milestones.** Request broker ACK, reply publish, publisher confirm, and DB commit can occur in different orders depending on adapters, transactions, and acknowledgement policies. **There is no default single ACID transaction spanning the DB, both message destinations, and `JobRepository`.**

A healthy sequence should demonstrate that:

1. The worker receives a **valid** request and decodes the schema/protocol cleanly.
2. Processor/writer completes per transaction policy without letting failed outcomes pass as success.
3. The worker builds a **response matching the request**, including the correlation/sequence the manager expects.
4. The reply is published to **the right destination** with appropriate durability.
5. The manager receives and matches the exact response without confusing it with another request.
6. Batch metadata and business output are reconciled before declaring the whole pipeline complete.

## 5. Reply Contract: Do Not Just Send "SUCCESS"

Spring Batch Integration uses types such as `ChunkRequest` and `ChunkResponse` for remote chunking. The protocol payload carries fields needed to correlate results, update step contributions, and report errors. **Exact wire format depends on version and serializer**, so never replace framework responses with an ad-hoc string or custom JSON unless you are rewriting the entire protocol.

To visualize the fields that **play a role** in a reply, consider an **illustrative-only** business envelope, **not the official `ChunkResponse`**:

~~~json
{
  "protocolVersion": 1,
  "correlationId": "c0b2b8e2-9a85-46a7-a21e-a9c7b8309ae7",
  "jobExecutionId": 845,
  "stepExecutionId": 1092,
  "logicalChunkId": "batch-20261126/chunk-42",
  "attempt": 1,
  "status": "SUCCEEDED",
  "processedItems": 200
}
~~~

**Meaning of the illustrative fields:**

- `correlationId`: identifies the request/reply exchange.
- `jobExecutionId`/`stepExecutionId`: helps reject replies from other runs.
- `logicalChunkId`: identifies the logical slice of work, useful during replay.
- `attempt`: distinguishes send attempts if the protocol uses per-attempt identity.
- `status`: reflects outcome per processing contract.
- `processedItems`: item count under a consistent counting rule; does not replace DB reconciliation.

In Spring Batch remote chunking, part of the corresponding metadata may live **inside the payload** instead of a `correlationId` header, or follow framework `sequence`/execution metadata. **Preserve required payloads/headers intact** across outbound and inbound adapters. Never assume universal header names across all transports.

### Easily Confused Identifiers

| Identifier | Purpose | Replaces Correlation? | Prevents Duplicate Writes? |
| --- | --- | --- | --- |
| Broker message ID | Identifies a single message per broker/producer | Not by default | No |
| Request/reply correlation | Matches a response to a request | Yes, that is its exact role | **No** |
| Chunk sequence | Ordering/chunk identity in protocol | Only when framework provides sufficient namespacing | Not stable for every record across restarts |
| StepExecution ID | Step execution run | Insufficient to distinguish chunks within one step | No |
| Trace ID | Links logs/spans across a distributed flow | No: may span multiple requests | No |
| Business/idempotency key | Identifies one business side effect | Does not replace request/reply protocol | **Yes**, when the sink enforces deduplication |

**Example:** a request with correlation A wrote `tx-1001`; because reply A was lost, the manager issues request B containing `tx-1001` again with correlation B. Two different correlations, yet **the same business operation**. The writer must deduplicate by `(batchKey, transactionId)`, not by A/B.

## 6. Building the Worker Skeleton with `outputChannel`

Example for **Spring Batch Integration 5.x + Java 17+**, showing Spring Integration beans in the worker application. The configuration intentionally separates **internal channels** from **broker adapters** to clarify responsibilities:

~~~java
@Configuration
class WorkerChunkingConfiguration {
    @Bean
    MessageChannel workerRequests() {
        return new DirectChannel();
    }

    @Bean
    MessageChannel workerReplies() {
        return new DirectChannel();
    }

    @Bean
    IntegrationFlow workerChunkFlow(
            @Qualifier("workerRequests") MessageChannel requests,
            @Qualifier("workerReplies") MessageChannel replies,
            ItemProcessor<SaleInput, SaleOutput> processor,
            ItemWriter<SaleOutput> writer) {

        return new RemoteChunkingWorkerBuilder<SaleInput, SaleOutput>()
                .itemProcessor(processor)
                .itemWriter(writer)
                .inputChannel(requests)
                .outputChannel(replies)
                .build();
    }
}
~~~

`SaleInput`, `SaleOutput`, `processor`, and `writer` are business components implemented separately. You need **Spring Batch Integration**, Spring Integration, and middleware adapter dependencies compatible with your project version.

In the example, `.outputChannel(replies)` **only configures the reply target inside the worker JVM**. You still need an **integration flow sending messages from `workerReplies` to the broker**. Workers must not fabricate a `Message<SomeCustomResponse>` replacing the payload emitted by `RemoteChunkingWorkerBuilder`.

### Wiring Model Illustration

~~~text
workerRequests: MessageChannel
  <- broker inbound adapter (request queue)
  <- serialized ChunkRequest

RemoteChunkingWorkerBuilder
  inputChannel(workerRequests)
  itemProcessor(...)
  itemWriter(...)
  outputChannel(workerReplies)

workerReplies: MessageChannel
  -> broker outbound adapter (reply destination)
  -> serialized ChunkResponse + required headers
~~~

**Common mistake:** configuring `workerReplies` as a `QueueChannel` with no subscriber/poller forwarding messages to the broker leaves responses **trapped inside the local JVM queue** (until capacity fills or the JVM exits). Likewise, `ExecutorChannel` does not make responses durable; it merely changes in-JVM dispatching.

## 7. Corresponding Manager Reply-Receiving Skeleton

On the manager, `inputChannel` acts as the **entry point for replies arriving from the broker**:

~~~java
@Configuration
class ManagerChunkingConfiguration {
    @Bean
    MessageChannel managerRequests() {
        return new DirectChannel();
    }

    @Bean
    MessageChannel managerReplies() {
        return new DirectChannel();
    }

    @Bean
    Step remoteChunkManagerStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ItemReader<SaleInput> reader,
            @Qualifier("managerRequests") MessageChannel requests,
            @Qualifier("managerReplies") MessageChannel replies) {

        return new RemoteChunkingManagerStepBuilder<SaleInput, SaleOutput>(
                "remoteChunkManagerStep", jobRepository)
                .chunk(200, transactionManager)
                .reader(reader)
                .outputChannel(requests)
                .inputChannel(replies)
                .build();
    }
}
~~~

`managerRequests` must connect to a **request outbound adapter**. `managerReplies` must be fed by a **reply inbound adapter**. If both channels are merely declared without real bridges, manager and worker on separate machines will never communicate.

**Version note:** Spring Batch Integration 4.x, 5.x, and later branches may differ in builder signatures, transaction components, or container types. This code is an **educational skeleton**—cross-check your pinned artifact APIs and run integration tests before production use. Do not treat putting all beans in **the same** application context as a complete remote deployment model.

## 8. Connecting `workerReplies` to the Broker: Mandatory Decisions

Consider a message broker with request destination `batch.chunk.requests` and reply destination `batch.chunk.replies`:

~~~text
MANAGER
  outputChannel(managerRequests)
    -> outbound adapter -> batch.chunk.requests

WORKER
  inbound adapter(batch.chunk.requests) -> inputChannel(workerRequests)
  outputChannel(workerReplies) -> outbound adapter(batch.chunk.replies)

MANAGER
  inbound adapter(batch.chunk.replies) -> inputChannel(managerReplies)
~~~

To configure adapters properly, you must answer:

1. **Destination:** which queue/topic does the worker publish replies to? Does it use `replyTo` from the request or a fixed destination?
2. **Routing key/binding:** how does the broker route replies to the exact waiting manager?
3. **Serialization:** which `ChunkResponse`, payload type, version, and headers does the converter preserve?
4. **Durability:** do reply messages and queues/topics survive broker restarts? Are TTL/retention long enough?
5. **Publish acknowledgment:** how does the worker know the broker accepted the reply? When publisher confirm is missing, what is the outcome?
6. **Consumer ACK:** when does the manager inbound adapter ACK a reply, especially if the handler throws?
7. **Concurrency:** are multiple manager consumers sharing one reply queue? Could replies hit the wrong consumer?
8. **Failure path:** when a reply cannot be published, what policy governs worker/broker retries, DLQ, or error reporting?

### Do Not Confuse `replyTo` with `correlationId`

`replyTo` is **where to send the reply**; `correlationId` **matches the reply to the request**. Many requests can share a reply destination yet need distinct correlations. One request can also be retried with a different reply address after a restart. **Both routing and correlation must be right.**

## 9. Choosing Channel Types in Spring Integration

| Channel | Typical Behavior | Suitable on Reply Path? | Watch Out For |
| --- | --- | --- | --- |
| `DirectChannel` | Synchronous dispatch to in-process subscriber | Common between worker flow and outbound adapter | Publisher bears downstream errors/latency directly on its call stack |
| `ExecutorChannel` | Offloads dispatch to an executor asynchronously | Useful when decoupling threads intentionally | Transaction/exception context does not automatically cross threads; executor needs bounded queue |
| `QueueChannel` | Buffers messages in a queue for a poller | Usable with explicit poller | Internal queue is not durable by itself; bounded capacity and polling latency |
| `PublishSubscribeChannel` | Broadcasts to multiple subscribers | Usually **unsuitable** for primary response fan-out | Can accidentally emit duplicate replies for the same chunk |

**Starter recommendation:** use `DirectChannel` as the internal flow channel when semantics fit, letting the broker adapter handle transport and persistence. Only add an asynchronous boundary when measurements prove a benefit and you have controlled **ordering, transactions, shutdown, and retries**.

### Risks of Switching to `ExecutorChannel`

Suppose a worker commits the DB and then hands the response to an `ExecutorChannel` backed by an internal queue. The send call returns into the JVM queue before the outbound publish task actually runs. If the JVM dies in that window, **the reply is lost even though the DB committed**. Place durability/recovery in the right spot or rely on replay-safe business effects and manager timeout/reconciliation.

Never take an in-memory `QueueChannel` and call it a "durable reply queue"; if durable messaging is required, design on reliable storage/broker infrastructure and crash-test it for real.

## 10. Broker Reply Destination: Shared Queue or Dedicated?

When one manager runs one job, a fixed reply queue can be simple. With **multiple concurrent managers or `JobExecution`s**, routing design gets trickier.

| Destination Model | Pros | Risks |
| --- | --- | --- |
| Shared reply queue | Few queues, simple setup | Competing consumers can steal another manager's reply; correlation alone does not fix routing |
| Per-manager-instance queue | Clean routing; each manager receives its own replies | Requires lifecycle management, cleanup, handling node loss/failover |
| Per-job/execution destination | Easy isolation and tracing | Many destinations to clean up; stale reply management |
| Topic + selector/routing key | Can dispatch by manager/execution tags | Broker/adapter-dependent; must avoid broadcasts or misses |

**Critical design bug:** two managers A and B consume from one queue as competing consumers. The broker delivers A's reply to B. If B fails to find the correlation and **ACKs and drops it**, A times out even though the worker finished. **Adding a correlation ID alone does not guarantee replies reach the right manager**; use proper broker queues/destinations, selectors, or routing contracts.

If using temporary per-process reply queues, decide what happens when a manager JVM dies. Deleting a temporary reply queue can drop replies for already-committed chunks. Choose durability/lifecycle based on restart contracts, not initial setup convenience.

## 11. Headers and Payloads Must Survive Both Adapter Directions

A Spring Integration message has a **payload** and **headers**. When a worker receives a broker request and returns a response, adapters may:

- Map `correlationId`, `replyTo`, message properties, or application headers.
- Serialize payloads via converters (JSON, Java serialization, Avro/Protobuf if supported by contract).
- Transform types or strip headers outside an allowlist.
- Assign a new broker message ID when publishing a **new** reply.

| Transport | Metadata Usually Inspected | What Not to Assume |
| --- | --- | --- |
| RabbitMQ/AMQP | Reply routing, `correlationId`, `replyTo`, header mapping, content type | Broker automatically knows which job a `ChunkResponse` belongs to |
| JMS | `JMSReplyTo`, `JMSCorrelationID`, selectors, and `JMSMessageID` | Reply `JMSMessageID` automatically equals request ID |
| Kafka | Reply topic, record headers/key, and consumer routing | Record key automatically serves as correlation ID |
| Spring Integration | `MessageHeaders` and framework payload contract | A `MessageChannel` object can serialize and work in another JVM |

**Important for Spring Batch Integration:** do not invent an arbitrary header to replace metadata the framework uses for `ChunkRequest`/`ChunkResponse`. Correlation may live in the payload, headers, or both depending on version. Test end-to-end across **actual production adapters** and keep compatible fields intact.

### Note on `MessageHeaders.REPLY_CHANNEL`

In an internal flow, the reply channel header can hold a `MessageChannel` reference. That is an **in-JVM object**, not a network address. Never serialize the raw Java object and send it to another worker. Use destination/queue/topic names or broker reply-to mechanisms supported by adapters and the framework.

### Security Rules

- Broker authentication/authorization must restrict workers to publishing only to valid reply destinations.
- Never blindly trust a `replyTo` sent by an unauthorized source; it can redirect data to out-of-scope queues.
- Never place passwords, tokens, PII, or sensitive data into correlation IDs/headers or logs.
- Message converters/deserializers must restrict valid classes/schemas; **never arbitrarily deserialize objects from an untrusted broker**.
- Configure encryption, network ACLs, and tenant permissions matching response contents and metadata.

## 12. Worker State When Replying Successfully

A worker replies **after** processing a chunk, yet that does not mean surrounding systems observe the same outcome simultaneously.

~~~text
T1 Worker receives request chunk-42
T2 Worker runs processor
T3 Worker writes DB
T4 DB commit succeeds
T5 Worker emits response into workerReplies
T6 Outbound adapter publishes reply
T7 Broker confirms publish, if publisher confirms enabled
T8 Manager inbound adapter receives response
T9 Manager matches response and updates progress
~~~

**These milestones are an analytical model, not a guaranteed default ACK and transaction ordering.** The real concern is that the system can crash **in any gap between two milestones**.

| State | Possible Business Outcome | Required Action |
| --- | --- | --- |
| Crashes before DB commit | Transaction uncommitted or rolled back | Redelivery/retry per request delivery policy |
| DB commits then crashes before T5/T6 | Data written, no reply sent | Idempotent writer, replay/reconciliation |
| Publishes reply without confirmation | Broker may or may not have received it | Treat outcome as **uncertain**, avoid fake success |
| Broker holds reply, manager offline | DB committed, manager unaware | Reply durability/recovery or replay-safe restart |
| Manager receives reply twice | DB may have committed only once | Deduplicate/match per protocol, never double-count state |

**Request ACK and reply publish are two separate streams.** ACKing too early risks losing requests mid-processing; ACKing too late risks redelivery after DB commit. No single config fits all brokers/transactions; prove behavior with failure injection.

## 13. Chunk Processing Failures: What Does the Worker Send to the Reply Channel?

A remote chunk worker must never fabricate a fake `ChunkResponse(SUCCESS)` on failure. Depending on the builder, fault-tolerance policy, and integration adapter, an exception may yield a **protocol-compliant failure response** or fail message delivery so middleware retries/redelivers. **Verify the exact behavior of your running version.**

Error categories:

| Failure | Examples | Handling |
| --- | --- | --- |
| Transient DB/broker | Temporary timeout, connection drop | Bounded retries with backoff; never drop requests |
| Permanent data | Malformed payload schema, invalid amount | Return failure per protocol or monitored quarantine; no infinite retries |
| Serializer error | Worker cannot deserialize request or reply | Halt/alert, route to DLQ per policy, fix version/converter |
| Cannot publish reply | Reply broker down, bad routing key | Never assume chunk completed; retry publish per contract |
| Ambiguous outcome | DB committed yet reply was lost | Business idempotency and reconciliation |
| AuthN/AuthZ error | Worker lacks permission to publish reply | Fix config/ACLs, never silently drop |

### Failure Replies Are Also Outcomes to Track

If a worker reports a valid failure to the manager, the manager can transition the step/job to `FAILED` per protocol. If the worker **fails to send any response at all**, the manager keeps waiting until timeout or another failure detector fires. **Never equate "no reply" with "failure reply received."**

**Never write `catch (Exception e) { return SUCCESS; }`**, never manually edit batch metadata to mask errors, and never treat an unmonitored dead-letter queue as a trash bin. Every DLQ message must trace back to a request/job and business outcome.

## 14. Hardest Scenario: Committed Yet Reply Lost

Suppose a request carries 200 transactions:

~~~text
Manager sends chunk C42
Worker 1 receives C42
Worker 1 writes and COMMITS 200 results to DB
Worker 1 crashes before reply reaches manager
Broker may redeliver C42, or manager replays after timeout/restart
Worker 2 receives the same business operations again
~~~

If the writer runs `balance = balance + amount`, replaying the request adds the balance **twice**. If the writer enforces a unique key on `(batch_key, transaction_id)` and writes **deterministic** values, replays do not duplicate result rows.

PostgreSQL example:

~~~sql
CREATE TABLE normalized_transaction (
    batch_key      VARCHAR(100) NOT NULL,
    transaction_id VARCHAR(100) NOT NULL,
    net_amount     NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (batch_key, transaction_id)
);

INSERT INTO normalized_transaction(
    batch_key, transaction_id, net_amount)
VALUES (:batchKey, :transactionId, :netAmount)
ON CONFLICT (batch_key, transaction_id)
DO UPDATE SET net_amount = EXCLUDED.net_amount;
~~~

UPSERT prevents **two rows with the same key**, yet if a retry recomputes a different `netAmount` because exchange rates or rules changed, `DO UPDATE` can mask errors. For strict invariants, pin snapshot/rule versions, store checksums, and **fail when conflicting values mismatch**. If operations debit money, send emails, or emit events, use **downstream idempotency keys** or a transactional outbox/dedup; a unique key on a normalized table alone does not guard all side effects.

### Reply Path Does Not Replace Exactly-Once

- Correlation ID: identifies which request a reply belongs to.
- Durable reply queue: lowers risk of lost replies during broker/consumer outages.
- Publisher confirms: confirms broker accepted the publish under broker contract.
- Database unique keys/idempotency: prevents duplicate business effects on reprocessing.

**No single component guarantees end-to-end exactly-once** across manager, broker, worker, and business DB.

## 15. Duplicate, Late, and Out-of-Order Replies

Three cases must be handled separately:

1. **Out-of-order:** worker B finishes request B before request A, even though manager sent A first.
2. **Duplicate:** the same reply or result arrives again due to publish retries, broker redelivery, or app logic.
3. **Late/stale:** reply arrives after timeout or from an earlier `JobExecution` after the manager restarted.

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant W1 as Worker 1
    participant W2 as Worker 2
    M->>W1: C1 / request-A
    M->>W2: C2 / request-B
    W2-->>M: reply-B SUCCESS
    W1-->>M: reply-A SUCCESS
    W1-->>M: reply-A SUCCESS (duplicate)
    Note over M: Match B before A, never count A twice
~~~

**Never** match replies by arrival order, `threadName`, or `workerId`. Manager/adapters must preserve correlation/protocol metadata, and completion for one logical request must enforce **never double-counting**.

### When a Reply from an Old Execution Arrives at a New Execution

Suppose a request belonged to `jobExecutionId=845`, and a manager restart created `jobExecutionId=846` under the same JobInstance. A late reply from run 845 must never be treated as a valid response for run 846's waiting request merely because `chunkSequence` matches. Use your Spring Batch version's protocol or full identity/namespacing in custom protocols.

If no active waiter exists for the message, apply an **orphan/stale reply** policy: log with correlation, verify business outcome, ACK/route/DLQ per contract. Never feed that reply into another waiting request just to "avoid timeouts."

## 16. Timeouts and Managing Pending Replies

A manager can have many requests awaiting replies. If a worker hangs or replies misroute, the pending list grows. A timeout is **a signal that the outcome is unconfirmed**, not proof the worker never committed.

~~~text
T0: manager publishes chunk-42
T1: worker commits DB
T2: worker publishes reply yet broker is temporarily slow
T3: manager times out, marks outcome unknown
T4: chunk-42's reply finally arrives
T5: app classifies late reply and reconciles, never assigns blindly
~~~

### An Illustrative State Machine

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> SENT: publish request
    SENT --> SUCCEEDED: valid success reply
    SENT --> FAILED: valid failure reply
    SENT --> TIMED_OUT: reply timeout
    TIMED_OUT --> RECONCILING: unknown outcome
    RECONCILING --> RETRYING: replay safe
    RECONCILING --> SUCCEEDED: business outcome verified
    RETRYING --> SENT: retry request
~~~

This is a **conceptual model**, not Spring Batch's built-in enum states. The framework maintains its own state mechanics; if you add a custom request registry, provide TTL, cleanup, and persistence when recovery across JVM crashes is needed. An in-RAM `ConcurrentHashMap` does not provide durability.

**In-flight limits** also matter: if the manager publishes faster than workers process, both the request backlog and pending reply count grow. Measure outstanding count, p95/p99 wait times, queue age, and worker throughput; never raise timeouts infinitely just to mask a bottleneck.

## 17. Separating Reply Path Failures from Worker Failures

When a manager stalls, walk step-by-step:

~~~text
1. Did the manager publish the request?
2. Does the broker request queue show deliveries/unacked messages?
3. Did the worker receive and deserialize the chunk?
4. Did processor/writer finish and COMMIT?
5. Did the remote chunk worker flow emit ChunkResponse?
6. Does workerReplies have a subscriber/outbound adapter?
7. Did the outbound adapter publish to the right reply destination?
8. Did the broker accept the reply and route it to the manager?
9. Did the manager inbound adapter deserialize and send it into managerReplies?
10. Did the manager correlate the reply to a pending request?
~~~

**Diagnostic examples:**

| Symptom | First Place to Check | Hidden Risk |
| --- | --- | --- |
| Worker logs "write successful", manager stalls | `workerReplies`, outbound adapter, reply broker | DB committed; retries may write duplicates |
| Reply queue grows, manager receives nothing | Manager inbound adapter, consumer ACLs, converter | Replies exist yet remain uncorrelated |
| Reply queue depth is 0 yet manager times out | Bad routing or another consumer ACKed it | Low queue depth does not prove success |
| Worker receives identical requests repeatedly | Request ACK/redelivery and reply errors | May be valid replay; writer must be idempotent |
| Reply arrived yet manager reports unknown | Correlation/sequence/execution mismatch | Payload or headers were mutated |
| Fails only after rolling deploy | Incompatible schema/serializer | Messages from prior version still queued |
| Fails only with two managers running | Shared reply queue with competing consumers | Replies stolen by the other manager |
| Workers busy, reply broker idle | DB pool/processor bottleneck | Adding reply consumers won't speed processing |

**Never inspect queue depth alone to conclude whether data was processed.** You need correlation logs, `JobRepository`, and business DB results.

## 18. Reply Queue Durability and Transactions

When high fault tolerance is required, clarify these settings for your **specific broker**:

| Property | Operational Question |
| --- | --- |
| Durable destination | Does the reply queue/topic survive a broker restart? |
| Persistent delivery | Are reply messages persisted per broker contract? |
| Publisher confirm/transaction | How does the worker know the broker accepted the publish? |
| Consumer ACK | When does the manager acknowledge processing a reply? |
| Redelivery | Are unacked replies redelivered if a consumer dies? |
| TTL/retention | Could replies expire before the manager recovers? |
| DLQ | Where do poison or undeserializable replies go and who monitors them? |
| Quota/max length | When reply backlog fills up, does the broker block, reject, drop, or overflow? |

A **durable queue with non-persistent messages** may fail durability expectations. Conversely, persistent messages and confirms still **do not** create an automatic distributed transaction with the business DB.

### Be Careful When ACKing Replies

If the manager inbound listener ACKs before the handler receives/correlates the reply, and the JVM dies, the reply can be lost unrecorded by Spring Batch. If ACKing happens after processing yet the handler saved metadata and the ACK fails, the broker may **redeliver the reply**. Test both directions against real adapters and `JobRepository`. Deduplication/tolerance for repeated replies is part of sound design.

## 19. Managing Multiple Workers, Tenants, and Rolling Deployments

One reply destination may receive replies across worker versions, regions, or tenants. You need:

- Versioned **message schemas/serialization** between manager and workers; avoid incompatible deploys leaving replies unreadable.
- Preserved correlation/sequence metadata across converters; never mint new IDs for the same response where the protocol expects preservation.
- Broker ACLs restricting workers to publishing only valid replies; prevent a worker from routing tenant A's reply data into tenant B's destination.
- Message idempotency at the business sink when two workers receive duplicate requests from redelivery.
- No tenant secrets or PII inside reply queue names, message headers, or trace IDs.
- **Draining/rolling over** request/reply queues before incompatible protocol upgrades; inspect lingering messages from older deployments.

### With Multiple Workers, Do You Need Multiple Reply Queues?

**Not necessarily.** Many workers can publish to one reply destination consumed by the owning manager. What matters is **who needs to receive the reply**, not which worker sends it. Reply destination count should reflect manager/protocol routing and ownership, not worker count by default.

### What Happens If a Worker Sends Two Replies?

If a worker retries publishing after missing a publisher confirm, the broker may have accepted the first publish; the second creates a **duplicate reply**. The manager must tolerate this. Never write code saying "if two SUCCESS replies arrive, increment `writeCount` twice."

## 20. Observability: Measuring Both Replies and Business Outcomes

In production, track at least:

| Metric / Signal | Meaning | When to Investigate |
| --- | --- | --- |
| `chunk_requests_sent_total` | Requests sent by manager | Dispatch rate and source reading |
| `worker_chunks_completed_total` | Workers reporting chunk completion | Rising while manager stalls? |
| `worker_reply_publish_total` | Worker reply publish attempts | Publish/confirm failure rate |
| `reply_queue_depth` | Replies sitting in broker | Manager inbound slow or offline |
| `reply_queue_oldest_age` | Age of oldest unconsumed reply | Replies not reaching manager on time |
| `reply_latency_seconds` | Time from request to manager receiving/matching reply | p95/p99 spikes |
| `reply_correlation_miss_total` | Replies matching no pending/protocol entry | Dropped headers, stale replies, bad routing |
| `reply_duplicate_total` | Duplicate replies detected | Publish retries/redeliveries |
| `reply_timeout_total` | Requests exceeding wait deadline | Worker errors, reply broker issues, backlog |
| `worker_redelivery_total` | Chunk requests redelivered | ACK/commit/reply errors or worker crashes |
| `step_status/read/write/rollback` | Actual Spring Batch state | Bad metadata or incomplete runs |
| `business_dedup_conflict_total` | Sink sees duplicate op with mismatched values | Risk to business exactly-once |

**Correlation IDs belong in logs/tracing, not as individual tags on time-series metrics** across millions of requests, which explodes cardinality. Aggregate metrics by job, step, worker, and error type; keep IDs in logs with retention and access controls.

### Suggested Log Record

~~~text
manager SEND          step=settlement corr=req-42 items=200
worker-2 RECEIVE      corr=req-42 attempt=1
worker-2 DB_COMMIT    corr=req-42 count=200
worker-2 REPLY_SEND   corr=req-42 destination=batch.chunk.replies
broker   REPLY_ACCEPT corr=req-42
manager  REPLY_MATCH  corr=req-42 result=SUCCEEDED
~~~

Event names are illustrative; log **at genuinely observed milestones**. Never log `DB_COMMIT` before the transaction commits, and never log `REPLY_ACCEPT` merely because `MessageChannel.send()` returned before the broker confirmed.

## 21. Unit Testing: Checking That the Output Channel Receives Replies

**Never mistake channel unit tests for middleware tests.** Unit tests only verify the integration flow emits the expected response type into the output channel on success; they do not prove the broker routes or stores replies.

A sensible test plan:

1. Configure the worker flow using the corresponding Spring Batch Integration builder.
2. Feed an input message matching the framework's `ChunkRequest` protocol.
3. Attach a **test subscriber/channel** on the output to collect `ChunkResponse`s.
4. Verify items passed through processor/writer and the response holds metadata matching the request.
5. Inject processor/writer failures to verify failure behavior or exception routing per contract.
6. Ensure tests assert **one logical outcome**, without hardcoding exact message counts when frameworks/adapters allow retries.

Example JUnit 5 + Spring Integration **collector** for an output `DirectChannel`:

~~~java
final class ReplyCollector implements MessageHandler {
    private final BlockingQueue<Message<?>> replies =
            new LinkedBlockingQueue<>();

    @Override
    public void handleMessage(Message<?> message) {
        replies.add(message);
    }

    Message<?> next(long timeout, TimeUnit unit)
            throws InterruptedException {
        return replies.poll(timeout, unit);
    }
}

@Test
void directChannelDeliversReplyToSubscriber() throws Exception {
    DirectChannel replies = new DirectChannel();
    ReplyCollector collector = new ReplyCollector();
    replies.subscribe(collector);

    Message<String> sample = MessageBuilder
            .withPayload("illustrative-response")
            .setHeader("correlationId", "req-42")
            .build();
    assertTrue(replies.send(sample));

    Message<?> received = collector.next(1, TimeUnit.SECONDS);
    assertNotNull(received);
    assertEquals("req-42",
            received.getHeaders().get("correlationId"));
}
~~~

This test proves `DirectChannel` delivers an internal message to a subscriber—**it does not prove `RemoteChunkingWorkerBuilder` generates a valid `ChunkResponse`**. To test the real framework, feed a valid `ChunkRequest` through the worker input channel and assert the output carries the framework-supported payload/contract.

## 22. Integration Testing with a Broker: Must-Have Cases

Use a real broker in the test environment (or appropriate Testcontainers), Spring Batch Integration manager/workers, and a test DB. Include these tests:

| Test | Setup | Assertion |
| --- | --- | --- |
| Happy path | Manager sends multiple chunks; workers write and reply | Each chunk completes per protocol; output matches |
| Out-of-order replies | Hold worker A with a latch so B finishes first | Manager matches accurately regardless of order |
| Worker crash before commit | Kill worker container at controlled point | Rollback/recovery matches ACK policy |
| Worker crash after commit before reply | Cut reply adapter or kill at target window | Replay does not duplicate business effects |
| Reply publish failure | Reply broker destination unreachable | Clear failure/timeout; no false `COMPLETED` |
| Reply drops headers | Converter/mapper strips required metadata | Manager refuses blind matching; alerts/mismatch fires |
| Duplicate reply | Broker redelivers or republishes response | Completion not double-counted |
| Stale reply after restart | Deliver prior execution's reply to new manager | Never mis-matched; orphan handled per policy |
| Multiple managers | Two concurrent `JobExecution`s, shared broker | Replies reach only owning manager/selector |
| Reply queue backlog | Pause manager inbound adapter | Durable replies/age/alerts/recovery verified |
| Poison reply | Bad payload schema, deserialization failure | DLQ/error policy and monitoring engage |
| Broker restart | Restart broker with messages in flight | No loss or corruption relative to durability contract |

### Why Use Latches Instead of Sleep?

`Thread.sleep(500)` never guarantees worker A finishes slower than B across busy CI runners. Use `CountDownLatch` or test barriers to pause worker A **before write**, **after commit**, or **before publishing reply**. Once that milestone is observed, release the latch or kill the consumer deterministically. Give every latch a timeout and `finally` block so tests never hang.

### Two Complementary Reconciliations

1. **Business reconciliation:** compare input `(batchKey, transactionId)` sets against output tables and computed values; `COUNT(*)` alone is not enough.
2. **Protocol reconciliation:** compare manager-sent requests against valid matched replies, duplicates/timeouts/orphans, and `StepExecution` status. This catches cases where business output is complete yet the manager missed replies, or where a protocol bug reported success despite missing output.

## 23. Capacity Planning: The Reply Path Can Bottleneck Too

Sometimes processors/writers run fast while the manager's inbound reply adapter lags or the broker reply partition is throttled. Then:

~~~text
Manager sends:     100 chunk/s
Workers finish:    100 chunk/s
Manager receives:   60 reply/s
Reply backlog:     grows ~40 reply/s
~~~

Even when the business DB has persisted everything, the manager can still show many chunks "awaiting reply." Adding more workers in that situation **makes the reply backlog worse**.

| Bottleneck | Symptom | Action |
| --- | --- | --- |
| Worker processor/DB | Request queue grows, reply queue stays low | Tune workers, DB, chunk size |
| Reply outbound adapter | Workers finish yet fail to publish promptly | Inspect network, threads, publisher confirms, retries |
| Reply broker | Reply queue age/latency climbs, high broker I/O | Scale/tune broker per architecture, cap in-flight |
| Manager inbound adapter | Reply queue grows despite finished workers | Check consumer concurrency, deserialization, correlation |
| Manager correlation/state | Replies received yet unmatched | Fix protocol, header mapping, reduce contention |
| JobRepository | Manager slow updating metadata | Inspect DB pool/locks/commits and chunk count |

**Be careful raising consumer concurrency on the reply queue:** if the manager/framework updates response metadata using logic requiring thread safety or ordering, test it thoroughly first. Adding consumers will not fix bad routing or replies that lost their headers.

## 24. Runbook: Workers Send Replies Yet Manager Makes No Progress

When a job stays `RUNNING` abnormally long:

1. **Scope:** identify `JobInstance`/`JobExecution`, manager node, step, broker request/reply destinations, and when the last chunk was sent.
2. **Inspect workers:** are workers receiving chunks, did `ItemWriter` commit, are there exceptions or consumer restarts?
3. **Inspect `workerReplies`:** does the output channel have a subscriber/outbound flow; did messages leave the JVM?
4. **Inspect reply broker:** routing/bindings, publisher confirms, durability, reply depth, oldest age, DLQ, TTL, and permissions.
5. **Inspect manager inbound:** is the consumer connected, can the converter decode payloads, are messages entering `managerReplies`?
6. **Inspect correlation:** are sequence, execution identity, and request/reply metadata intact; are there stale or duplicate replies?
7. **Assess business outcome:** for chunks missing replies, query the business DB by business key to verify whether commits happened.
8. **Stabilize:** fix routing/adapters, cap concurrency, or retry with backoff; never purge queues recklessly.
9. **Recover:** restart the same `JobInstance` and snapshot if appropriate, ensuring idempotent writers and no competing stale workers.
10. **Final reconciliation:** target data, `StepExecution` status, DLQ, and orphan replies before declaring business completion.

**Never manually patch `JobRepository` to `COMPLETED` merely because workers wrote to the DB**, and never treat draining the reply queue as proof the manager correlated every chunk accurately.

## 25. Exercise and End-of-Lesson Checklist

**Exercise:** build a remote chunking manager reading pinned data in 100-item chunks; two workers share a request queue, write to PostgreSQL keyed by `(batchKey, transactionId)`, and return replies over a broker destination to the manager.

Tasks:

1. **Wire the full path:** manager output → broker request → worker input → worker output → broker reply → manager input.
2. **Reply contract:** use `ChunkRequest`/`ChunkResponse` matching your Spring Batch Integration version, preserving metadata across adapters.
3. **Normal path:** multiple chunks processed with out-of-order replies; `StepExecution` finishes with exact output.
4. **Broken reply route:** intentionally misconfigure the reply destination in test; workers commit yet manager receives nothing. Troubleshoot using the runbook.
5. **Commit before reply:** kill a worker after commit but before publish; verify retry/replay does not duplicate output.
6. **Duplicate/stale reply:** resend a response or inject a reply from a prior execution; manager does not miscount results.
7. **Multi-manager:** run two managers on the broker; verify reply routing does not leak into the wrong competing consumer.
8. **Load test:** scale worker counts and chunk sizes; measure throughput, reply queue age/latency, memory, and DB connection pool.
9. **Failure recovery:** restart a failed `JobInstance` with an immutable snapshot and reconcile business output.

Pre-production checklist:

- [ ] Worker output channel, broker reply destination, and manager input channel are clearly defined.
- [ ] Both request and reply directions are bridged with proper adapters; `DirectChannel` is not mistaken for a broker queue.
- [ ] `ChunkResponse` and Spring Batch Integration metadata/correlation are preserved rather than replaced by a `SUCCESS` flag.
- [ ] Replies route accurately to owning managers even with concurrent managers/jobs.
- [ ] Serializers/schemas are compatible, headers survive intact, and broker auth/ACLs are locked down.
- [ ] Policies cover publisher confirms, ACKs, redelivery, timeouts, TTL, DLQ, and restarts.
- [ ] Writers are idempotent by business key; non-DB side effects use outbox/dedup/idempotency.
- [ ] Late, duplicate, and out-of-order replies are tolerated; completions are never double-counted.
- [ ] Chunk sizes, prefetch/in-flight/concurrency, and reply path capacity are bounded.
- [ ] Metrics cover requests/replies, queue age, correlation misses, timeouts, duplicates, and DB commits.
- [ ] Real-broker tests cover pre/post-commit crashes, lost replies, multi-manager, rolling upgrades, and recovery.
- [ ] Runbook covers hop-by-hop inspection and reconciliation before confirming business completion.

**Key takeaway:** **the worker reply channel is the exit door for processing results inside the worker JVM**, while **the middleware reply destination** transports them to the manager. Sound design wires adapters on both ends, preserves `ChunkResponse`/correlation metadata, separates DB commit–broker ACK–reply publish–manager match, and expects retries/restarts to replay work. Reliability comes from **accurate routing, fitting reply durability, idempotent writers, observability, and fault testing**—not merely declaring a `MessageChannel` bean.
