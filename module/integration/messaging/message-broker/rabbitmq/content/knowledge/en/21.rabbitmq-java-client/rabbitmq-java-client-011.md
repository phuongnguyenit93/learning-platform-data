# Messages Sent During Connection Loss and the Application's Responsibility to Persist and Resend

> **Chapter:** RabbitMQ Java Client  
> **Scope:** Producers using the RabbitMQ Java Client and AMQP 0-9-1 protocol; managing messages before and after disconnects, receiving publisher confirms, durable persistence, and controlled resending.

## 1. Problem to Solve

Suppose the order service just saved order `ORD-1024` to the database and emitted the `order.created` event via RabbitMQ. Right when `channel.basicPublish(...)` is called, the network between the service and the broker drops. When connectivity recovers, the application must answer three questions:

1. Did RabbitMQ actually receive the event and take responsibility for it?
2. If no confirmation arrived, where is the event content stored so it can be resent?
3. If the event is resent when the broker had actually received the first attempt, how does the system prevent business side effects from executing twice?

Connection errors can happen **before writing to the socket**, **while bytes are in transit**, or **after the broker received the message but before the publisher received the reply**. The last two cases may be indistinguishable from an I/O error alone. Therefore, a successful `basicPublish` call is not equivalent to the broker receiving and storing the message.

### Learning Objectives

After this lesson, the learner will be able to:

- Distinguish the Java Client's **automatic connection/topology recovery** from the application's responsibility to **persist and resend data**.
- Explain the *indeterminate outcome* state during disconnects and why resending can produce duplicates.
- Design a reliable event-publishing flow using **publisher confirms**, **mandatory returns**, a **transactional outbox**, **bounded retries**, and **consumer idempotency**.
- Build test plans covering network drops, broker downtime, application restarts, and unroutable messages.

## 2. What Does `basicPublish` Actually Guarantee?

In AMQP 0-9-1, `Channel.basicPublish(...)` sends frames asynchronously. The method returning normally **is not a receipt from RabbitMQ**. Even if bytes were written into the TCP buffer, they may not yet have reached the broker, been routed, or been persisted durably.

| Milestone in Message Lifecycle | What Is Known | What Cannot Yet Be Concluded |
| --- | --- | --- |
| Payload created in application | Data exists to send right now | If the process crashes, will the data survive? |
| `basicPublish` returns | Java Client processed the send call without immediate error | Did the broker receive, route, and store the message? |
| Broker sends `basic.return` with `mandatory=true` | Message could not route to a queue per return conditions | Must not be marked sent successfully merely because a confirm follows |
| Broker sends **publisher `basic.ack`** | Broker accepted responsibility under publisher confirm semantics | Did the consumer complete business execution successfully? |
| Consumer sends **consumer `basic.ack`** | Consumer told the broker the delivery was handled | Was the publisher necessarily notified of the business outcome? |

**Publisher confirms** and **consumer acknowledgements** are two independent mechanisms. For persistent messages routed to a durable queue, confirmation relates to the broker guaranteeing persistence per that queue type's mechanism; for quorum queues, confirmation ties to quorum replicas accepting the message. Confirm does not prove the consumer finished its task.

An easily missed scenario: a message sent to an existing exchange matches no binding. With `mandatory=false` (the default), it may be dropped (or handled by an alternate exchange if configured), **even though the publisher still receives `basic.ack`**. When business logic requires at least one queue to receive the message, enable `mandatory=true` and handle `basic.return`.

## 3. What Does the Java Client Automatically Recover on Disconnect?

The RabbitMQ Java Client supports **automatic connection recovery** and **topology recovery**. Automatic recovery is enabled by default since Java Client 4.0.0; declaring it explicitly helps code readers see the intent. Upon detecting a broken connection (such as via I/O errors, socket timeouts, or missed heartbeats), the library attempts to reconnect. By default, attempts occur roughly every 5 seconds and can be configured.

```java
import com.rabbitmq.client.ConnectionFactory;

ConnectionFactory factory = new ConnectionFactory();
factory.setHost("localhost");
factory.setPort(5672);
factory.setAutomaticRecoveryEnabled(true);
factory.setTopologyRecoveryEnabled(true);
factory.setNetworkRecoveryInterval(5_000); // milliseconds

// factory.newConnection() can fail on the very first connection attempt.
// The application needs its own startup retry mechanism.
```

Upon recovery, the library can reopen connections/channels and restore listeners, publisher confirm mode, QoS, exchanges, queues, bindings, and consumers tracked in the topology cache. Operations on a **channel closed by a channel-level error** (e.g., publishing to a non-existent exchange) are not fixed automatically by network recovery.

However, **the Java Client does not maintain an outbound queue to store messages being sent during a disconnect and does not automatically resend them after recovery**:

- During the window when a connection is broken before the client detects it, send calls may still write to the socket; the broker may or may not receive them.
- While in the recovering state, new publish calls are usually rejected with exceptions; there is no automatic outbound buffer waiting for recovery.
- The library restores transport and topology, **not** the business context needed to reconstruct payloads, choose retry timing, or identify duplicate events.
- If the initial `factory.newConnection()` call fails, automatic recovery has no connection yet to restore. The application must retry initial connection creation itself.

> **Rule:** A recovered connection means only that the communication link is ready again. It **does not** prove messages sent during the outage were resent.

## 4. States That Cannot Be Inferred from Exceptions Alone

```mermaid
sequenceDiagram
    participant A as Application / Java Client
    participant B as RabbitMQ broker
    A->>B: basic.publish(eventId=evt-42)
    Note over A,B: Network breaks at an arbitrary moment
    alt Broker never received message
        Note over B: evt-42 absent
    else Broker received, confirm lost
        B--xA: publisher basic.ack
        Note over B: evt-42 already accepted
    end
    Note over A: No confirm received => outcome unknown
    A->>B: Resend evt-42 after recovery
    Note over A,B: Resending may be needed to avoid data loss; consumer must deduplicate
```

| Symptom | Can It Be Concluded? | How Application Handles It |
| --- | --- | --- |
| Exception thrown immediately on `basicPublish` | No basis to guarantee broker received it | Retain unconfirmed record, prepare retry |
| Called publish, waited for confirm, timed out | **Unknown** whether broker received it | Keep message, resend with the same `eventId` |
| Connection drops after broker confirmed yet confirm was lost | Broker received it; application **does not know** | Retry can create duplicate; consumer must be idempotent |
| Received publisher `basic.nack` | Broker did not take responsibility for that message | Schedule resend; investigate if repeated |
| Received publisher `basic.ack`, no `basic.return` | Succeeded at publish/routing layer under configured conditions | May mark outbox message as sent |
| Received `basic.return` with `mandatory=true` | Exchange could not route as expected | Do not mark sent; check binding/routing or fix configuration |

After a failure, **no deterministic answer can be extracted from TCP, `isOpen()`, or publish call counts** to prove whether a message reached the broker. The proper state for an unconfirmed message is *UNKNOWN / unconfirmed*; the safe choice when avoiding lost events is to retain and retry, then deduplicate on the consumer side.

## 5. Choosing the Right Delivery Guarantee for the Business

| Goal | Common Implementation | Trade-Off |
| --- | --- | --- |
| **At most once** – tolerate losing some messages | Send once; keep no copy for retries | Less overhead, but events can be lost on failure |
| **At least once** – prioritize no lost events | Persist durably, mark sent/delete only after confirm, retry when unconfirmed | Can deliver duplicates; requires idempotency |
| **Exactly once at business-effect level** | At-least-once combined with event IDs, unique constraints, and transactions at the processor | Higher complexity; not provided by RabbitMQ alone |

For order creation, payment recording, inventory updates, or mandatory notifications, the standard strategy is **at-least-once + idempotent consumers**. A single producer cannot tell apart "broker received it but confirm was lost"; therefore, promising "sent exactly once" via retries and network recovery alone is false.

## 6. Publisher Confirms: Knowing When RabbitMQ Took Responsibility

On each channel used to send critical messages, call `channel.confirmSelect()` **once** before publishing. RabbitMQ then replies with publisher `basic.ack` or `basic.nack` for publish sequence numbers on that channel. `multiple=true` confirms a range of sequence numbers up to and including the number in the callback.

Minimal example waiting for one message at a time:

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.nio.charset.StandardCharsets;

// channel was created on an active connection.
channel.confirmSelect(); // Configure once per channel

String eventId = "evt-42"; // Keep identical across all retries
byte[] body = "{\"orderId\":\"ORD-1024\"}"
        .getBytes(StandardCharsets.UTF_8);

AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
        .messageId(eventId)
        .contentType("application/json")
        .deliveryMode(2) // persistent; must pair with an appropriate queue
        .build();

channel.basicPublish("orders.events", "order.created", true, props, body);
channel.waitForConfirmsOrDie(10_000);

// At this point publisher confirm succeeded; still ensure no
// basic.return (mandatory=true) arrived before treating the event as routed.
```

`waitForConfirmsOrDie(timeout)` is easy to learn but limits throughput due to synchronous waiting. On timeout, `nack`, or connection failure, do not treat the message as definitely lost or definitely succeeded; apply a persistence and resend policy. Timeouts must fit actual latency, heartbeats, and broker load.

For higher throughput, use `addConfirmListener(ackCallback, nackCallback)` and `channel.getNextPublishSeqNo()` before publishing to map **channel sequence number → outbox event ID**. A `multiple=true` callback must update the entire corresponding group of sequence numbers. Confirm callbacks execute on library-managed threads, so they should only update state or enqueue work for another worker; **do not republish directly inside callbacks**. After a channel/connection error, unconfirmed sequences must return to a retryable state; sequence numbers are channel-scoped and must never serve as business event IDs.

### `mandatory` and `basic.return` Complement Confirms

For an event requiring a recipient, call `basicPublish(..., true, ...)` and register a `ReturnListener` (or the callback API for your client version). `basic.return` only reports that the message **was unroutable**; publisher `basic.ack` may still arrive afterward. Hence, marking `SENT` must require **a valid confirm and no corresponding return**.

```java
channel.addReturnListener((replyCode, replyText, exchange, routingKey,
                           properties, returnedBody) -> {
    String eventId = properties.getMessageId();
    // Look up eventId in outbox records; mark UNROUTABLE for handling.
    // Correlate via messageId when multiple publishes run concurrently.
    System.err.printf("Unroutable event=%s, reply=%d %s%n",
            eventId, replyCode, replyText);
});
```

Publishing to a **non-existent exchange** causes the broker to close the channel with a protocol error; this is not a normal `basic.return`. Verify exchange configuration, topology, and permissions rather than retrying infinitely with the same invalid setup.

## 7. Where Should the Application Persist Messages?

Keeping payloads in a `List`, `BlockingQueue`, or `ConcurrentHashMap` helps temporarily only while **the process stays alive**. If the application crashes, redeploys, loses power, or is killed by the OS, in-memory queues vanish. Guaranteeing at-least-once across application restarts typically requires **durable storage** in a database, durable log, or equivalent store.

For workloads already using a relational database, the **transactional outbox** solves another problem: business state updated successfully yet the event was not published in time. The application writes the business change and an outbox event **inside the same database transaction**:

```mermaid
flowchart TD
    A[Receive create-order request] --> B[BEGIN transaction]
    B --> C[Insert/update order]
    C --> D[Insert outbox event in same transaction]
    D --> E[COMMIT]
    E --> F[Outbox worker claims PENDING event]
    F --> G[Publish with fixed eventId]
    G --> H{Confirm ACK and no return?}
    H -->|Yes| I[Mark SENT in database]
    H -->|No, timeout, disconnect| J[Retain event and schedule retry]
    J --> F
```

Here, **saving to the outbox happens before** sending over RabbitMQ. Publishing updates the record's status only after reliable proof arrives. If updating the status to `SENT` fails after the broker already received the message, the next run may republish it; this remains safe when downstream consumers are idempotent.

Illustrative PostgreSQL table schema:

```sql
CREATE TABLE message_outbox (
    event_id UUID PRIMARY KEY,
    aggregate_id VARCHAR(100) NOT NULL,
    exchange_name VARCHAR(255) NOT NULL,
    routing_key VARCHAR(255) NOT NULL,
    payload JSONB NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    attempt_count INT NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    locked_until TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    sent_at TIMESTAMPTZ
);

CREATE INDEX idx_outbox_ready
    ON message_outbox (status, next_attempt_at);

-- Write business update + INSERT outbox in the SAME transaction.
BEGIN;
INSERT INTO orders (id, status) VALUES (:order_id, 'CREATED');
INSERT INTO message_outbox (
    event_id, aggregate_id, exchange_name, routing_key, payload
) VALUES (
    :event_id, :order_id, 'orders.events', 'order.created',
    CAST(:json_payload AS jsonb)
);
COMMIT;
```

Columns and the `orders` table are illustrative; in real deployments, keys, serialization, transactions, and schemas must match the application. Store all payload/metadata needed to **reconstruct the exact same event**, rather than re-reading the latest mutable state and producing different content during retries.

### Outbox State Model

| Status | Meaning | Next Action |
| --- | --- | --- |
| `PENDING` | Persisted durably, no valid confirm yet | Worker may claim and publish |
| `IN_FLIGHT` | Worker holds a lease to publish/await confirm | Time-bounded; expired lease returns to retry |
| `SENT` | Confirm succeeded, no corresponding return | Retain for auditing or prune per retention |
| `RETRY` | Unconfirmed / transient error | Wait until `next_attempt_at`, then claim again |
| `FAILED` | Retry budget exhausted or config error needing intervention | Alert, fix root cause, and allow controlled replay |

When multiple instances run concurrently, use **atomic claiming** via row locks/`SKIP LOCKED`, bounded leases, or equivalent mechanisms so two workers do not continuously claim the same record. Renew leases properly if publishing/confirming takes longer. After a crash, expired `IN_FLIGHT` records must become eligible again; never leave them stuck forever.

## 8. Resend Flow in a Java Application

The pseudo-code below intentionally separates RabbitMQ Client responsibilities from the outbox store. Methods like `claimReady`, `markSent`, `scheduleRetry`, and `markUnroutable` must be implemented with database transactions; they are not built-in RabbitMQ Java Client APIs.

```java
// Runs inside an outbox worker using a dedicated publisher channel.
// Case where one worker sends one message at a time on the channel.
void publishPending(Channel channel, OutboxStore store) throws Exception {
    channel.confirmSelect(); // Only needs to be configured once when creating the channel

    while (running) {
        OutboxEvent event = store.claimReady(); // Includes lease and post-crash retry
        if (event == null) {
            waitForNextPollingCycle();
            continue;
        }

        // eventId and payload remain unchanged across attempts.
        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                .messageId(event.eventId())
                .deliveryMode(2)
                .contentType("application/json")
                .build();

        try {
            // ReturnListener is registered during channel setup and records
            // any eventId received via basic.return into the outbox/sync mechanism.
            channel.basicPublish(event.exchange(), event.routingKey(),
                    true, props, event.payload());

            channel.waitForConfirmsOrDie(10_000);

            if (store.wasReturned(event.eventId())) {
                store.markUnroutable(event.eventId());
            } else {
                store.markSent(event.eventId());
            }
        } catch (Exception error) {
            // Uncertain whether broker received it. Keep eventId intact.
            store.scheduleRetry(event.eventId(), error);
            // When the channel is no longer usable, obtain/wait for a valid
            // channel before the next publish cycle.
            if (!channel.isOpen()) {
                break;
            }
        }
    }
}
```

This is an **algorithmic skeleton**, not a complete copy-pasteable Java class: `OutboxStore`, `OutboxEvent`, scheduling, and channel lifecycle are application abstractions. Real implementations must handle races between `basic.return` callbacks, publisher confirms, and outbox transactions so a return is never missed. The simplest approach when learning is **one in-flight publish awaiting confirm per channel**, storing return markers by `messageId`, and finalizing status after both signals are accounted for. In high-throughput systems, track pending events by ID, manage confirm sequence numbers, and coordinate state updates sequentially or with proper synchronization.

Reuse connections and channels in line with the application lifecycle rather than creating a new TCP connection per message. Avoid sharing a single `Channel` for concurrent publishing across threads: the Java Client warns about interleaved frames, out-of-order sequences, and corrupted confirm tracking. Use dedicated channels per publisher or partition channels cleanly across threads.

### Mandatory Operation Order

1. **Durably persist** the business event before reporting business completion.
2. **Claim** a batch of due outbox records, bounding in-flight counts.
3. **Publish** with an immutable `eventId`/`messageId` and persistent delivery when appropriate.
4. **Await or track confirms** while catching `basic.return` where routing is required.
5. **Mark `SENT`** only on valid confirm with no return; otherwise retain for retry/investigation.
6. **Restart/recovery:** find records not yet `SENT` that are eligible, and continue publishing with the same ID.

**Note on transaction boundaries:** `COMMIT` to the application database and publisher confirm from RabbitMQ do not form an atomic distributed transaction. An outbox prevents lost events between the two systems via persist-first, resend, and idempotency; it does not eliminate potential duplicates.

## 9. Controlled Retries: When and How to Resend

Do not put `while(true) basicPublish(...)` immediately on exception. When the broker is unreachable, tight-loop retries burn CPU/network and flood logs; when the broker returns, the accumulated burst can overload the system.

Minimum policy guidelines:

- **Exponential backoff with jitter:** e.g., base intervals of 1, 2, 4, 8, 16, 30 seconds with slight randomization so instances do not retry in lockstep; cap at a maximum delay.
- **Limit in-flight messages:** throttle records awaiting confirm and send rate to broker capacity; with a database outbox, monitor backlog thresholds and record age.
- **Classify errors:** disconnects, timeouts, or temporary broker overload are retryable; wrong exchange names, missing permissions, missing bindings, or bad schemas must be fixed instead of looping infinitely.
- **Separate retry budget from data retention:** once automatic retries are exhausted, transition to `FAILED` for alerting/investigation—**never silently delete** critical events.
- **Time-bound operations and clean cancellation:** on shutdown signal, stop claiming new records, settle/finalize in-flight items within budget, and rely on the outbox after restart.
- **Observe flow control:** RabbitMQ resource alarms can block publishing; timeouts and backpressure must reflect broker health rather than treating every slow publish as a network failure.

Simple formula example (assuming `attempt` starts at 1):

```text
baseDelay = min(30 seconds, 1 second * 2^(attempt - 1))
retryDelay = baseDelay + random(0 .. 25% * baseDelay)
nextAttemptAt = now + retryDelay
```

Messages with strict SLAs need explicit expiration tracking and handling; automatically retrying hours later may no longer fit business context. If event ordering per order is required, design a serialization strategy by `aggregateId` or controlled streams: an older retried event could otherwise arrive after a newer event if independent workers publish concurrently.

## 10. Resending Means Preventing Duplicate Processing on the Consumer

Consider two publish attempts sharing `eventId = evt-42`:

1. The first attempt was stored and delivered by the broker, yet publisher `basic.ack` was lost due to a network drop.
2. The producer sees a timeout and keeps the outbox event in `RETRY`.
3. After recovery, the producer resends the same `evt-42`.
4. The consumer may see two deliveries even though the producer had only one business event.

Consumers must deduplicate using a **durable and immutable** event identifier (`messageId` or an ID inside the payload), rather than relying solely on the `redelivered` flag. That flag indicates broker redelivery of a delivery; it **does not** detect two separate publishes of the same event.

A common approach uses a `processed_events` table with a unique key `(consumer_name, event_id)` and updates business state in the **same transaction**:

```sql
BEGIN;

-- Unique constraint prevents the same consumer from applying an event twice.
INSERT INTO processed_events (consumer_name, event_id)
VALUES ('billing-service', :event_id)
ON CONFLICT DO NOTHING;

-- If INSERT already existed: skip side effects and COMMIT.
-- If new INSERT succeeded: execute business updates here,
-- in the same transaction as processed_events.

COMMIT;
```

Only **after commit succeeds** does the consumer send `basicAck` for the current delivery. If commit succeeds yet ack is lost, the broker can redeliver and the idempotent handler skips duplicate mutation. External side effects outside the database—such as calling payment APIs or sending emails—additionally require target-service idempotency keys or another outbox; a SQL constraint alone cannot stop external calls from firing twice.

## 11. Experiments for Handling Connection Loss

You can run RabbitMQ in a lab environment, build a producer with a database-backed outbox, and a consumer recording received `eventId` values. For each scenario, record `eventId`, publish attempts, publisher ack/nack/return, outbox status, and actual business side effects at the consumer.

| Scenario | How to Perform | What to Observe |
| --- | --- | --- |
| Broker down when application starts | Stop broker before `newConnection()` | Initial connect fails; app needs its own startup retry; outbox stays intact |
| Network drops before publish | Block connectivity or stop broker, then publish | Publish fails/unconfirmed; event remains in outbox |
| Network drops while awaiting confirm | Send event then cut network before ack arrives | Event sits in uncertain state, then retries with the same `eventId` |
| Broker recovers | Restore network and wait for recovery | Connection returns; outbox worker actively replays non-`SENT` events |
| Producer crashes | Kill process after outbox commit yet before marking `SENT` | Restart still finds the event and publishes it |
| Wrong routing key, `mandatory=true` | Send to existing exchange with no matching binding | Receives `basic.return`; do not mark `SENT` even if publisher ack arrives |
| Non-existent exchange | Send with wrong exchange name | Channel error; fix config before retrying |
| Duplicate received | Intentionally send the same `eventId` twice | Consumer applies business update only once |

**Satisfactory outcome:** once the system resumes, every critical event committed to the outbox is either `SENT` or observably pending; nothing vanishes silently. Having more deliveries than original events is valid, provided business side effects remain controlled.

## 12. Observability and Operations

A reliable retry system needs visibility into **event status**, not just TCP connection status. Useful metrics:

| Metric / Alert | Purpose |
| --- | --- |
| `outbox_pending_count`, `outbox_retry_count`, `outbox_failed_count` | Track backlog and records needing intervention |
| `oldest_unsent_age_seconds` | Detect stuck events even when overall send volume is low |
| `publisher_confirm_latency`, `publisher_nack_total` | Measure broker confirmation latency and reliability |
| `publisher_return_total` by exchange/routing key | Detect routing misconfigurations |
| `connection_recovery_total`, `connection_down_duration` | Identify prolonged connectivity incidents |
| `publish_retry_total`, `consumer_duplicate_total` | Evaluate retries and idempotent behavior |

Logs should include `eventId`, `aggregateId`, attempt count, exchange, routing key, confirm state, and failure cause; never log payloads with sensitive data. Alerting on **oldest unsent event age**, `FAILED` rate, `basic.return` rate, and confirm latency reflects real event-delivery health far better than a simple "RabbitMQ connection open" gauge.

## 13. Common Mistakes

| Mistake | Consequence | Correction |
| --- | --- | --- |
| Assuming `automaticRecoveryEnabled(true)` resends every `basicPublish` | Messages lost during disconnects | Persist in an outbox and manage retries in the application |
| Deleting event immediately when `basicPublish` throws no exception | Broker may not have received or persisted it | Wait for publisher confirms and check routing |
| Checking confirms only without checking returns | Event enters no queue yet still gets confirmed | Use `mandatory=true` and return handler if routing is required |
| Generating a new event ID on timeout before retrying | Consumer struggles to detect duplicates | Keep the event's immutable business ID |
| Using an in-memory queue as the sole source | Data lost on application restart | Use durable storage/outbox |
| Republishing directly inside the confirm callback | Stalls I/O/callback threads | Delegate retry work to a separate worker |
| Multiple threads sharing one channel and publishing concurrently | Corrupted frames or broken confirm sequence tracking | Dedicated channel per thread or proper serialization |
| No backlog or retry caps | Broker recovers and immediately gets overloaded again | Backoff, jitter, max in-flight, backlog monitoring |
| Non-idempotent consumer | Orders updated, charges made, or emails sent twice | Unique event ID and transactions / idempotency keys |

## 14. Self-Check and Hands-On Exercise

**Question 1.** `basicPublish` returns normally, yet one second later the application detects connection loss. Can the event be marked `SENT`? Explain using publisher confirms.

**Question 2.** Why must `mandatory=true` be paired with a return handler even when publisher confirms are enabled?

**Question 3.** A service saves an order to the database and crashes before publishing the event. Which transaction does an outbox use to eliminate this failure point?

**Question 4.** The broker persists a message and sends publisher ack, yet the ack gets lost. What will the producer do, and what guarantee must the consumer provide?

**Exercise:** Build a Java producer with a durable outbox, publisher confirms, and `mandatory=true`. Generate a unique UUID `eventId` per business event. Intentionally stop RabbitMQ right after the outbox commits, then start it again. Verify the event is sent after recovery, outbox data survives restarts, and a retry does not cause the consumer to apply the same business update twice. Add an `oldest_unsent_age_seconds` metric and an alert when events exceed age limits.

### Key Takeaway

The application must proactively **persist first, confirm second, and resend anything unconfirmed**. The RabbitMQ Java Client can recover connections/channels and topology, but it does not hold outbound messages on your behalf to replay after errors. For critical events, the practical pattern is **transactional outbox + publisher confirms + return checks + controlled retries + idempotent consumers**.

## Official References

- [RabbitMQ Java Client API Guide – Automatic Recovery and Effects on Publishing](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ – Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ – Publishers](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ Tutorial #7 (Java) – Reliable Publishing with Publisher Confirms](https://www.rabbitmq.com/tutorials/tutorial-seven-java)
