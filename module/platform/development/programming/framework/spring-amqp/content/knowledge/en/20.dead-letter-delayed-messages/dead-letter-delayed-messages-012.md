# Inspecting, fixing, and replaying failed messages under control

> **Chapter:** Dead-letter and delayed messages  
> **Technology:** RabbitMQ with Spring AMQP (`RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings).  
> **Focus:** Finding out why a message entered the dead-letter queue (DLQ), determining the fix, and replaying with limits and delivery evidence. This is an operational workflow for reliable asynchronous systems, not a blind "resend every failed message" button.

## 1. Learning objectives

After this lesson, you will be able to:

1. Trace a message's path from the processing queue to the DLQ, read `x-death`, and combine it with logs, traces, and business data to pinpoint root causes.
2. Distinguish data errors, permanent business errors, transient infrastructure failures, and software bugs; decide whether to **keep quarantined, fix, delay-retry, or replay**.
3. Design a replay workflow with approvals, pre-publish checks, batch/rate limits, audit logging, and handling for replay failures.
4. Use Spring AMQP to configure DLX/DLQ, reject messages, replay approved messages, and check publisher confirms alongside returned messages.
5. Explain why replay typically has **at-least-once** semantics, requires idempotency, and why `basicAck` on the original must happen after confirmed publish evidence.

### Running scenario

An e-commerce app receives `OrderCreated` events from `orders.work.x` via `orders.work.q`. The consumer updates orders and may call external services. Some messages carry an old payload version that the consumer fails to deserialize; others hit database connection errors. Simply using `requeue=true` would spin infinitely and starve workers. The system routes them to `orders.dlq` so operators can investigate, deploy an appropriate fix, and replay only eligible events.

Landing in a DLQ **does not mean** a message should be replayed immediately. It is an incident requiring a decision based on root cause, data validity, and current business state.

## 2. Message flow and points where control can be lost

```mermaid
flowchart LR
    P[Producer] --> X[orders.work.x]
    X -- created --> Q[orders.work.q]
    Q --> L[Spring @RabbitListener]
    L -- Processed / ack --> S[Complete]
    L -- reject or nack / requeue=false --> DX[orders.dead.x]
    DX -- failed --> D[orders.dlq]
    D --> I[Investigate and classify]
    I --> H[Keep quarantined / handle manually]
    I --> F[Fix and verify]
    F --> A[Approve batch replay]
    A --> R[Publisher with confirm + return]
    R -- created --> X
```

Concepts to distinguish:

| Component | Role | Points to note |
|---|---|---|
| **DLX** (dead-letter exchange) | Exchange receiving messages dead-lettered by RabbitMQ from a source queue. | DLX still routes by exchange type, routing key, and bindings. Having a DLX does not guarantee a DLQ receives messages. |
| **DLQ** (dead-letter queue) | Queue bound to a DLX to retain failed messages. | Monitor depth, message age, access permissions, and retention policy. |
| **Reject/Nack** | Consumer refuses a delivery. | `requeue=false` lets the broker dead-letter if the queue has a DLX; `requeue=true` returns to queue without incrementing dead-letter history. |
| **Retry queue** | Intermediate queue using TTL/DLX to retry after a delay. | A bounded automated retry mechanism; does not replace manual investigation and replay approval. |
| **Replay** | Publishing an inspected message back into a chosen processing flow. | Creates a new delivery; can duplicate side effects if the consumer is not idempotent. |
| **Quarantine** | Holding data unsafe for processing. | Can be a DLQ or a dedicated store with strict access controls and retention windows. |

RabbitMQ can dead-letter on consumer reject/nack with `requeue=false`, message TTL expiration, queue length overflow, or quorum queue `delivery-limit` exceeded. Never assume every message in a DLQ came from a `@RabbitListener` exception. Each cause demands a different response.

**Guarantee boundary:** In default configurations, the broker moving a message to a DLX is not automatically an end-to-end transaction confirmed by the target queue. Wrong exchange/routing key, missing bindings, or target errors can keep dead letters from arriving. For quorum queues, RabbitMQ supports an `at-least-once` dead-letter strategy under specific settings; verify your broker version and effective policies. Monitor the path into the DLQ and verify topology with tests.

## 3. Minimal topology configuration with Spring AMQP

The example uses Java configuration for learning purposes. In operational environments, consider **RabbitMQ policies** to manage DLX/routing keys instead of hard-coding every `x-argument` on queue declaration: changing arguments on an existing queue may require recreating the queue and migrating data.

```java
import org.springframework.amqp.core.*;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderRabbitTopology {
    public static final String WORK_EXCHANGE = "orders.work.x";
    public static final String WORK_QUEUE = "orders.work.q";
    public static final String DEAD_EXCHANGE = "orders.dead.x";
    public static final String DEAD_QUEUE = "orders.dlq";
    public static final String WORK_KEY = "created";
    public static final String DEAD_KEY = "failed";

    @Bean
    public Declarables orderDeclarables() {
        DirectExchange workExchange =
            new DirectExchange(WORK_EXCHANGE, true, false);
        DirectExchange deadExchange =
            new DirectExchange(DEAD_EXCHANGE, true, false);

        Queue workQueue = QueueBuilder.durable(WORK_QUEUE)
            .deadLetterExchange(DEAD_EXCHANGE)
            .deadLetterRoutingKey(DEAD_KEY)
            .build();

        Queue deadQueue = QueueBuilder.durable(DEAD_QUEUE).build();

        return new Declarables(
            workExchange,
            deadExchange,
            workQueue,
            deadQueue,
            BindingBuilder.bind(workQueue)
                .to(workExchange).with(WORK_KEY),
            BindingBuilder.bind(deadQueue)
                .to(deadExchange).with(DEAD_KEY)
        );
    }
}
```

Prerequisites for the example to run: RabbitMQ permissions to create exchanges/queues/bindings; Spring Boot app with `spring-boot-starter-amqp`; producer publishes to `orders.work.x` with routing key `created`. Topology names are examples and need not match your production naming verbatim.

The consumer uses manual acknowledgment to explicitly control when to complete or dead-letter:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderConsumer {
    private final ObjectMapper mapper;
    private final OrderService service;

    public OrderConsumer(ObjectMapper mapper, OrderService service) {
        this.mapper = mapper;
        this.service = service;
    }

    @RabbitListener(
        queues = OrderRabbitTopology.WORK_QUEUE,
        ackMode = "MANUAL"
    )
    public void onMessage(Message raw, Channel channel) throws IOException {
        long deliveryTag = raw.getMessageProperties().getDeliveryTag();

        try {
            OrderCreated event =
                mapper.readValue(raw.getBody(), OrderCreated.class);
            service.processIdempotently(event);
        } catch (Exception processingError) {
            // In production, log eventId/correlationId and classified error code;
            // never log the entire raw payload unconditionally.
            channel.basicReject(deliveryTag, false);
            return;
        }

        // Only ack after required business work is complete.
        channel.basicAck(deliveryTag, false);
    }
}
```

`OrderCreated` and `OrderService` are application business types; the example intentionally avoids prescribing a concrete schema. Production code should add exception classification, logging/metrics, and bounded retry policies. In the snippet, all processing errors go to the DLQ to avoid a hot requeue loop; that is not optimal for every system.

**Note:** `basicReject(tag, false)` refuses one delivery; `basicNack(tag, false, false)` can also refuse a single delivery. If the source queue lacks a proper DLX, rejecting can discard the message instead of placing it in a DLQ. Never call `basicAck` before essential guaranteed work completes.

## 4. Investigating: what to inspect before deciding on a fix?

### 4.1. Gathering an "incident dossier" per message

During initial inspection, capture at least:

| Information group | Details to collect | Purpose |
|---|---|---|
| Identity | `messageId`, `correlationId`, business `eventId`, event type, schema version | Tracing, deduplication, and checking current state. |
| Path | Current queue, inbound `exchange`/`routingKey` logged by app, `x-first-death-*`, `x-death` | Identify the step that entered the DLQ and where replays can route. |
| Technical | Producer timestamp, content type, encoding, payload size, exception, truncated stack trace, app version | Distinguish encoding, schema, code, and infrastructure errors. |
| Business | Current order state, related processed events, side effects already executed | Check whether replay is still valid and assess duplicate risk. |
| Operations | Time entered DLQ, processing/replay counts, count of messages with same error, dependency status | Determine blast radius and triage priority. |

Do not use `messageId` alone as sole proof that an event has not been processed: producers may omit it or generate unstable values. A business `eventId` with a strict contract is usually better for deduplication.

For sensitive data, retain only what investigation requires; mask personal information in logs/dashboards and protect message copies behind access controls.

### 4.2. Reading the `x-death` header properly

When the broker dead-letters a message, RabbitMQ usually attaches history metadata such as `x-death` and `x-first-death-*` headers. Below is an **illustrative JSON-formatted view of AMQP headers**, not the exact wire byte representation:

```json
{
  "messageId": "msg-4821",
  "headers": {
    "event-id": "order-created-4821",
    "x-first-death-queue": "orders.work.q",
    "x-first-death-reason": "rejected",
    "x-first-death-exchange": "orders.work.x",
    "x-death": [
      {
        "queue": "orders.work.q",
        "reason": "rejected",
        "count": 1,
        "exchange": "orders.work.x",
        "routing-keys": ["created"]
      }
    ]
  }
}
```

Interpretation:

- `x-first-death-queue` tells which queue **first** dead-lettered the message; `x-first-death-reason` may be `rejected`, `expired`, `maxlen`, or `delivery_limit` depending on cause and RabbitMQ version.
- `x-death` is a list of dead-letter events **grouped by queue and reason**; `count` is not total consumer processing attempts in general. A series of `requeue=true` retries cannot be reconstructed from `x-death` alone.
- `x-first-death-*` and `x-death` headers are useful evidence, not a substitute for application auditing. A newly published message from the app may no longer retain the old copy's full dead-letter headers.
- `exchange` and `routing-keys` in the history reflect the corresponding dead-letter event; never blindly use them as replay targets if topology changed. Store permitted business destinations in replay tool config.
- Exports from UI, scripts, or exporters may convert AMQP types (timestamps, long-strings, header tables); preserve original values and extraction sources during audits.

Also check **messages ready** and **messages unacknowledged**: a DLQ with low ready count may not actually be empty if a tool holds unacked deliveries. Correlate DLQ depth charts, ingress rate, oldest message age, and logs sharing `correlationId`.

### 4.3. Reading messages from the Management UI without accidentally deleting them

In the RabbitMQ Management UI, open the DLQ, inspect bindings and arguments, and sample messages if needed. Always check the acknowledgment mode in "Get messages":

| Mode / option | Consequence | When to use |
|---|---|---|
| Get with **requeue** | Broker returns message to queue; ordering may change, and this creates no durable backup. | Use sparingly for low-frequency sampling, aware of consumer impact. |
| Get with **ack** | Message is deleted from the queue upon fetch. | Only inside an approved migration/archival workflow with verified output capture. |
| Reject/Nack without requeue | Message may dead-letter again or be dropped depending on DLX. | Not a standard inspection action. |
| Dedicated inspection consumer / isolated copy | Preserves records safely and audits access. | Preferred for bulk analysis or sensitive payloads. |

Never test `purge` on a DLQ serving live traffic. Fetching messages via `basic.get`/Management API mutates queue state—it is not like reading an immutable database table.

### 4.4. Root-cause determination checklist

Follow this sequence instead of "replaying to see if it works":

1. **Confirm the DLQ received the expected message:** verify DLX-to-DLQ binding, routing key, vhost, and queue name; cross-check producer/consumer state.
2. **Find the first error:** use timestamps, `correlationId`, and consumer logs to locate the initial exception; avoid looking only at the final error after retries.
3. **Separate systemic vs. isolated failures:** how many events share the same schema version, order type, or downstream dependency?
4. **Assess business impact:** duplicate messages, expired windows, out-of-order arrival, already-completed transactions, or canceled orders?
5. **Define a verifiable fix:** code change, config fix, dependency recovery, or payload repair? Are tests/checks ready before replay?
6. **Record the decision:** each message group needs an approver, rationale, fix version, replay target, attempt cap, and expiration window.

## 5. Classifying failures and choosing actions

| Signal | Example | Action | Pre-replay condition |
|---|---|---|---|
| **Invalid payload** | Malformed JSON, missing required key, wrong data type | Quarantine; fix at producer or via versioned transform, keeping original | Valid schema, verified business values; never fabricate data. |
| **Schema version mismatch** | New consumer dropped v1 payload support | Deploy compatible adapter or fixed consumer | Tested against real samples confirming accurate field mapping. |
| **Transient failure** | Database timeout, HTTP 503 API | Bounded retry with backoff/TTL; DLQ if threshold exceeded | Dependency recovered, capacity sufficient; throttle to avoid flooding on recovery. |
| **Consumer bug** | `NullPointerException` on valid input | Fix and deploy code | Regression tests pass; patched version running on all target consumers. |
| **Permanent business error** | Canceled order, nonexistent entity that won't be recreated | Retain for audit / close incident; do not replay blindly | Requires explicit business sign-off if reprocessing is desired. |
| **Processed but ack failed** | DB transaction committed right before RabbitMQ disconnect | Check prior state / side-effect logs | Idempotent consumer verified not to apply side effects twice. |
| **Too many failures** | Poison message looping across waves | Stop automation, escalate to manual handling | Root cause fixed; fresh approval required before resuming. |

**Remediation principle:** prefer fixing at the producer/consumer or using a versioned, testable transformer. If payload patching is unavoidable for replay, store the **immutable original**, edited copy, diff, rationale, and approver. Never alter monetary figures, identities, or business states just to pass validation.

### Automated retry vs. operational replay

Automated retry can be handled by Spring Retry, container retry interceptors, or TTL/DLX queues. For short-lived faults, cap attempts and apply backoff; route to DLQ when exhausted. Operational replay is a deliberate new action after root cause is known and conditions are met, typically targeting an approved `eventId` list or batch.

Never wire a DLQ straight back into a work queue with an unbounded auto-consumer: the `work → DLQ → work` loop can cycle forever, congesting RabbitMQ and amplifying side effects. With TTL retry queues, remember TTL/DLX timing depends on queue settings and message position; do not treat it as a millisecond-precision timer.

## 6. Controlled production replay workflow

A solid workflow separates **investigation**, **preparation**, **execution**, and **reconciliation**. Example internal policy for a replay batch:

| Sample rule | Illustrative value | Purpose |
|---|---|---|
| Approved list | Specific `eventId` list or reviewed filter | Avoids replaying the entire DLQ. |
| Batch size | Max 100 messages | Limits blast radius if the fix is incomplete. |
| Rate limit | Max 10 messages/second | Prevents downstream load spikes. |
| Replay budget | Max 2 operational replays per `eventId` | Stops looping poison messages. |
| Success condition | Broker confirms ACK with no `basic.return`; then target consumer succeeds | Separates "published" from "business completed." |
| Audit | `batchId`, `eventId`, original hash, approver, fix ID, confirm outcome, timestamp | Full traceability and safe batch halt/abort. |

Numbers are **example settings**—tune them to consumer capacity, traffic, and data criticality.

### Step 1 — Lock scope and recovery point

- Snapshot metrics and capture identifying details for target messages, including payload hash and schema version; archive originals safely whenever modifying content.
- Pick replay destination from an allowlist of exchanges/routing keys. Never accept arbitrary exchange or routing key names from user/HTTP inputs.
- Reconcile error counts, duplicate `eventId` occurrences, current business states, and ordering dependencies across events.
- For FIFO queues or order-sensitive flows, schedule per aggregate/order; random replay can corrupt state even when individual messages are valid.

### Step 2 — Fix and verify

For each failure class, prepare a reproducible fix (code patch / schema migration / transformer). Test using masked data in a test environment with representative messages. Verify repeated failures, duplicates, and downstream unavailability too.

If patching payloads, keep the business `eventId` stable for deduplication; generate a fresh transport `messageId` per app conventions without forging broker-owned headers like `x-death`. Add dedicated replay metadata instead: `replay-batch-id`, `replay-attempt`, `replayed-at`, `original-event-id`.

### Step 3 — Approve and lock the batch

Persist a batch record with status `APPROVED`, message list, approver, reason, and throttling limits. Run the job only when the batch is approved and dependencies pass health checks. Keep a kill switch, cap concurrency and prefetch; start with a small pilot batch and scale up once results look healthy.

If tooling reads directly via `basicGet(queue, autoAck=false)`, RabbitMQ **only returns the head message**—it does not support arbitrary lookup by `eventId`. If you must pick individual IDs, build a dedicated quarantine/index/staging store or controlled staging workflow; never scan a live queue and ack non-matching messages.

### Step 4 — Publish, confirm, and ack source in the right order

```mermaid
sequenceDiagram
    participant O as Operator / Replay job
    participant D as DLQ (source)
    participant X as Work exchange
    participant W as Work queue
    participant C as Consumer
    O->>D: Receive message with manual ack
    D-->>O: Body + metadata + deliveryTag
    O->>O: Check approval, transform, idempotency, budget
    O->>X: Publish (mandatory=true, correlation data)
    X-->>O: Publisher confirm + (if any) basic.return
    alt Confirm ACK and not returned
        O->>D: basicAck original
        X->>W: Route / enqueue
        W->>C: New delivery
        C-->>W: Ack after business processing
    else NACK, timeout, or returned
        O->>D: basicNack(requeue=true), audit and pause/throttle
    end
```

**Common pitfall:** publisher confirm ACK means the broker accepted/handled the publish at the broker level per confirm semantics; it **does not** guarantee the consumer succeeded. When `mandatory=true` and the broker cannot route the message, it can come back via `basic.return` even though the publish got a confirm ACK. Only ack the original after verifying **both confirm and no return**. To prove business completion, track processing state by `eventId` at the consumer or audit store.

In the failure window where "publish succeeded but the process crashed before ACKing the DLQ," both the original and replayed copy can exist. That is why the design still requires an **idempotent consumer** and cannot claim to be `exactly-once`.

### Step 5 — Reconcile and close the batch

Distinguish three counts:

1. `selected`: messages included in the approved batch.
2. `republished`: received confirm ACK and not returned; original acked after confirmation.
3. `processed`: target consumer completed business logic and acked.

Reconcile by `eventId` rather than merely watching the DLQ shrink or the work queue empty out. Record unresolved failures, replays that triggered new dead letters, and batch stop timestamps. If error rate or latency spikes, pause the batch and investigate before resuming.

## 7. Java example: republishing an approved message

The snippet below illustrates the **replay publish step**. Assume an operational job fetched the source message with manual ack, verified the batch/`eventId`, and patched/validated the payload. This method only publishes and confirms; the job holding the source delivery is responsible for calling `basicAck` **after this method returns successfully**. If it throws, the job should `basicNack(requeue=true)` or allow requeue on channel loss.

Enable publisher confirms and returns:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

```java
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ApprovedReplayPublisher {
    private final RabbitTemplate rabbitTemplate;

    public ApprovedReplayPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishApproved(
        Message original,
        byte[] validatedBody,
        String eventId,
        String approvedBatchId,
        int newReplayAttempt
    ) throws Exception {
        // These inputs MUST already be validated by the replay job:
        // approved batch, permitted eventId, valid payload,
        // replay count within budget, publish target on allowlist.
        MessageProperties props = new MessageProperties();
        props.setContentType("application/json");
        props.setContentEncoding(StandardCharsets.UTF_8.name());
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        props.setMessageId(UUID.randomUUID().toString());
        props.setCorrelationId(
            original.getMessageProperties().getCorrelationId()
        );

        props.setHeader("event-id", eventId);
        props.setHeader("replay-batch-id", approvedBatchId);
        props.setHeader("replay-attempt", newReplayAttempt);
        props.setHeader("replayed-at", Instant.now().toString());

        // Create fresh MessageProperties so x-death, deliveryTag,
        // redelivered, etc. from the prior delivery/journey are not copied.
        Message replay = new Message(validatedBody, props);
        CorrelationData correlation =
            new CorrelationData(UUID.randomUUID().toString());

        rabbitTemplate.send(
            OrderRabbitTopology.WORK_EXCHANGE,
            OrderRabbitTopology.WORK_KEY,
            replay,
            correlation
        );

        CorrelationData.Confirm confirm =
            correlation.getFuture().get(10, TimeUnit.SECONDS);

        if (!confirm.isAck()) {
            throw new IllegalStateException(
                "Broker NACK: " + confirm.getReason()
            );
        }
        if (correlation.getReturned() != null) {
            throw new IllegalStateException(
                "Message unroutable: " +
                correlation.getReturned().getReplyText()
            );
        }

        // Only confirms PUBLISH succeeded; does not guarantee
        // the target consumer completed business processing.
    }
}
```

This method uses Spring AMQP with correlated publisher confirms. When publisher returns and `mandatory` are active, Spring AMQP attaches the returned message to the matching `CorrelationData` before completing the confirm future. If using custom callbacks/channels, make sure returns and confirms still correlate to the **exact publish**.

In real applications, if the original payload uses a content type other than JSON or needs business headers preserved, define an explicit **header allowlist**. Never copy `MessageProperties` wholesale from the old delivery because it carries broker-managed headers/properties that can distort history. Business `eventId` must remain stable across replays even though transport `messageId` changes.

### 7.1. Connecting to the DLQ job's manual ack

The control flow below is **pseudocode**, showing ordering and business boundaries; implement it using a bounded manual consumer or internal replay tool:

```text
for each APPROVED event in this replay batch, while budget is available:
    delivery = receiveFromSourceWithManualAck()
    if delivery is not approved or does not match the batch:
        keepSafelyForReview(delivery)  // do not ack/delete by mistake
        stopOrSkipUsingAnExplicitQuarantineDesign()
        continue

    validateCurrentBusinessState(delivery.eventId)
    repaired = applyVersionedFixAndValidate(delivery.body)
    assertReplayBudgetNotExceeded(delivery.eventId)

    try:
        publishApproved(delivery, repaired, eventId, batchId, attempt)
        persistAudit("PUBLISH_CONFIRMED", eventId, batchId)
        basicAck(delivery.tag, multiple=false)
        persistAudit("SOURCE_ACK_REQUESTED", eventId, batchId)
    catch publish-or-confirm-error:
        basicNack(delivery.tag, multiple=false, requeue=true)
        persistAudit("REPLAY_FAILED", eventId, batchId)
        pauseBatchAndAlert()

afterwards:
    reconcileWithDestinationConsumerByEventId()
```

A real job must explicitly handle **audit persisted but ack failed**, or **ack succeeded but audit write failed**. Allow safe retries using idempotency keys and a batch state machine; never treat the basic call order above as an atomic distributed transaction between RabbitMQ and a database.

For delayed retries, once approved to retry, you can publish to a TTL retry exchange/queue with a DLX returning to the work exchange, while still keeping a counter/budget and routing to a DLQ once exhausted. Do not use a TTL queue to infinitely auto-replay quarantined messages.

## 8. Idempotency: mandatory prerequisite for safe replay

Suppose `OrderCreated(eventId=evt-77)` wrote an order to the DB, then the RabbitMQ connection dropped right before `basicAck`. The broker may redeliver the original; a later operational replay could create yet another copy. If every delivery adds loyalty points or deducts inventory, data becomes corrupt.

Design consumers around a **stable event identifier**. When business effects live in the same database, a clean approach is a unique `event_id` key executed inside the **same transaction**:

```sql
CREATE TABLE processed_events (
    event_id VARCHAR(128) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Pseudocode SQL in PostgreSQL syntax, executed in 1 transaction:
INSERT INTO processed_events(event_id)
VALUES (:eventId)
ON CONFLICT DO NOTHING;

-- If inserted row count = 0:
--   event already recorded; skip duplicate side effect.
-- If inserted row count = 1:
--   perform business updates in the same transaction,
--   then COMMIT before ACKing RabbitMQ.
```

If side effects touch external systems (emails, payments, REST calls), a single DB transaction cannot span the external service. In that case, use receiver-supported idempotency keys, outbox/inbox tables, or state reconciliation before re-invoking. Never check `existsById` outside a transaction and write afterward, because two concurrent consumers can pass the same check simultaneously.

Distinguish three duplicate sources: broker redelivery; new message published by a replay job; and producer resending the same event. Your idempotency design must withstand all three.

## 9. Observability, alerting, and operational permissions

Key signals:

| Signal | Meaning | Suggested response |
|---|---|---|
| `dlq_messages_ready`, `dlq_messages_unacked` | DLQ backlog or tool holding unacked deliveries | Check dead-letter rate, active consumers/tools, and unacked age. |
| Oldest message age | Risk of SLA breach and stale business data | Prioritize triage and reconciliation; do not replay blindly by age. |
| Dead-letter count by `reason`/queue | Separates invalid payload, TTL, delivery limit | Look for schema shifts, bugs, TTL settings, or retry loops. |
| `replay_attempts_total` by result | Whether replays succeed, return, or NACK | Halt batch if failure rate crosses threshold. |
| Consumer errors and processing latency | Downstream impact after replay | Throttle, pause, and investigate new root causes. |
| Duplicates skipped | Whether idempotency is blocking repeat effects | Cross-check against replay and redelivery counts. |

Metric names are application suggestions, not a claim that RabbitMQ exports those exact names verbatim. Collect queue metrics from RabbitMQ Management/Prometheus plugin and emit app metrics via Micrometer. Never put `eventId`/`messageId` into a **metric label**, or cardinality explodes unboundedly; use structured logs and traces for per-message identifiers.

Separate RBAC roles for read/investigation, batch approval, and replay execution. Audits must answer: **who approved**, **why**, **what the original looked like**, **what changed**, **where it was sent**, and **what confirmation came back**. Guard `purge`, policy edits, and publishing to production exchanges; never expose a public replay endpoint.

### Common mistakes

- **ACKing the original before publishing:** crashing in between permanently loses recovery from the DLQ.
- **Checking only publisher ACK:** the broker can confirm a publish that never routed to any queue; check `basic.return` when using `mandatory`.
- **Copying raw `x-death` headers:** pollutes message provenance; store replay history in audit records or dedicated app headers.
- **Replaying the entire DLQ after a deploy:** can resend invalid, expired, or already-completed messages.
- **Nack `requeue=true` in a hot loop:** provides no backoff and can saturate workers/logs.
- **Using `x-death.count` as the sole attempt counter:** redeliveries, fresh publishes, and dead-letters from other queues produce different histories.
- **Assuming an empty queue means success:** messages could be unacked, dropped during routing, or still failing at the target consumer.

## 10. Practice: selectively recovering a failed batch

### Exercise

Suppose `orders.dlq` holds 12 events. Seven v1 events have `customerId` as a string while the new consumer expects a nested object; three events failed due to a DB timeout; two events belong to canceled orders.

Build a plan:

1. Generate a triage report across all 12 messages by `eventId`, `x-first-death-reason`, schema version, error timestamp, and order status; correlate logs with `x-death`.
2. For the seven v1 events: write a tested v1 → v2 transform; deploy a compatible consumer or apply the approved transform. Keep originals and diffs.
3. For the three timeout events: verify DB recovery and check whether DB effects committed before ack was lost; replay slowly with idempotency.
4. For the two canceled orders: keep quarantined or close the incident per business decision; **do not** replay by default.
5. Run a pilot batch of 2 messages, verify publisher confirm + routing + business completion, then scale up; halt if new DLQ entries or target errors appear.
6. Close with a report of `selected`/`republished`/`processed`, remaining quarantined items, blocked duplicates, and approver audit trail.

### Mandatory test cases before rollout

| Test | Expected observation |
|---|---|
| Consumer receives invalid schema and rejects `requeue=false` | Message lands in DLQ via matching binding with proper dead-letter metadata. |
| Approved replay, exchange and binding exist | Publisher confirms ACK, not returned; source acked only after result. |
| Publish target has no binding | Mandatory return detected; source not deleted, batch logs error. |
| Broker/connection drops before confirm | Source not acked; bounded retry, audit logged, reconciled on recovery. |
| Publish succeeds but job crashes before source ack | Duplicate may occur; consumer applies business side effect only once. |
| Message not in batch / budget exhausted | Not published, source not deleted improperly; kept for investigation. |
| Target consumer still fails after replay | Message re-quarantined; replay job stops at threshold without infinite loops. |

**Self-check questions:** Why is `confirm.isAck() == true` insufficient to delete the original from the DLQ? Why must two messages with the same `eventId` but different `messageId` still be treated as potential duplicate side effects? If the DLQ spikes due to an outage, what evidence guides choosing timed retries versus batched replay?

## 11. Key takeaways

The **inspect → classify → fix → approve → replay → reconcile** workflow is the responsible way to handle a DLQ. In Spring AMQP, `RabbitTemplate` handles publishing and confirms, `@RabbitListener` with manual acknowledgment controls deliveries, and exchanges/queues/bindings determine routing. Only with root-cause visibility, current business state checks, idempotency, and post-replay observability does replaying messages truly contribute to a reliable asynchronous system.

**Official references:**

- RabbitMQ — Dead Letter Exchanges: https://www.rabbitmq.com/docs/dlx
- RabbitMQ — Consumer Acknowledgements and Publisher Confirms: https://www.rabbitmq.com/docs/confirms
- RabbitMQ — Time-To-Live and Expiration: https://www.rabbitmq.com/docs/ttl
- Spring AMQP — Reference Documentation: https://docs.spring.io/spring-amqp/reference/
