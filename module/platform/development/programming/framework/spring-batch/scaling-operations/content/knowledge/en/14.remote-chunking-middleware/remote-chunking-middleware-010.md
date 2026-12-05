# Dead-Letter Chunk Messages

## 1. What Is a Dead Letter in Remote Chunking?

In **Spring Batch remote chunking**, the manager typically reads items and packages them into chunks, then dispatches processing requests through messaging middleware. Workers receive chunks, execute processing/writing logic, and send replies back per the remote chunking protocol so the manager knows the outcome. The middleware may be RabbitMQ, Kafka, or another technology integrated via Spring Integration.

When a message cannot be processed safely, the system can route it to a **dead-letter queue (DLQ)** or **dead-letter topic (DLT)** for isolation, investigation, and remediation. However:

> **A dead-letter message is a messaging-layer failure-handling mechanism, not an automatic Spring Batch restart mechanism.** Sending a chunk to a DLQ can leave the manager waiting for a reply until timeout; the DLQ itself does not inform the manager whether the chunk committed, rolled back, or failed.

In the **SPRING_BATCH_SCALING_OPERATIONS** module—when scaling large-data workloads across multi-threaded steps, parallel steps, partitioning, and distributed models—DLQ design must protect **data correctness** alongside throughput, thread safety, retry/restart, and system operations.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish request/reply chunk messages, worker failures, broker failures, and dead-letter causes.
2. Design request DLQs and reply DLQs with appropriate correlation, retention, and access control.
3. Choose a retry → backoff → DLQ progression without creating infinite loops.
4. Configure an example RabbitMQ DLX/DLQ, and understand how Kafka uses a DLT instead of a native DLQ.
5. Build a runbook to investigate and re-drive messages without duplicate writes or corrupting `JobRepository` state.
6. Monitor backlog, message age, processing errors, and job progress while scaling workers.

## 2. Where Does the DLQ Sit in the Architecture?

```mermaid
flowchart LR
    M["Manager: ItemReader + Chunk requests"] -->|Publish request| E["Request exchange/topic"]
    E --> Q[("Request queue/topic")]
    Q -->|Deliver| W["Worker: process + write"]
    W -->|Reply result| R[("Reply queue/topic")]
    R -->|Consume reply| M
    Q -.->|"Reject / retry exhausted / TTL..."| D[("Request DLQ/DLT")]
    R -.->|"Unprocessable reply, if policy exists"| RD[("Reply DLQ/DLT")]
    D --> O["Operator + runbook"]
    RD --> O
    O -.->|"Verify state and conditional re-drive"| E
```

**Note:** This is an illustrative architecture diagram. Exactly how messages are acked/nacked, retried, or dead-lettered depends on **the actual broker, listener container, Spring Integration adapters, and exception flows**. Spring Batch does not automatically create request DLQs and reply DLQs for every middleware.

### 2.1. Requests and Replies Have Different Roles

| Message type | Who sends? | Who consumes? | Risk if lost or dead-lettered |
| --- | --- | --- | --- |
| **Chunk request** | Manager | Worker | Chunk may go unprocessed; manager misses reply, hangs, or times out |
| **Chunk reply** | Worker or worker integration layer | Manager | Worker may have finished writing while manager never receives the result; coordination state becomes uncertain |
| **Architecture-specific control/error events** | Adapter/worker/monitoring | Manager or monitoring system | Without an explicit contract, may not drive `JobExecution` state properly |

In remote chunking, **a chunk accepted by the broker** is completely different from **the worker's writer committing successfully**; similarly, **the worker sending a reply** differs from **the manager consuming and recording that reply**.

Therefore, DLQ design must answer all four questions: was the request delivered, did the worker produce side effects, did the reply reach the manager, and what state did Spring Batch persist.

## 3. Reasons a Message Becomes a Dead Letter

A message can fail at different layers:

| Error category | Examples | Initial action |
| --- | --- | --- |
| Payload undecodable | Serializer schema drift, incompatible version, malformed message | Quarantine message; fix contract—never retry continuously |
| Permanent business error | Invalid data where policy forbids skipping | Surface failure cleanly in step/job; never replay infinitely |
| Transient infrastructure error | HTTP 503, database failover, network timeout | Bounded retries with backoff if safe |
| Permission/access error | Broker ACL or wrong DB credentials | Fix config/permissions before reprocessing |
| Resource saturation | Exhausted DB pool, too many consumers, API 429 | Apply backpressure, lower concurrency, cap retries |
| Undeliverable reply | Manager stopped, wrong route, or reply consumer broken | Check job state and reply path; never forge a fake reply |
| Poison message | Crashes worker or fails deserialization on every attempt | Quarantine, investigate version/schema before re-driving |

A **poison message** repeatedly redelivered without succeeding threatens throughput: it occupies consumers, floods logs, drives reconnects, and delays thousands of healthy chunks.

### 3.1. Dead-Letter Does Not Automatically Mean "Bad Data"

Suppose a worker receives a valid chunk, finishes writing to the DB, and loses its broker connection before sending the reply. The message redelivers or lands in the DLQ after hitting max attempts. If an operator sees the DLQ and assumes "chunk was never processed" and replays immediately, the system can **double-write**.

Therefore distinguish:

- **Unprocessed:** no evidence the worker started or caused side effects.
- **Rolled back:** corresponding transaction confirmed rolled back, with no external side effects.
- **Committed, lost ack/reply:** risk of duplicate processing on replay.
- **Unknown:** inspect database, logs, correlation, and metadata before deciding.

**Safe default:** treat state as *unknown* until sufficient evidence proves otherwise.

## 4. Ack, Nack, Redelivery, and Retry: Avoiding Loops

In RabbitMQ/AMQP, a worker consumer receives a message and ultimately can:

- **Ack**: the broker considers this delivery handled per consumer ack logic and will not redeliver it.
- **Nack/reject with `requeue=true`**: asks the broker to place the message back on the queue for redelivery; can trigger rapid continuous redelivery.
- **Nack/reject with `requeue=false`**: the broker does not return it to the source queue; if the queue has a dead-letter exchange configured, the message routes to the DLQ—otherwise it may be dropped.
- **Connection/channel drops while unacked**: the broker may redeliver the delivery; never infer the worker produced no side effects.

**Note:** Spring Integration may route exceptions through an error channel, listener container, or interceptor. If an adapter **catches and swallows an exception** and acks, the broker may never dead-letter despite business failure. To truly test a DLQ, inspect the **final error path** of the consumer running remote chunking, rather than just throwing an exception in a processor and expecting a DLQ item to appear.

### 4.1. Recommended Error-Handling Sequence

```mermaid
flowchart TD
    A["Worker receives chunk request"] --> B{"Decodes and passes contract checks?"}
    B -->|No| D["Quarantine / dead-letter, no infinite retry"]
    B -->|Yes| C["Process chunk with transaction + idempotency"]
    C -->|Success| R["Send reply per protocol, handle ack safely"]
    C -->|Error| T{"Transient and safe to retry?"}
    T -->|Yes| U{"Retry budget remaining?"}
    U -->|Yes| V["Backoff + bounded retry"]
    V --> C
    U -->|No| D
    T -->|No| D
    D --> O["Record error and inspect Job state"]
```

This is a **recommended operational policy**, not Spring Batch's built-in default. Certain item-processing errors should return via an error reply and mark the step/job failed on the manager rather than merely dead-lettering the request. Design the exact path alongside your adapters and reply protocol.

**Stacked retry layers multiply:** if `ItemProcessor` retries 3 times, the listener retries 4 more times, and the broker redelivers 5 times, one side effect can execute many times over. Calculate **total side-effect invocations**, not just `retryLimit` at one layer.

### 4.2. Backoff Matters More Than Immediate Requeue

For transient DB/network outages, immediate requeue creates a tight spin:

```text
Receive -> fail -> requeue -> receive -> fail -> requeue -> ...
```

Mitigations include consumer-side retries with backoff, bounded delay/retry queues, or pausing consumers until downstream recovers. If using TTL delay queues that route back to the request queue, enforce a **reliable attempt counter and ceiling**; once exceeded, route to the final DLQ so no infinite loop forms.

## 5. RabbitMQ: DLX, DLQ, and Routing

RabbitMQ uses a **dead-letter exchange (DLX)**: a message dead-lettered from a source queue is republished to a configured exchange, whose bindings route it to the target DLQ.

Common dead-letter triggers in RabbitMQ:

1. Consumer rejects/nacks with `requeue=false`.
2. Message TTL expires.
3. Queue exceeds its max length and drops messages.
4. Quorum queue reaches its configured delivery limit.

**Do not confuse with unroutable publishes:** if the manager publishes to an exchange that **routes to no queue**, the request will not enter the DLQ of a queue that never received it. You need publisher confirms, mandatory returns, or an alternate exchange depending on broker capabilities, plus dedicated monitoring.

### 5.1. Illustrative Topology

```text
manager --[publish request key=chunk.request]-->
    exchange: batch.chunk.requests.x
        |
        v
    queue: batch.chunk.requests.q
        |
        +--- worker consume / process / reply
        |
        +--- reject, requeue=false (or other DLX trigger)
                |
                v
    dead-letter exchange: batch.chunk.dlx
        |
        +--- key=chunk.request.dead
                |
                v
    queue: batch.chunk.requests.dlq
```

Reply channels, reply queues, and reply DLQs (if truly needed) must be designed **separately**; never dump all requests and replies into a single DLQ and assume they recover the same way.

### 5.2. Illustrative Spring AMQP Configuration

The Java example creates a fixed-name topology using Spring AMQP. It **does not automatically wire Spring Batch remote chunking**; request publishers, worker inbound adapters, and reply adapters must still be wired with Spring Integration.

```java
@Configuration
class ChunkDlqTopology {

    @Bean
    Declarables chunkDeadLetterResources() {
        DirectExchange requestExchange =
                new DirectExchange("batch.chunk.requests.x", true, false);

        DirectExchange deadLetterExchange =
                new DirectExchange("batch.chunk.dlx", true, false);

        Queue requestQueue = QueueBuilder
                .durable("batch.chunk.requests.q")
                .withArgument("x-dead-letter-exchange", "batch.chunk.dlx")
                .withArgument("x-dead-letter-routing-key", "chunk.request.dead")
                .build();

        Queue deadLetterQueue = QueueBuilder
                .durable("batch.chunk.requests.dlq")
                .build();

        Binding requestBinding = BindingBuilder
                .bind(requestQueue)
                .to(requestExchange)
                .with("chunk.request");

        Binding deadLetterBinding = BindingBuilder
                .bind(deadLetterQueue)
                .to(deadLetterExchange)
                .with("chunk.request.dead");

        return new Declarables(
                requestExchange,
                deadLetterExchange,
                requestQueue,
                deadLetterQueue,
                requestBinding,
                deadLetterBinding);
    }
}
```

**Example limitations:**

- Resources must be provisioned in the right vhost with proper permissions. Grant `configure`/`write`/`read` by actual role; manager/worker runtimes should not hold full admin privileges.
- RabbitMQ generally **recommends configuring DLX via broker policies** so changes do not require redeclaring queues. The `x-dead-letter-*` arguments here illustrate the mechanism; altering properties on an existing queue causes `PRECONDITION_FAILED` if arguments mismatch.
- The DLX must exist and bind properly; declaring `x-dead-letter-exchange` on a queue does not guarantee DLQ delivery across every infrastructure failure.
- Dead-lettering guarantees vary by queue type and config. If you need **at-least-once dead-lettering**, consult documentation for quorum queues and your broker version, and test what happens when DLX/DLQ is unavailable.
- In capacity planning, a DLQ is **not infinite storage**; configure retention, disk monitoring, access controls, and a backlog remediation process.

### 5.3. Listener Error Policy Must Match Topology

Example of a **standalone listener container** in Spring AMQP:

```java
@Bean
SimpleRabbitListenerContainerFactory chunkRequestListenerFactory(
        ConnectionFactory connectionFactory) {

    SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();

    factory.setConnectionFactory(connectionFactory);
    factory.setConcurrentConsumers(2);
    factory.setMaxConcurrentConsumers(4);

    // When the listener throws an unhandled error, do not requeue infinitely.
    factory.setDefaultRequeueRejected(false);

    return factory;
}
```

This snippet **is not a complete remote chunking worker configuration**: if the inbound endpoint uses a Spring Integration message-driven adapter with its own listener container, configure **that exact container**. `defaultRequeueRejected(false)` can send unhandled errors straight to the DLQ; to retry transient failures before dead-lettering, add an appropriate retry interceptor or error handler.

Never issue manual `basicAck` before the writer commits or before protocol handoff is secured. Likewise, never assume "reply published" and "request acked" form an atomic transaction unless broker/DB are coordinated. Test crashes at every point between steps.

### 5.4. Headers on Dead-Lettered Messages

RabbitMQ records dead-letter provenance in `x-death` and related headers, including source queue, reason, and death count. Use them to diagnose:

- Which request queue did the message come from?
- Was it dead-lettered because it was `rejected`, `expired`, or something else?
- Are there signs it cycled through retry queues multiple times?
- Are the original correlation/job context headers still intact and trustworthy?

Never rely solely on the `redelivered` flag or an ad-hoc header to conclude whether a chunk committed. Republishing/re-driving can alter broker and client properties/headers; those traces **do not replace** business transactions and Spring Batch metadata.

## 6. Kafka: Dead-Letter Topics Are an Application Mechanism

Kafka **has no native DLQ/DLX queue like RabbitMQ**. A Kafka consumer or framework such as Spring Kafka can publish failed records to a **dead-letter topic (DLT)**, e.g., `batch.chunk.requests.DLT`. The original record is not deleted immediately; retention, offset commits, and how the consumer moves on depend on application policy.

| Aspect | RabbitMQ | Kafka |
| --- | --- | --- |
| Where failed messages go | DLQ routed via DLX | DLT topic published by producer/error handler |
| Marking message consumed | Delivery ack/nack | Offset commit / consumer transaction |
| Delay/retry | Retry interceptor, TTL/delay queue, or custom flow | Retry/backoff and retry topics/seek strategies in listener |
| Origin trail | `x-death`, original routing metadata | Topic/partition/offset, exception headers added by DLT recoverer |
| Re-drive | Conditionally republish request | DLT consumer republishes to source topic when valid |
| Duplication risk | Redelivery before/after ack | Offset replay, rebalances, crash before offset commit |

### 6.1. Example DLT Configuration for Spring Kafka

The snippet below is a **standard Kafka consumer pattern**, not automatically wired into Spring Batch remote chunking. To use it in a live pipeline, attach the error handler to the **exact listener container** used by Spring Integration/Spring Kafka while preserving serialization, headers, and correlation:

```java
@Bean
DefaultErrorHandler kafkaErrorHandler(
        KafkaTemplate<Object, Object> template) {

    DeadLetterPublishingRecoverer recoverer =
            new DeadLetterPublishingRecoverer(
                template,
                (record, ex) -> new TopicPartition(
                    record.topic() + ".DLT",
                    record.partition()));

    // Retry with 1-second backoff, up to two retries
    // after the initial attempt per DefaultErrorHandler semantics.
    return new DefaultErrorHandler(
            recoverer,
            new FixedBackOff(1_000L, 2L));
}
```

**Mandatory prerequisites before use:**

- The target DLT must exist with enough partitions to receive the source partition if mapping `record.partition()` as shown.
- The DLT producer's serializer must handle failed payloads. For deserialization failures, recovering raw bytes/`DeserializationException` requires dedicated serializer, deserializer, and error-handling configuration.
- The publishing app needs Kafka `WRITE` ACL on the DLT topic; operators/consumers reading the DLT need `READ` on topic/group.
- Never assume DLT publish and offset commit are **always atomic**. Consistency depends on container transactions, producers, and ack/offset configuration.
- Never automatically replay every DLT record into the source topic when the old JobExecution is already `FAILED` or the manager has stopped.

If the Kafka consumer uses a Spring Integration adapter rather than `@KafkaListener`, a standalone `DefaultErrorHandler` bean may have no effect: wire it directly onto the actual listener container.

## 7. DLQs and JobRepository State: A Mandatory Contract

### 7.1. A Dead-Lettered Request Is Not StepExecution.FAILED

Suppose the manager sends a chunk request, the broker accepts it, workers repeatedly fail to deserialize it, and the request routes to the DLQ.

- The broker knows **the message left the primary request queue**.
- Workers may never have invoked `ItemProcessor`/`ItemWriter`.
- The manager may only know **no reply arrived**, waiting until timeout or manager error handling.
- `JobRepository` reflects only state actually updated by Spring Batch; it does not treat a DLQ event as an automatic job failure decision.

Without error propagation/timeouts and alerts, orchestration can **hang indefinitely** even as the DLQ climbs. Connect middleware signals to operational runbooks and supported job stop/restart procedures.

### 7.2. A Dead-Lettered Reply Is Even More Dangerous

A worker may have committed its writer and published a reply, yet the manager fails to consume it due to misrouting, expired credentials, or deserialization errors. If that reply hits a DLQ:

- The chunk may **not need reprocessing**; side effects already completed.
- The manager still lacks confirmation, creating **divergent state**.
- Replaying the chunk request can double-apply results.

A reply DLQ requires job/chunk correlation metadata plus worker-side evidence. **Never synthesize a `SUCCESS` reply or edit `BATCH_*` tables to bypass waiting**; use supported batch integration protocols, restarts, and reconciliation.

### 7.3. Correlation Must Never Be Lost or Fabricated

Useful fields for investigation (exact names depend on protocol and adapter):

| Information | Purpose | Note |
| --- | --- | --- |
| `jobName` and `JobExecutionId` if provided by protocol | Identify technical job/run | Never place secrets in headers |
| `StepExecutionId` / step name | Link to manager/worker metadata | Not all middleware forwards everything automatically |
| Chunk request/message sequence or correlation ID | Tie requests, replies, and logs | Preserve framework structure; never invent replacement IDs |
| Business batch ID, source record keys | Reconcile committed data | Keep stable across restarts when business requires |
| Origin queue/topic, routing key, attempt count | Diagnose why DLQ fired | Remember broker headers may change on republish |
| Payload schema/version | Diagnose deserialization | Avoid logging raw payloads containing sensitive data |

In remote chunking, `ChunkRequest` and `ChunkResponse` carry data used by Spring Batch Integration to track execution. **Never arbitrarily alter message bodies, sequence numbers, job/step execution IDs, or reply channel headers** during re-drive. If schema migration is unavoidable, build a dedicated migration flow and integration tests.

### 7.4. Idempotency Is the Application's Responsibility

Suppose a worker writes 100 rows to the DB and loses its broker connection right before ack/reply. The broker may redeliver the request. **End-to-end exactly-once is never created solely by durable queues, DLXs, or `JobRepository`.**

Safeguards:

1. Enforce unique constraints or upserts by **business key**, such as `invoiceId` plus an appropriate version.
2. For external APIs outside the DB, send an agreed **idempotency key**; query outcome before retrying after timeouts.
3. Keep non-rollbackable operations out of processors when possible; manage them via appropriate writers/transactions/outboxes.
4. Reconcile **distinct** records at the sink—not just `readCount`/`writeCount` or broker delivery totals.
5. On replay, account for partially processed chunks and out-of-transaction side effects.

## 8. Retry and DLQ Policies by Error Category

Choose predictable policies and prevent multiple layers from retrying unboundedly together:

| Condition | Retry? | DLQ/quarantine? | Job-related action |
| --- | --- | --- | --- |
| Undecodable schema error | No tight loop | Yes, preserving full metadata | Flag/monitor failure and decide restart per protocol |
| HTTP 503 / DB failover | Yes, bounded with backoff | After budget exhaustion if still failing | Do not emit a false success reply |
| API 429 | Retry per rate limit / backoff | Possibly after budget exhaustion | Lower concurrency / throttle workload |
| Invalid business data allowed to skip | Handled by Spring Batch skip policy | Not necessarily dead-lettered as a request | Track skip counts; enforce quality thresholds |
| Fatal business data error | No pointless retries | Optionally quarantine for investigation | Ensure step/job reports failure |
| Wrong broker ACL or DB password | No infinite retries | Controlled quarantine if needed | Fix permissions/secrets then restart cleanly |
| Expired/corrupt reply | Diagnose before any replay | Reply DLQ if topology has one | Check worker commits and manager state; avoid replaying request |

**Keep two policy layers separate:**

- **Spring Batch fault tolerance:** `retry(...)` and `skip(...)` inside the chunk step, with transaction and metadata semantics.
- **Middleware retry/dead-letter:** handles delivery, deserialization, consumer listener, or message transport failures.

A processor exception may already be caught by Spring Batch and returned as an error reply per contract. Never assume every business exception should make the broker nack the request; conversely, deserialization errors **before entering Spring Batch** are not caught by the processor's `skipLimit`.

### 8.1. Calculating System-Wide Retry Budget

Suppose:

```text
Batch item processing: 3 retries
Listener: 2 additional retries
Broker: 4 redeliveries

Downstream invocations can multiply sharply if each layer
re-executes the work; do not treat this as "only 4 attempts."
```

Do not apply a naive multiplication formula to every implementation because error/rollback paths vary, but **tabulate every layer** and test on a real system to find worst-case side effects. Once thresholds hit, clearly trigger `FAILED`, DLQ, and alerts.

## 9. Safe Dead-Letter Handling Procedure (Re-Drive Runbook)

**Do not do this:** grab every message in the DLQ and republish it to the request queue with a blanket script. That can send chunks from a finished JobExecution to workers running a newer code version, or re-execute already-committed side effects.

### Step 1 — Scope the Incident

- Identify broker/vhost/topic, source queue, DLQ, and when messages entered.
- Inspect counts, ages, reasons (`x-death` or DLT exception headers), and schema versions.
- Determine request vs. reply, worker version, data source, and correlation.
- Restrict DLQ read access; never paste sensitive raw payloads into tickets or logs.

### Step 2 — Reconcile JobRepository and Sink

- Locate the matching JobInstance/JobExecution/StepExecution using recorded correlation.
- Check whether the job is `STARTED`, `FAILED`, `STOPPED`, or `COMPLETED`; inspect exceptions and commit timestamps.
- Query target records by business key, plus outbox/HTTP logs if applicable.
- Classify each message: **unprocessed**, **committed**, **rolled back**, or **unknown**.
- If unknown, **halt re-drive** and investigate further.

### Step 3 — Fix the Root Cause

- Fix schema/serializers and preserve backward compatibility.
- Fix broker routing, `read/write` permissions, or certificates/credentials.
- Restore database/API health; lower concurrency and stop retry storms if needed.
- Test in staging using **sanitized** messages on the exact target version.

### Step 4 — Choose the Right Recovery Path

| State | Preferred option |
| --- | --- |
| Job is `FAILED`; reader and checkpoints support restart | **Restart JobInstance** via Spring Batch instead of blindly replaying DLQ |
| Job is still active and contract allows reprocessing that exact request | Selective re-drive after verifying side effects and correlation |
| Worker committed, yet reply failed | Protocol reconciliation/recovery; do not blindly replay request |
| Payload schema broken from older version | Tested migration before re-driving |
| Message belongs to a `COMPLETED` JobExecution | Do not re-drive by default; use a dedicated business correction workflow |
| Commit state cannot be determined | Quarantine until proven; never forge a success reply |

### Step 5 — Controlled Re-Drive When Truly Permitted

1. Approve a **specific message list**—never replay the entire DLQ blindly.
2. Verify source and target re-drive destinations, matching schema and routing.
3. Preserve correlation/sequence metadata required by the protocol; never create duplicate messages or mutate bodies arbitrarily.
4. Run at low rate with bounded concurrency; enable auditing, publisher confirms, and error/reply monitoring.
5. Update/delete DLQ message state only after publish confirms, and plan for the window "publish succeeded yet DLQ delete failed."
6. Reconcile unique business IDs, StepExecution, read/write/skip counts, and business outputs.
7. Abort immediately on mismatches, redelivery storms, or rising duplicate counts.

**Special note:** Republishing and acking/deleting the original DLQ entry rarely form an end-to-end transaction with the database. Even the re-drive tool itself requires idempotency.

## 10. Monitoring and Alerting on DLQs

In high-volume batch systems, DLQs must not wait for manual checks after every job; track metrics and alert thresholds continuously during operations.

| Metric | Meaning | Alert signal |
| --- | --- | --- |
| `request_dlq_depth` | Quarantined chunk requests | Growing steadily or non-zero outside known maintenance windows |
| `request_dlq_oldest_age_seconds` | Age of oldest dead-lettered message | Exceeds investigation SLA before job deadline |
| `reply_dlq_depth` | Replies that failed to reach the manager | Manager risks hanging while workers already committed |
| Worker delivery/redelivery rate | Request redelivery frequency | Sudden spikes suggest poison messages or retry storms |
| Retry attempts and exhaustion | Effectiveness of retry policy | High retries with zero forward progress |
| Job/Step duration & status | Spring Batch progress | Unexpected `STARTED` stalls, `FAILED`, or `STOPPED` |
| `readCount/writeCount` and unique sink rows | Business outcome | Unexplained gaps even when queues are empty |
| Broker connections, channels, memory/disk | Middleware health | Broker nearing limits, risking inability to write DLQ |

Metric names are **monitoring suggestions**, not guaranteed verbatim exports from Spring Batch or RabbitMQ.

### Alerts Should Combine DLQ and JobRepository

Examples of alerts far more actionable than just "DLQ > 0":

- `request_dlq_depth > 0` on a critical job **and** a `JobExecution` has awaited replies beyond threshold.
- Reply DLQ climbs **while** worker commits rise yet manager progress stalls.
- Retry exhaustion spikes alongside DB timeouts or HTTP 429s.
- DLQ ages past the runbook SLA, or dead-letter exchange/routing stops delivering.

Tune alerts by severity and urgency: one schema error in a sandbox test should not page at the same severity as thousands of failed chunks in production payroll batch.

## 11. DLQ Capacity, Durability, and Security

### 11.1. A DLQ Is Not Long-Term Storage

Chunk messages can be large and carry many items. If request DLQs pile up, broker disk/memory grows; a full broker disk can take down **the entire platform**, not just one failed job.

Define:

- TTL/retention long enough for investigation, never infinite.
- Max-length/bytes limits and overflow actions, avoiding dead-letter loops back from DLQ to source.
- Queue type (classic/quorum), durability, publisher confirms, and dead-letter guarantees matching your broker version.
- Backup/audit procedures and secure storage if long-term forensic retention is required.
- Alerts well before hitting disk, memory, or consumer-lag limits.

**Durable queues** and persistent messages improve durability, yet **do not guarantee exactly-once** or that every dead letter reaches the DLQ under every config/broker outage. Test broker restarts, missing DLX, and broken routes.

### 11.2. Protecting Sensitive Data

Never place into logs, tickets, or metrics:

- Raw chunks containing unmasked PII or financial records.
- Passwords, bearer tokens, or DB credentials in message headers/payloads.
- Full stack traces exposing input data via `toString()`.
- URLs embedding secrets or unsanitized user-defined error metadata.

Separate runtime service accounts from DLQ investigation accounts, applying least-privilege ACLs so operators hold only necessary access. TLS protects transit; brokers may still persist readable payloads, so review encryption at rest, access permissions, retention, and deletion policies.

## 12. Testing DLQs Before Scaling Workers

| Scenario | Expectation |
| --- | --- |
| Worker receives valid request and succeeds | Reply reaches manager; zero request DLQ entries |
| Schema-invalid payload fails listener deserialization | Message quarantined per actual error strategy; no infinite loop |
| Processor hits transient error and recovers on retry | No DLQ; retries stay bounded |
| Processor hits permanent error | Job reflects failure accurately; if DLQ used, metadata suffices for investigation |
| Listener uses `defaultRequeueRejected(false)` without DLX/binding | Message loss risk detected; failure is not falsely treated as safely stored |
| RabbitMQ request rejected with `requeue=false` | Routes to request DLQ per verified topology |
| Manager publishes to exchange with no matching route | Caught by publisher return/confirm or alerts; do not expect queue DLQ to catch it |
| Worker commits DB then crashes before reply | Redelivery/restart produces zero duplicate business records |
| Reply is dead-lettered | Request is not blindly replayed; stalled manager detected and worker state reconciled |
| Broker and DLX/DLQ lose connectivity | Alerts fire; backlog is not silently dropped outside policy |
| Workers scale 4 → 32, DB runs out of connections | Backoff and concurrency limits hold; no retry storm |
| Re-drive a message from a `COMPLETED` job | Blocked by governance unless explicit business correction approval exists |
| Kafka DLT lacks partitions or compatible serializer | Recoverer failure logged and handled; never assumed quarantined |

### Recommended Integration Test

1. Prepare a sandbox manager/worker, a RabbitMQ or Kafka test broker, a dedicated test `JobRepository`, and a sink database with unique constraints.
2. Run the happy path, recording request IDs/correlation, `JobExecutionId`, and target row counts.
3. Inject one failure **before deserialization**, one **inside the processor**, one **after writer commit**, and one **on the reply path**.
4. Observe ack/nack/offsets, DLQ/DLT, Batch metadata, retry counts, redeliveries, and target data.
5. Restore broker/workers and run a supported restart; verify data holds exactly one valid business version.
6. Exercise a selective re-drive from the sandbox DLQ and verify outputs, runtime, and audit logs.

Never assert merely "DLQ has one message"; assert that **the Spring Batch job does not hang indefinitely** and target data stays accurate after restart.

## 13. Real-World Scenario: 5 Million Invoices, One Chunk in the DLQ

A nightly job imports **5 million invoices** via remote chunking. The manager sends chunks over RabbitMQ to 12 workers. After deploying a new worker release, some instances fail to deserialize payloads emitted by an older manager version.

Symptoms:

- Request queue redeliveries spike and worker logs show serializer errors.
- Several chunks land in `batch.chunk.requests.dlq` after listener rejections.
- The manager waits for replies to those unprocessed chunks; the job misses its completion window.
- Other chunks continue committing cleanly on compatible workers.

Response workflow:

1. **Halt/roll back the faulty rollout**—do not add more workers to "burn through faster."
2. Inspect payload schemas and serializer versions between manager and workers; check `x-death` reasons, DLQ depth, and message age.
3. Reconcile `JobExecution`/`StepExecution` and the target DB by business keys to confirm which chunks are unprocessed vs. committed.
4. Roll back or deploy a tested compatible worker build; handle request DLQ items per protocol.
5. If the job is `FAILED`, **prefer Spring Batch's restart mechanism** with metadata and an idempotent sink rather than republishing every chunk.
6. If workers already committed while replies were lost, do not replay requests before reconciliation; resolve divergent state per runbook.
7. Reconcile **all 5 million source IDs** against target data (accounting for valid skips/filters), invoice totals, and distinct record counts.
8. Add cross-version serialization contract tests before the next rollout.

**Lesson:** A DLQ exposes an incident clearly for investigation, yet does not fix missing replies on the manager by itself. High throughput only has value when requests, replies, transactions, and restarts share a single coherent error-handling contract.

## 14. Common Misconceptions

| Claim | Why it is wrong |
| --- | --- |
| "A chunk in the DLQ means it was never written." | The worker may have committed before losing ack/reply. |
| "DLQ automatically marks StepExecution.FAILED." | The broker and JobRepository are separate systems; error propagation/integration is required. |
| "Just set requeue=true on error and RabbitMQ sorts it out." | Causes redelivery storms and infinite poison-message loops. |
| "Declaring a DLX means dead letters can never be lost." | Depends on routing, durability, permissions, and broker/queue guarantees. |
| "Unroutable publishes automatically go to the request DLQ." | If a message never enters the request queue, that queue's DLX does not apply. |
| "Reply DLQ items can be fixed by replaying the request." | Replaying may double-write because the worker already committed. |
| "Spring Batch skip and broker DLQ are the same mechanism." | Skip operates on item/chunk fault tolerance; DLQ operates on transport/consumer messages. |
| "Kafka has a built-in DLX like RabbitMQ." | Kafka generally requires an application-level DLT/error handler. |
| "Adding a TTL retry queue is all you need." | You also need attempt limits, backoff, exit policies, and loop prevention. |
| "Re-driving a DLQ message is idempotent." | It can replay side effects; business keys/transactions/idempotency are mandatory. |
| "A durable DLQ guarantees exactly-once." | Durability does not equal end-to-end exactly-once. |
| "DLQs contain no sensitive data." | Chunk requests can carry business payloads/PII and require ACLs and retention limits. |

## 15. Self-Check Questions

**Question 1.** A worker writes 100 records to the DB, then loses connectivity before the manager receives the reply. The request later appears in the DLQ. Can you replay it immediately?

*Suggested answer:* No. First reconcile commit status, business keys, and manager/JobRepository state; then use idempotency and proper recovery protocols.

**Question 2.** Why is continuous `basicNack(requeue=true)` dangerous for poison messages?

*Suggested answer:* The broker can redeliver immediately, creating a receive–fail–requeue loop that ties up consumers and starves valid chunks.

**Question 3.** The manager publishes a request to an exchange with no bound queue. Will the request definitely appear in the request DLQ?

*Suggested answer:* No. A queue's dead-letter routing applies to messages that entered the source queue and were then dead-lettered; unroutable publishes require publisher confirms/returns or an alternate exchange.

**Question 4.** In Kafka, must a DLT always have the exact same partition count as the source topic?

*Suggested answer:* If the recoverer routes to the same partition index as the source topic, the DLT **must have that partition**. Other partitioning strategies are possible by design; matching partition counts is not universally mandatory.

**Question 5.** A consumer hits a deserialization error before the Spring Batch processor runs. Will the step's `skipLimit` ensure the message is handled properly?

*Suggested answer:* Not automatically. Errors at the serializer/listener layer happen before step fault tolerance; configure an error handler/DLQ tailored to your adapter.

**Question 6.** Why should you never delete `BATCH_*` metadata or inject fake success replies after spotting DLQ messages?

*Suggested answer:* It corrupts restart/correlation state, hides uncommitted chunks, and leaves inconsistent data. Recover via supported Spring Batch mechanisms and business reconciliation.

## 16. Pre-Production Deployment Checklist

- [ ] Mapped request/reply channels, workers, manager, DLQ/DLT, source/sink stores, and JobRepository.
- [ ] Separated business errors, transport errors, deserialization errors, and post-commit failures.
- [ ] Verified DLQ topology/routing/ACLs/durability in tests, not just on paper.
- [ ] Bounded retries with backoff; prevented requeue loops and stacked retry multiplication.
- [ ] Verified live listener/error-channel/adapter error routing reaches the intended destination.
- [ ] Preserved enough correlation to tie messages, jobs/steps, and business records without exposing secrets/PII.
- [ ] Prohibited blind request replays triggered solely by seeing a reply DLQ or dead-lettered message.
- [ ] Verified writer/idempotency and transaction boundaries withstand redelivery and restart.
- [ ] Documented a selective re-drive runbook checking JobInstance/JobExecution state.
- [ ] Configured alerts on DLQ depth/age, error rates, missing replies, stalled jobs, and broker disk.
- [ ] Verified Kafka DLT handling for serializer errors, partition mapping, ACLs, and offset/transaction semantics.
- [ ] Tested crashes before/after commit, broker outages, poison messages, and worker version mismatches.
- [ ] Defined retention, access controls, and purge procedures for sensitive data in DLQs.
- [ ] Benchmarked worker concurrency under real fault conditions, not only happy-path throughput.

## References

- [Spring Batch — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): remote chunking/remote partitioning context and scaling.
- [Spring Batch Integration — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html): manager/worker mechanics, requests, and replies.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter triggers, queue arguments/policies, routing, and operational limits.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ack, nack, redelivery, and publisher confirms.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): delivery limits and configuration-dependent dead-lettering capabilities.
- [Spring AMQP — Handling Exceptions](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): `defaultRequeueRejected`, error handling, and requeuing.
- [Spring Kafka — Handling Exceptions](https://docs.spring.io/spring-kafka/reference/kafka/annotation-error-handling.html): `DefaultErrorHandler`, `DeadLetterPublishingRecoverer`, and retry/recovery.
- [Spring Batch — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): step state and restart behavior.

**Key takeaway:** a dead-lettered chunk message is **evidence of a messaging-layer failure**, not proof that the chunk never executed. A sound design links **bounded retries, DLQ/DLT, correlation, JobRepository, idempotent writers, and a re-drive runbook**. Only when these pieces are tested under failure can remote chunking increase throughput while protecting data integrity.
