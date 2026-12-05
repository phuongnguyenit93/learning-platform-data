# Unacked Messages When a Consumer Loses Connection

**Chapter:** Consumer Acknowledgments

**Scope:** Spring AMQP (`spring-rabbit`), RabbitMQ AMQP 0.9.1, `@RabbitListener`, and listener containers.

Imagine `order-service` publishes an `order.created` event using `RabbitTemplate`. `notification-service` receives the message, starts writing to the database, and then the JVM unexpectedly dies. In the RabbitMQ Management UI, that message had appeared as **Unacked**. Is the message lost? Will RabbitMQ resend it? If the worker already committed the DB write before sending ACK, what happens?

The answer depends on **the acknowledgement mode and channel/connection state**:

- With **AMQP-level manual acknowledgement**, when **the channel or connection holding a delivery closes**, RabbitMQ automatically returns all **unacked** deliveries back to the queue for redelivery—even without a `basic.nack` command from the consumer.
- Connection loss **is not always detected immediately**. During the heartbeat/TCP timeout window while determining whether the client is dead, the broker may still display messages as **unacked**.
- If the broker already received the ACK before the connection dropped, the message is settled and will not be automatically requeued merely because the consumer disappeared.
- If using **RabbitMQ automatic acknowledgement** (`autoAck=true`, corresponding to `AcknowledgeMode.NONE` in Spring AMQP), the broker considers the delivery settled upon sending; there is no equivalent redelivery guarantee when the consumer dies.
- **Redelivery does not guarantee exactly-once.** A message that already caused side effects can still be redelivered if the ACK arrived late or was lost.

This lesson dives into the lifecycle of unacked deliveries, connection-loss scenarios, `prefetch`, ACK/NACK, Spring AMQP listener containers, queue types, and practical verification to build reliable asynchronous processing systems.

## 1. State model: Ready, Unacked, and Acknowledged

A message entering a queue is not automatically deleted when the broker pushes it to a consumer. In modes requiring consumer ACKs, RabbitMQ tracks which deliveries have been **delivered but not yet confirmed**.

| State / concept | Meaning | Can the broker immediately deliver it to another consumer? |
| --- | --- | --- |
| **Ready** | Message sits in the queue, ready for dispatch | Yes, if an eligible consumer is available |
| **Unacked** | Broker delivered the message over a channel and awaits final ACK/NACK | Normally **no**; it still belongs to an outstanding delivery |
| **Acknowledged** | Broker received a valid `basic.ack`, completing the delivery | No; message has been removed from the queue |
| **Requeued** | An unfinished delivery was returned to the queue | Yes, once eligible for dispatch |
| **Dead-lettered** | Message was rejected/expired/limit-exceeded and routed via DLX when configured | No longer a delivery on the original queue; check the DLQ |
| **Discarded** | Message was dropped per matching settings/scenario | No; can be lost without a DLX or other safeguard |

```mermaid
flowchart TD
    P[Producer: RabbitTemplate] --> E{{Exchange}}
    E --> Q[(Queue: Ready)]
    Q -->|basic.deliver with manual acknowledgements| U[Unacked<br/>bound to channel]
    U -->|basic.ack received by broker| DONE[Removed / Acknowledged]
    U -->|basic.nack/reject requeue=true| Q
    U -->|Channel/connection closes| Q
    U -->|reject/nack requeue=false| DL{Has valid DLX?}
    DL -->|Yes| DLQ[(Dead-letter queue)]
    DL -->|No| DROP[Discard]
```

**Do not confuse a message leaving `Ready` with business completion.** A message stays `Unacked` while the handler runs. When the connection drops and the broker closes the channel, that message can reappear in `Ready`.

### 1.1. ACKs are scoped to a channel

Every delivery on an AMQP channel has a broker-assigned **`deliveryTag`**. A consumer ACKs via:

```java
channel.basicAck(deliveryTag, false);
```

Here `false` means **`multiple=false`**, confirming only the delivery with that specific tag.

Three critical rules:

1. A delivery tag **is meaningful only within the channel where the message was delivered**.
2. Never use an old channel's tag to ACK on a new channel after reconnect. Doing so can cause `PRECONDITION_FAILED - unknown delivery tag`, causing the broker to close the new channel.
3. ACKing the same delivery tag twice or accidentally batch-ACKing multiple deliveries can also close the channel, causing **other unacked deliveries on that channel to requeue**.

### 1.2. Publisher confirms are a separate matter

`RabbitTemplate` can use publisher confirms to learn whether the broker accepted a publish. However, **publisher ACK** flows **broker → producer**, whereas **consumer ACK** flows **consumer → broker**.

```text
Producer  --basic.publish-->  RabbitMQ  --basic.deliver-->  Consumer
Producer  <--publisher ack--  RabbitMQ  <--consumer ack---  Consumer
```

A successful publisher confirm **does not** indicate the consumer ACKed or wrote to the DB. These layers must be observed independently.

## 2. What happens when a consumer loses connection?

Fundamental RabbitMQ rule: with **manual acknowledgement**, whenever the channel or connection holding deliveries closes, **every unacknowledged delivery on it is automatically requeued**. This rule applies to scenarios such as:

- Consumer JVM/process gets killed or crashes.
- TCP connection closes cleanly or abruptly.
- RabbitMQ closes the channel due to a protocol exception, such as unknown delivery tag.
- Broker detects a dead connection after missing heartbeats/traffic.
- Channel closes when a worker stops or during container shutdown per mode.

```mermaid
sequenceDiagram
    participant P as Producer
    participant Q as RabbitMQ queue
    participant A as Consumer A
    participant B as Consumer B
    P->>Q: Publish event evt-42
    Q-->>A: Delivery tag=7
    Note over Q,A: Message is Unacked
    A->>A: Start DB processing
    A--xQ: TCP connection drops
    Note over Q: Broker detects dead connection
    Q->>Q: Close channel + requeue unacked
    Q-->>B: Redelivery evt-42, redelivered=true
    B->>B: Check eventId / idempotency
    B-->>Q: basic.ack after commit
```

This is the logical model; exact timing depends on heartbeats, TCP, and recovery speed. **Consumer B might be another pod, or pod A itself after reconnecting**, if the broker picks it next.

### 2.1. The broker needs time to detect a dead consumer

If a consumer is killed and the TCP socket closes cleanly, RabbitMQ detects it relatively fast. However, in cases of a **network blackhole**, NAT, load balancer, or packet loss, the broker may have to wait for heartbeat/TCP timeouts.

During that window:

- RabbitMQ still sees the connection/consumer as seemingly alive.
- Already-delivered messages remain **Unacked**.
- Another consumer cannot receive those messages yet.
- Once the broker detects the dead peer and closes the connection, unacked deliveries get requeued.

RabbitMQ suggests heartbeat timeouts typically in the **5–20 second** range for many environments; the server defaults to proposing 60 seconds, with the final value **negotiated** with the client. Setting heartbeats ultra-low risks false positives during GC pauses, network congestion, or flow control.

**Never build an SLA promising "always redelivers in exact N seconds" based solely on heartbeat**, because channel closure, queue updates, and dispatch scheduling also take time.

### 2.2. Must a requeued message return to its exact previous position?

Do not treat redelivery as an absolute FIFO guarantee.

RabbitMQ attempts to restore a message near its prior spot when feasible, yet concurrent consumers, differing ACK times, redeliveries, priority queues, quorum queues, and queue backlogs can alter observed order. An older requeued message can be delivered **after** newer messages or to a different consumer.

If business rules require processing events for the same `orderId` in version order, use version/sequence numbers and concurrency/partition controls rather than relying solely on queue ordering.

### 2.3. `redelivered` is a hint, not an idempotency key

Redelivered messages normally carry `redelivered=true` in envelope/message properties. Spring AMQP exposes this via `MessageProperties.isRedelivered()`.

However:

- `redelivered=true` means the delivery may have been sent earlier; it **does not prove a business effect succeeded**.
- Never treat `redelivered=false` as ironclad proof that a business event is brand new; a producer could republish a duplicate message with the old `eventId`.
- The redelivered flag does not replace `eventId` and an idempotency record.
- Quorum queues also expose delivery-attempt counters/headers depending on version; do not conflate them with `redelivered`.

## 3. Distinguishing six frequently confused scenarios

| Event | Unacked message count | What will the broker do? | Business risk |
| --- | --- | --- | --- |
| Consumer received message, handler is working, connection alive | Message remains unacked | Waits for ACK or matching termination event | If handler runs long, backlog/unacked rises |
| **Channel/connection closes before broker receives ACK** | Outstanding deliveries released after broker handles closure | **Auto-requeues** under manual ACK, subject to limits/queue policies | Possible duplicate side effects |
| Consumer sent ACK and broker processed it, then connection drops | Delivery already ACKed | **Does not requeue** this delivery | If ACKed before DB commit, business work can be lost |
| ACK sent yet connection drops before broker receives ACK | Consumer-side state is uncertain | May requeue delivery | Possible duplicate processing on retry/redelivery |
| **`basic.cancel` on consumer while channel stays open** | In-flight deliveries **remain outstanding** | Stops new deliveries; **does not auto-requeue** old deliveries just from cancel | Unacked lingers unless app ACKs or closes channel |
| Spring `AcknowledgeMode.NONE` / RabbitMQ `autoAck=true` | No equivalent manual unacked window | Broker treats delivery as ACKed on send | Consumer dying mid-processing can **lose messages** |

**Key point to remember:** `basic.cancel` (canceling a subscription) **differs from** `channel.close()`. Canceling a consumer only stops future deliveries; in-flight deliveries **are not automatically discarded or requeued**. To release them without processing, send a valid ACK/NACK or close the channel properly. A listener container shutting down can cancel and drain messages; that doesn't contradict the protocol rule.

### 3.1. "Unacked disappeared" doesn't necessarily mean messages were lost

When connection A drops and unacked messages requeue, `messages_unacknowledged` may fall, yet simultaneously:

- `messages_ready` rises if no new consumer is available.
- Or messages are pushed **immediately** to consumer B, making `messages_unacknowledged` rise right back up.
- If a message dead-lettered due to a delivery limit, inspect the DLQ and queue-type policies.
- If a queue has TTL/length limits, or is non-durable across a broker restart, distinguish those causes of vanishing messages.

Never draw conclusions from **a single snapshot** of the Management UI; inspect deliver/redeliver/ACK rates, queue depth, logs, and connection state.

## 4. Spring AMQP: `AUTO`, `MANUAL`, and `NONE`

`@RabbitListener` runs inside a listener container. Most applications use `AcknowledgeMode.AUTO`, yet **Spring AUTO differs from RabbitMQ autoAck**.

| Spring AMQP `AcknowledgeMode` | RabbitMQ AMQP 0.9.1 | Who sends ACK? | When connection drops before ACK |
| --- | --- | --- | --- |
| **`AUTO`** | Consumer registered so broker awaits acknowledgements | Container sends `basic.ack` after listener finishes successfully | Unacked deliveries auto-requeue when channel/connection closes |
| **`MANUAL`** | Consumer registered so broker awaits acknowledgements | Handler explicitly calls `channel.basicAck/basicNack/basicReject` | Unacked deliveries auto-requeue when channel/connection closes |
| **`NONE`** | RabbitMQ `autoAck=true` | Broker considers message acknowledged on delivery | **Does not** auto-requeue just because handler didn't finish |

In `AUTO`, if the listener throws an exception, the container decides reject/nack/requeue via `defaultRequeueRejected`, the error handler, and retry advice. By default `defaultRequeueRejected=true` in Spring AMQP container settings; certain fatal errors can be classified differently by the error handler. Never state "every exception retries forever" without checking actual config.

### 4.1. `AUTO`: the common case

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("auto-demo")
class AutoOrderListener {

    private final OrderWorkService workService;

    AutoOrderListener(OrderWorkService workService) {
        this.workService = workService;
    }

    @RabbitListener(
            id = "orders-auto",
            queues = "orders.work.q",
            ackMode = "AUTO")
    public void handle(String eventId) {
        // Business logic must enforce idempotency by eventId.
        workService.processOnce(eventId);

        // Success: container ACKs after the method returns.
        // Throwing exception: error handler/requeue/retry decides.
    }
}
```

`OrderWorkService` is an application interface you implement yourself. When the method returns normally, the container can ACK; therefore **never swallow exceptions when business work has not completed**.

### 4.2. `MANUAL`: explicit ACK after commit

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("manual-demo")
class ManualOrderListener {

    private final OrderWorkService workService;

    ManualOrderListener(OrderWorkService workService) {
        this.workService = workService;
    }

    @RabbitListener(
            id = "orders-manual",
            queues = "orders.work.q",
            ackMode = "MANUAL")
    public void handle(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();
        boolean redelivered =
                message.getMessageProperties().isRedelivered();
        String eventId = new String(
                message.getBody(), StandardCharsets.UTF_8);

        try {
            workService.processOnce(eventId);
            // Only ACK after durable business effects succeed.
            channel.basicAck(tag, false);
        } catch (IllegalArgumentException permanentFailure) {
            // Example permanent data error: DLX if configured.
            channel.basicReject(tag, false);
        } catch (RuntimeException temporaryFailure) {
            // Illustrates direct requeue; DO NOT use infinite
            // retries in production.
            channel.basicNack(tag, false, true);
        }
    }
}
```

Notes so you don't misapply this:

- `Channel` **must be the channel that received the delivery**. Never open a new channel to ACK an old tag.
- `deliveryTag` is **channel-scoped**, not a message ID usable after reconnect.
- `basicAck(tag, false)` ACKs one message; `multiple=true` can ACK **multiple deliveries on the same channel** and cause bugs if used carelessly.
- `basicReject(tag, false)` means **requeue=false**: broker dead-letters if a matching DLX exists, otherwise discards.
- `basicNack(tag, false, true)` requeues immediately; on recurring errors it creates a hot loop. Production needs delays, backoff, attempt limits, or a DLQ.
- The `redelivered` variable here illustrates reading the flag. Use it for logging/metrics, **not** to skip events when `eventId` checks are missing.
- When a network ACK fails after a DB commit, the broker can still redeliver the message; `processOnce` must be safe to call again.

### 4.3. `NONE`: why messages get lost

If a listener sets `ackMode="NONE"`, the broker uses automatic acknowledgement. A delivery counts as settled **when the broker dispatches it**, without waiting for the Java processing method to return.

```java
@RabbitListener(
        queues = "metrics.ephemeral.q",
        ackMode = "NONE")
public void consumeBestEffort(String metric) {
    // Only suitable when dropping some metrics is acceptable.
}
```

**Never use `NONE` for orders, payments, mandatory emails, inventory coordination, or work requiring crash recovery.** Losing connection mid-processing in this mode triggers no automatic requeue because the broker already considers the delivery acknowledged.

## 5. Setting up a topology to observe redelivery

Use a dedicated work queue and DLQ to avoid touching production queues.

```mermaid
flowchart LR
    P[Producer: RabbitTemplate]
    EX{{orders.events<br/>direct exchange}}
    Q[(orders.work.q)]
    L[Consumer A / B<br/>@RabbitListener]
    DLX{{orders.dlx}}
    DLQ[(orders.dead.q)]
    P -->|order.created| EX -->|binding order.created| Q
    Q --> L
    Q -.->|reject without requeue / delivery limit| DLX
    DLX -->|orders.dead| DLQ
```

**`Declarables` example in local/test profile:**

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
@Profile("local")
class LocalAckTopology {

    @Bean
    Declarables ackResources() {
        DirectExchange events =
                new DirectExchange("orders.events", true, false);
        DirectExchange dlx =
                new DirectExchange("orders.dlx", true, false);

        Queue work = QueueBuilder.durable("orders.work.q")
                .deadLetterExchange("orders.dlx")
                .deadLetterRoutingKey("orders.dead")
                .build();
        Queue dead = QueueBuilder.durable("orders.dead.q").build();

        Binding workBinding = BindingBuilder.bind(work)
                .to(events).with("order.created");
        Binding deadBinding = BindingBuilder.bind(dead)
                .to(dlx).with("orders.dead");

        return new Declarables(
                events, dlx, work, dead, workBinding, deadBinding);
    }
}
```

This example creates a durable classic queue by environment default unless another default queue type is configured. **Never assume queue type** when running a lab: inspect actual queue details in the RabbitMQ Management UI. To test **quorum queues**, provision a new queue with `x-queue-type=quorum` for your broker version rather than altering arguments on an existing queue.

`Declarables` is merely a Spring declaration. Either `RabbitAdmin` with sufficient permissions or an admin provisioning tool must create the resources. In production, align on who owns exchanges/queues/bindings/DLX and never alter arguments on a queue holding live backlog.

### 5.1. Publisher sending a stable `eventId`

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class OrderEventPublisher {

    private final RabbitTemplate template;

    OrderEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    void sendEvent(String eventId) {
        template.convertAndSend(
                "orders.events",
                "order.created",
                eventId,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    return message;
                });
    }
}
```

In this lab, the body is simply the `eventId` string for simplicity. In real systems, payloads should include `eventId`, `orderId`, `schemaVersion`, timestamps, and clear content types/schemas. If the producer needs assurance the broker accepted the publish, configure **publisher confirms/returns**; consumer ACK never sends publish confirmation back to the producer.

### 5.2. Listener container configuration

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    listener:
      type: simple
      simple:
        concurrency: 2
        prefetch: 5
        acknowledge-mode: auto
        default-requeue-rejected: false
```

`default-requeue-rejected: false` in the lab ensures handler errors aren't requeued by default; you need a **valid DLX/DLQ** so failed messages aren't discarded. When using `@RabbitListener(ackMode="MANUAL")`, manual code decides ACK/NACK rather than relying on this default.

With test profiles, **enable only one** of `auto-demo` or `manual-demo` on the same queue during a test run. Enabling both turns them into **competing consumers**, meaning messages may go to a different handler than the one you're measuring.

## 6. Prefetch and Unacked message volume on crash

`prefetchCount` caps how many unacked deliveries the broker can push to each consumer. RabbitMQ treats this as an outstanding deliveries window.

Suppose:

```text
2 consumers
prefetch = 5
each consumer processing one message, not yet ACKed

Approximate max: 2 × 5 = 10 outstanding deliveries
```

If one instance runs two consumers sharing a connection and **the connection drops**, up to roughly 10 unacked deliveries must be reprocessed. With 8 instances, 4 consumers each, and prefetch 50:

```text
8 × 4 × 50 = 1,600 outstanding deliveries
```

That number is a **simple upper bound** when all prefetch windows are full, not the exact count guaranteed lost or redelivered at once. If all consumers crash together during a bad deployment, the broker can requeue and dispatch a surge of deliveries, triggering a **redelivery storm**.

### 6.1. Choosing prefetch by workload traits

| Scenario | Reasonable starting point | Why |
| --- | --- | --- |
| Slow work, critical DB mutations | Low prefetch, e.g., 1–10 | Few outstanding per consumer and easy to observe |
| Large payloads | Low prefetch | Caps client/broker memory footprint |
| Near-ordered processing on one queue | Prefetch 1 and limited concurrency | Reduces pre-buffered deliveries; doesn't guarantee cross-replica order |
| Small events, fast handlers, high throughput | Higher prefetch possible | Lower round-trip overhead; benchmark first |
| Frequent rolling restarts / crashes | Moderate prefetch | Limits how many deliveries redeliver simultaneously |

Since Spring AMQP 2.0, the common default prefetch has been **250**. That is a general throughput optimization, **not a universal recommendation** for every job. Never raise prefetch to cure a handler slowed down by a bottlenecked database.

### 6.2. High Unacked does not automatically mean the handler errored

Rising Unacked can stem from:

- Slow handlers waiting on DB/API calls.
- High prefetch letting clients buffer unprocessed messages.
- Missing manual ACK.
- Hung consumer/channel before the broker detects a dead connection.
- Batch/transaction-deferred ACKs per configuration.
- Incomplete async processing (future/Mono).

Inspect **ACK rate, consumer count, thread dumps, connection status, delivery rate, and handler latency**, not just the Unacked count alone.

## 7. Two race conditions between DB commit, ACK, and connection loss

### 7.1. Scenario A: DB committed yet broker never received ACK

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant A as Consumer A
    participant DB as Database
    participant B as Consumer B
    Q-->>A: Deliver evt-42
    A->>DB: UPDATE order_projection
    DB-->>A: COMMIT succeeded
    Note over A,Q: Connection drops before broker receives ACK
    A--xQ: basic.ack is lost
    Q->>Q: Requeue unacked
    Q-->>B: Redeliver evt-42
    B->>DB: Idempotency check (evt-42)
    DB-->>B: Already processed, skip re-applying
    B-->>Q: basic.ack
```

If consumer B lacks idempotency, it could send another email, debit funds again, or call an external system a second time. This is why **at-least-once** architectures require business-level guards.

### 7.2. Scenario B: ACK before DB commit

```text
1. Consumer receives evt-42.
2. Consumer sends basic.ack and broker accepts it.
3. Consumer begins or prepares DB commit.
4. JVM crashes before DB commit.
5. Broker DOES NOT requeue evt-42, because delivery was ACKed.
```

For critical business processing, **never ACK before side effects are durably persisted**.

### 7.3. Overall timeline

| Failure timing | What the broker can do | Takeaway |
| --- | --- | --- |
| Dies before handler runs | Requeue unacked after channel closes | Delivery isn't lost just because consumer died before processing |
| Dies while DB transaction hasn't committed | Requeue; DB transaction rolls back | Handle rollbacks and retries |
| Dies after DB commit yet before ACK | Requeue → **duplicate processing attempt** | Idempotency |
| Sends ACK then channel dies before broker processes ACK | May requeue | Sending ACK gives no reliable "ACK of the ACK" to the client |
| Broker processes ACK then consumer dies | Message not requeued | Only ACK once business effects are safe |
| Handler reports success yet external API only *accepted* request | Broker can ACK because handler returned | Verify end-to-end business completion separately |

In distributed environments, the consumer alone cannot be certain an ACK reached the broker right before the link snapped. Proper design must **tolerate the message arriving again**.

## 8. Idempotency: handling redelivery without duplicating side effects

### 8.1. Do not use separate `existsById` then `save`

If two consumers receive copies of the same event (from a producer retry or two deliveries of one logical event), both threads can:

1. Both check `existsById(eventId)` and both see `false`.
2. Both execute the side effect.
3. Only afterward mark the event processed.

This is a **race condition**. You need an **atomic** write, typically via a **unique constraint** in the database.

### 8.2. Database idempotency pattern

Example schema:

```sql
CREATE TABLE processed_event (
    event_id VARCHAR(128) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

PostgreSQL concept (illustrative, not portable SQL across all DBs):

```sql
BEGIN;

INSERT INTO processed_event (event_id)
VALUES (:eventId)
ON CONFLICT (event_id) DO NOTHING;

-- Execute business update only if INSERT created a new row.
-- Inserting processed_event and updating business data
-- MUST commit/rollback in the same transaction.

UPDATE order_projection
   SET notifications_sent = notifications_sent + 1
 WHERE order_id = :orderId
   AND :insertedWasTrue;

COMMIT;
```

`:insertedWasTrue` is an **application variable derived from the INSERT row count**, not standalone SQL syntax. Production code must perform **the INSERT and business update inside the exact same DB transaction**, rather than copying the snippet and assuming atomicity.

When redelivery arrives, the unique constraint rejects the already-processed `eventId`; the handler finishes normally and the container ACKs, avoiding duplicate side effects.

### 8.3. Side effects outside the database

If a handler sends emails or calls an external payment gateway, a DB transaction does not wrap that external call. Common strategies:

- Pass `Idempotency-Key = eventId` to downstream APIs that support it.
- Maintain a state machine (`PENDING`/`SENT`/`CONFIRMED`) with reconciliation.
- Offload outbound calls into a transactional outbox / idempotent workflow.
- Query remote status when an outcome is uncertain.

**Warning about "zombie consumers":** when a network link breaks, the broker can requeue to consumer B while consumer A keeps executing business code because its JVM doesn't yet know the broker closed the channel. Both runs **can overlap**. `prefetch=1` alone does not prevent this; you need unique constraints, fencing/leases for exclusive actions, and downstream idempotency.

## 9. How Spring listener containers detect and recover

`@RabbitListener` is driven by a container, typically `SimpleMessageListenerContainer` (SMLC) or `DirectMessageListenerContainer` (DMLC).

### 9.1. When the broker connection drops

Typical steps:

1. Client/broker detects connection loss.
2. RabbitMQ closes channels and requeues unacked messages.
3. Spring AMQP listener container receives a shutdown/cancel signal or hits an exception.
4. Container executes recovery/consumer recreation per retry and active config.
5. Once connectivity returns and the queue exists, the listener re-subscribes.
6. Ready messages can be redelivered; `redelivered` may be `true`.

Do not view recovery as "replaying from inside the running Java method." Recovery **restores the subscription/channel**, while messages stay in RabbitMQ and the broker decides dispatch.

### 9.2. Graceful shutdown vs. crash

When a Spring container stops cleanly, by default it generally **cancels the consumer and finishes draining prefetched messages** within its shutdown policy. This reduces unnecessary redeliveries.

In Spring AMQP branches supporting `forceStop`, enabling it lets the container stop **after the current message**, leaving remaining prefetched deliveries to **requeue**. If `shutdownTimeout` expires and `forceCloseChannel=true`, the container closes the channel, causing unacked deliveries to auto-requeue.

| Scenario | Typical progression | Impact |
| --- | --- | --- |
| Normal stop, sufficient time | Drains prefetched, ACKs finished items | Fewer redeliveries |
| Normal stop, handler too slow | Shutdown timeout expires, channel may close | Outstanding messages requeue |
| `forceStop=true` | After current message, remaining prefetched requeue | Faster handoff; requires idempotency |
| `kill -9` / power loss | No graceful shutdown | Broker detects lost connection, requeues unacked |
| `basic.cancel` while keeping channel | Only stops new deliveries | **Does not auto-requeue** in-flight; app must settle or close channel |

In Kubernetes, align `terminationGracePeriodSeconds` with p95/p99 handler duration and Spring's `shutdownTimeout`. If a pod is killed before ACK, the broker redelivers—that is expected behavior, not a queue bug.

### 9.3. Consumer still running without ACKing: acknowledgement timeout

RabbitMQ enforces a **delivery acknowledgement timeout** to stop consumers from holding unacked deliveries indefinitely. This is **distinct from connection loss**: TCP may be healthy, yet the handler hangs or forgot to ACK.

**Crucial version differences:**

- In RabbitMQ **prior to 4.3**, consumer acknowledgement timeouts applied across queue types as supported by each version.
- **From RabbitMQ 4.3 onward**, official docs state acknowledgement timeouts **are supported only on quorum queues**.
- The documented default is **30 minutes**, configurable via node-level `consumer_timeout` and per-queue policies/arguments depending on version.
- With AMQP 0.9.1 in RabbitMQ 4.3, the broker can **cancel consumers** supporting consumer cancel notifications upon timeout; otherwise it closes the channel with `PRECONDITION_FAILED`. Messages return to the queue under timeout rules.

Do not confuse **consumer ack timeout** with **TCP heartbeat timeout**: one catches deliveries held too long, the other catches dead network links.

## 10. Quorum queues, delivery-limit, and redelivery after crash

Classic and quorum queues share the core rule on manual ACK + connection loss, yet **quorum queues** add protection against repeatedly failing messages.

### 10.1. RabbitMQ 4.0+ defaults to a limit of 20 failed deliveries

Starting in RabbitMQ **4.0**, quorum queues have a **default delivery limit of 20**. Once failed deliveries exceed the limit, messages can be **dead-lettered** if the queue has a valid DLX; otherwise, **they may be dropped**.

This matters greatly if a consumer crashes repeatedly before ACKing:

```text
evt-99 -> consumer A -> crash (unacked)
       -> consumer B -> crash (unacked)
       -> consumer C -> crash (unacked)
       -> ...
       -> quorum delivery-limit exceeded
       -> DLQ if validly configured, otherwise drop
```

With `prefetch>1`, one crash can requeue **many outstanding messages at once**. If a whole batch keeps bouncing back, multiple messages can hit the delivery limit together.

**Do not disable the limit with `-1` as a default workaround**: it allows poison messages to loop forever. Fix the consumer bug, attach a DLX/DLQ, and investigate failures.

### 10.2. RabbitMQ 4.3 changes how failures are counted

RabbitMQ 4.3 docs distinguish **`x-acquired-count`** and **`x-delivery-count`**. For AMQP 0.9.1:

| Action | Can increment acquired count? | Counts as a failed delivery in quorum 4.3? |
| --- | --- | --- |
| Client crash / connection loss while unacked | Yes | **Yes** |
| `basic.reject` | Yes | **Yes** |
| `basic.nack(requeue=true)` | Yes | **No** under 4.3 rules |
| Consumer ack timeout | Yes | Per 4.3 docs, does **not** increment failed delivery count |
| Intra-cluster suspicion/partition | Yes | Per 4.3 docs, does **not** increment failed delivery count |

In **4.0–4.2**, `basic.nack` counting behaved differently and could increment the delivery count. Never **take retry behavior from RabbitMQ 4.2 and assume it behaves identically on 4.3**.

Practical consequence: if an app relied on `basic.nack(requeue=true)` to automatically dead-letter poison messages after 20 tries, **on 4.3 it can loop forever** because that requeue no longer increments the failed count. Add an **application-level retry policy/attempt limit**, and use reject/dead-letter or a dedicated retry queue.

### 10.3. DLX is a safety net, not an absolute promise

A quorum queue with a valid DLX preserves traces of messages exceeding the delivery limit. Yet dead-letter reliability still depends on queue type, vhost/permissions, policies, and broker state.

Without a DLX or matching binding, limit-exceeded messages can vanish. For critical queues, test **both repeated consumer crashes and temporary DLQ unavailability**, and verify empirically whether messages actually reach the DLQ.

## 11. Data errors, retries, and proper requeuing

### 11.1. Never use immediate requeue for every error

`basicNack(tag, false, true)` makes the broker return the message to the queue for dispatch to an eligible consumer. If the error stems from bad JSON schema or missing required fields, immediate retry accomplishes nothing.

```text
Delivery -> parse error -> nack(requeue=true)
         -> redelivery -> parse error -> nack(requeue=true)
         -> ... (poison message loop)
```

Hazards:

- CPU and network wasted on the exact same message.
- Rising `redeliver` rate.
- Consumers process fewer valid messages.
- Raising concurrency to "clear" the backlog often makes things worse.
- Quorum 4.3 doesn't increment `delivery-count` on `basic.nack` alone.

### 11.2. Classifying errors

| Error | Strategy |
| --- | --- |
| Invalid JSON/schema | Reject without requeue; store in DLQ/quarantine and alert |
| Missing data unfixable by waiting | Do not requeue continuously; log reason and handle via business workflow |
| Transient HTTP 503 / DB timeout | Bounded retry with backoff; use delayed retry if needed |
| Consumer process crash | Broker auto-requeues unacked once connection closure is detected |
| Lost ACK after DB commit | Redelivery + idempotent handler |
| Topology error / deleted queue | Fix config/permissions and restore queue; don't retry messages endlessly in handler |
| Handler exceeds consumer timeout | Shorten work, split jobs, or tune timeout for queue type/version |

To **dead-letter**, the queue must configure `x-dead-letter-exchange` or a matching policy with a valid binding; rejecting without requeue when no DLX exists can drop the message.

### 11.3. Spring `defaultRequeueRejected` and error handlers

In `AUTO` mode, Spring decides requeuing when a listener throws based on configuration:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        default-requeue-rejected: false
```

This property says nothing about **connection loss auto-requeuing unacked messages**. It only affects the container branch handling **rejected listener exceptions**. Keep the two separate:

1. **Listener throws an exception while channel stays open:** error handler/advice and `defaultRequeueRejected` guide reject/NACK/requeue.
2. **Channel closes before ACK:** broker auto-requeues outstanding deliveries; a Spring reject property cannot "disable" this protocol rule.

Certain fatal errors (conversion/type mismatch) can be handled by `ConditionalRejectingErrorHandler` before the handler even runs. Never place a `try/catch` inside `@RabbitListener` and assume it catches every error.

## 12. Monitoring Unacked and troubleshooting incidents

RabbitMQ Management UI / HTTP API exposes at least three distinct metrics:

- **`messages_ready`**: messages available for dispatch.
- **`messages_unacknowledged`**: deliveries sent yet awaiting ACK.
- **`messages`**: combined ready + unacked (per queue stats definition).

Also monitor `consumer count`, `deliver rate`, `ack rate`, `redeliver rate`, connection/channel status, and listener logs.

### 12.1. Example metric progression when a consumer disconnects

Suppose a queue holds 100 messages across two consumers, each holding 5 unacked:

| Moment | Ready | Unacked | Notes |
| --- | ---: | ---: | --- |
| Before failure | 90 | 10 | Both consumers actively receiving work |
| Consumer A disappears, broker unaware yet | May stay 90 | May stay 10 | Connection still considered open |
| Broker detects A died, A held 5 unacked | Could jump to 95 | Could drop to 5 | A's 5 deliveries get requeued |
| Consumer B receives those 5 messages | Could drop to 90 | Could return to 10 | Messages quickly turn unacked again |
| B processes and ACKs all | 90 or lower | Drops steadily | Depends on further dispatches |

These numbers are **illustrative snapshots** assuming no overlapping publishes or ACKs. On a live broker, numbers shift too fast to catch every intermediate step.

### 12.2. Runbook for investigating "Unacked keeps climbing"

1. Identify the **queue and vhost**. Inspect `ready`, `unacked`, consumer count, and deliver/ACK rates.
2. Inspect consumers/channels/connections holding deliveries, heartbeat/connection health, and client names.
3. Compare **unacked against `prefetch × consumer count`**. If near that ceiling, consumers may be blocked waiting on missing ACKs.
4. Check thread dumps, DB pool, HTTP calls, lock contention, GC pauses, and handler latency.
5. Check listener `ackMode`: does `MANUAL` skip ACKs on an exception branch? Is code holding delivery tags across threads after reconnect?
6. Search logs for connection shutdowns, missed heartbeats, `PRECONDITION_FAILED - unknown delivery tag`, and consumer timeouts.
7. Check retry/DLQ: is a poison message looping or is quorum delivery-limit sending messages to the DLQ?
8. To recover, use **controlled graceful stop/cancel/channel closure**, accounting for how many unacked messages will requeue; never recklessly purge queues holding business backlog.
9. Verify idempotency and business outcomes before/after the incident: never see `unacked=0` and conclude every job succeeded.

### 12.3. Suggested metrics and alerts

| Metric / observation | Useful signal |
| --- | --- |
| `rabbitmq_queue_messages_unacked` (name depends on exporter) | Prolonged elevated unacked |
| `rabbitmq_queue_messages_ready` | Growing backlog |
| `consumer_ack_rate` | Whether handlers are completing deliveries or stalled |
| `consumer_redelivery_rate` | Connection churn, retry loops, poison messages |
| `consumer_count` | Active/subscribed consumers |
| `handler_duration_p95/p99` | Long-running handlers and timeout risk |
| `idempotency_duplicate_total` | Redeliveries/republishes whose duplicate side effects were blocked |
| `dlq_message_count` | Unrecoverable errors or delivery-limit hits |
| `connection_recovery_total` | Network/broker instability |
| `oldest_unacked_age` (if custom-tracked) | Deliveries held too long |

Several metric names here are **suggestions**; do not assume the broker or Micrometer emits these exact names automatically. Never attach high-cardinality `eventId` values as metric labels; put `eventId` in structured logs/traces instead.

## 13. Hands-on exercises to verify post-disconnect behavior

**Shared setup:** local/test RabbitMQ, Spring Boot app with `spring-rabbit`, a test vhost, topology `orders.events` → `orders.work.q` and `orders.dlx` → `orders.dead.q`. Run at least two consumer instances or a listener with concurrency ≥ 2 to observe another consumer picking up redelivered messages. Run **only one profile (`auto-demo` or `manual-demo`)** per test.

### Exercise A — Crashing a consumer holding Unacked

1. Make a handler sleep for several seconds so it doesn't ACK before completion.
2. Set prefetch = 1 for easy observation and publish `evt-001`.
3. Confirm the queue moves from `ready` to `unacked` in the Management UI.
4. Kill **the consumer process in local/test** while the handler is still running; do not delete the RabbitMQ queue.
5. Watch when the broker detects the closed connection and the message moves back to `ready` or reaches consumer B.
6. Check `redelivered` and `eventId` logs; ACK after consumer B finishes.

**Expected result:** with unacked `AUTO` or `MANUAL`, the broker requeues after channel/connection closure. The handler doesn't need to send an explicit NACK.

### Exercise B — Comparing AUTO and NONE

1. Use a separate queue for the `NONE` test so it doesn't interfere with Lab A.
2. Send 5 messages and have the handler sleep mid-processing.
3. Crash the consumer partway through.
4. Compare how many messages get redelivered between unacked `AUTO` and `NONE`.
5. Note that in `NONE`, the broker already treated deliveries as finished upon dispatch.

**Expected result:** `NONE` can lose business processing because there is no post-crash requeue, even though the producer published successfully.

### Exercise C — ACK after DB commit and idempotency

1. Create `processed_event(event_id PRIMARY KEY)` and a business DB update in the same transaction.
2. Publish `evt-commit-42` and let the consumer commit the DB transaction.
3. Simulate a crash before the broker receives the ACK.
4. Let another consumer receive the same `eventId`.
5. Verify the unique constraint blocks the duplicate business update, and the handler treats the already-processed event as success and ACKs.
6. Temporarily disable idempotency in a disposable environment only to prove side effects can execute twice.

**Expected result:** RabbitMQ recovery protects unacked deliveries, **not** business side effects automatically.

### Exercise D — Prefetch and multiple Unacked after crash

1. Run 2 consumers, prefetch = 1, publish 100 messages, and record unacked counts.
2. Raise prefetch to 20 with a slow handler to build an unacked window.
3. Crash one consumer while it holds many outstanding deliveries.
4. Observe how many messages requeue and shift to the surviving consumer.
5. Repeat with higher concurrency; compute max outstanding via `consumers × prefetch`.
6. Evaluate memory, ordering, redelivery bursts, and SLA-appropriate prefetch.

**Expected result:** high prefetch increases how many deliveries are impacted by a single connection drop.

### Exercise E — `basic.cancel` vs. closing the channel

1. In an isolated lab, create a manual consumer with the RabbitMQ Java client and hold one delivery unacked.
2. Call `basic.cancel(consumerTag)` while **keeping the channel open**.
3. Verify no new deliveries arrive for that consumer, yet the old delivery stays unacked.
4. Either ACK the old delivery legitimately on **that same channel** or close the channel.
5. If closing the channel before ACK, verify the message requeues.
6. Compare with a normal Spring listener container stop (which can drain prefetched messages).

**Expected result:** canceling a subscription **does not equate to** requeuing in-flight deliveries. Only channel closure triggers automatic requeue for unacked items.

### Exercise F — Quorum delivery-limit after repeated crashes

1. Create a **separate** quorum queue on RabbitMQ 4.x with a valid DLX/DLQ.
2. Send one message; repeatedly let a consumer receive it and crash before ACK in a test setup.
3. Watch `redelivered` and version-specific quorum counters/headers.
4. Observe that once the delivery limit is reached, the message moves to the DLQ per config instead of retrying endlessly.
5. On RabbitMQ 4.3, compare `basic.reject` vs. `basic.nack(requeue=true)` and confirm they affect `delivery-count` differently.
6. Test with a missing or misbound DLX and ensure alerts catch potential message drops.

**Expected result:** even though post-crash automatic requeue works, **quorum delivery-limit can terminate the redelivery loop**. A DLQ is architecturally mandatory if failing messages must be preserved for inspection.

### Exercise G — Heartbeat/ACK timeout and detection latency

1. Keep broker and app in a test environment with observable logs.
2. Simulate a network cut instead of killing the process, and measure how long it takes the broker to detect the lost peer.
3. Inspect negotiated heartbeats and connection shutdown events.
4. With a quorum queue and RabbitMQ 4.3, let a handler hold a delivery past the configured test `consumer_timeout`.
5. Distinguish connection-loss redelivery from consumer ACK timeout (timeouts can cancel the consumer or close the channel depending on client support).
6. Restore connectivity and check for duplicate processing; tune timeouts to fit long jobs.

**Expected result:** never confuse TCP heartbeat timeout with the maximum duration allowed to process one delivery.

## 14. Frequently held misconceptions

| Claim | Reality |
| --- | --- |
| "Once a consumer receives a message, RabbitMQ deletes it right away." | True only with AMQP autoAck or after a valid broker ACK; manual ACK keeps it Unacked |
| "Losing connection destroys all Unacked messages." | RabbitMQ auto-requeues unacked deliveries when channel/connection closes under manual ACK |
| "After a crash, the broker requeues instantaneously." | Broker must first detect the dead connection; heartbeats/TCP can delay this |
| "`basic.cancel` requeues all in-flight messages." | Cancel does not auto-requeue; channel close or valid ACK/NACK releases them |
| "Spring `AUTO` means RabbitMQ `autoAck=true`." | Spring AUTO has the container send ACK **after successful processing** |
| "`NONE` also redelivers if the handler crashes." | Broker already treated the message as acknowledged upon delivery |
| "`redelivered=true` means business logic already ran." | Consumer might have crashed right after receipt; check `eventId` |
| "`redelivered=false` guarantees the event was never processed." | Producer might have published a duplicate logical event as a fresh delivery |
| "Raising prefetch reduces messages affected by a crash." | High prefetch causes **more unacked deliveries** to requeue together |
| "Once ACK is sent, the broker definitely got it." | Connection can drop before the broker processes the ACK |
| "Committing DB after ACK is still safe." | Crashing between ACK and DB commit loses business effects |
| "Committing DB before ACK prevents duplicates." | Redelivery can still happen after commit if the ACK is lost |
| "Manual ACK tags work after reconnecting." | Delivery tags are channel-scoped and cannot transfer to a new channel |
| "Auto requeue guarantees strict completion order." | Redelivery can break FIFO and run on another consumer |
| "Quorum always retries infinitely on consumer crashes." | RabbitMQ 4.0+ has a default delivery limit of 20 |
| "Quorum 4.3 `basic.nack` increments delivery-limit count." | Quorum 4.3 does not increment failed delivery count on `basic.nack`; check version docs |
| "`Unacked=0` means every job succeeded." | Messages may have requeued, entered DLQ, dropped, or ACKed early |
| "Publisher confirm ACK replaces consumer ACK." | They are independent acknowledgements in opposite directions |

## 15. Production checklist for recoverable consumers

- **ACK mode:** Confirmed listeners use `AUTO`/`MANUAL` instead of `NONE` for critical business flows?
- **ACK timing:** Handler only ACKs after durable transactions/business effects complete?
- **Idempotency:** Events carry a stable `eventId` backed by unique constraints/atomic guards? External side effects carry idempotency keys?
- **Prefetch:** Calculated max outstanding via `consumers × instances × prefetch` and simultaneous crash impact?
- **Connectivity:** Heartbeats properly negotiated, connection shutdown/recovery logged?
- **Timeout:** Checked consumer ack timeouts for your RabbitMQ version/queue type against p99 handler duration?
- **Queue type:** Classic or quorum? If quorum 4.0+, are delivery-limit/policy and DLX/DLQ properly configured?
- **Retry:** Errors classified (data vs. transient), backoff and attempt limits defined? Immediate requeue storms avoided?
- **Graceful shutdown:** Sufficient drain timeout configured, `forceStop` and channel-close behavior on pod kill understood?
- **Observability:** Dashboards track `ready`/`unacked`, deliver/ACK/redelivery rates, consumer count, DLQ, and business metrics?
- **Recovery testing:** Tested process kills, network blackholes, lost ACKs, and broker restarts in disposable environments?
- **Publisher side:** Exchanges/queues/bindings correct, publisher confirms/returns and outbox patterns evaluated for DB-backed publishes?
- **Runbooks:** Clear ownership for investigating, replaying DLQs, and handling zombie consumers on sensitive data?

## 16. Self-check questions

1. While a delivery is in the Unacked state, does the broker consider business processing complete?
2. When a consumer crashes before ACKing, under what condition does the broker automatically requeue the message?
3. Why can a network blackhole keep messages Unacked for a while even after the consumer JVM has died?
4. How does Spring `AUTO` differ from `NONE` at the AMQP protocol level?
5. When `basic.cancel` is called on a consumer, do in-flight deliveries automatically requeue?
6. What happens if you ACK using an old channel's delivery tag after reconnecting?
7. When the DB commits before ACK and the connection drops, what risk does the system face?
8. Why does ACKing before DB commit easily lose business processing?
9. Is `redelivered=true` enough to decide "skip processing this message"?
10. With 5 instances, 4 consumers each, and prefetch=20, what is the simplified maximum outstanding delivery count?
11. Why might a queue show high Unacked with a low ACK rate due to a slow handler rather than a broker fault?
12. How does RabbitMQ 4.3 differ from 4.2 in counting `basic.nack(requeue=true)` toward quorum delivery limits?
13. Which queue types support consumer acknowledgement timeouts in RabbitMQ 4.3?
14. Why must a DLQ still be configured even though the broker auto-requeues on connection loss?
15. If consumer A keeps executing business logic during a network partition while consumer B receives the redelivered message, what design prevents duplicate side effects?
16. Do publisher confirms tell you whether the consumer ACKed a delivery? What else must you observe?
17. How does a large prefetch affect shutdowns and redelivery storms?
18. When `unacked` drops to 0 after an incident, can you conclude all jobs succeeded?

## 17. Key takeaways

**Unacked is a delivery state awaiting broker confirmation**, not a "lost message" state. In RabbitMQ AMQP 0.9.1 using **manual ACK**, when **a channel or connection closes**, unacknowledged deliveries are automatically requeued by the broker and can go to another consumer. **However, the broker can take time to detect a dead link**, and queue policies such as quorum delivery-limits, dead-lettering, TTL, or queue lifecycles still govern the final outcome.

In Spring AMQP:

- **`AcknowledgeMode.AUTO`**: the container ACKs after a successful handler; if connection drops before ACK, redelivery still occurs.
- **`AcknowledgeMode.MANUAL`**: application code ACKs/NACKs explicitly; must use the right channel and delivery tag with clean exception paths.
- **`AcknowledgeMode.NONE`**: RabbitMQ auto-acks on delivery; unsuitable for messages needing crash recovery.
- **`basic.cancel` is not channel close**: canceling does not automatically requeue in-flight deliveries.
- **Successful ACK does not mean exactly-once**: DB commit and ACK are two separate events; `eventId`-based idempotency is mandatory whenever duplicates carry risk.

A reliable system coordinates `RabbitTemplate`/`@RabbitListener`, exchanges, queues, bindings, publisher confirms/returns, consumer ACKs, prefetch, bounded retries, DLX/DLQ, outboxes when needed, and end-to-end observability. **Requeue ensures unacked deliveries aren't lost on consumer crashes; idempotency ensures side effects aren't duplicated when deliveries return.**

### Official references

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): manual ACK, automatic requeue on channel/connection close, redelivery flag, delivery tags, reject/nack, and publisher confirms.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): `basic.cancel`, in-flight deliveries, consumer acknowledgement timeout, and 4.3 specifics.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): delivery tag scope, channel closures, and lost ACKs.
- [RabbitMQ — Heartbeats](https://www.rabbitmq.com/docs/heartbeats): detecting lost TCP peers, heartbeat negotiation, and false positives.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): delivery-limit, `x-delivery-count`/`x-acquired-count`, and changes from 4.0 to 4.3.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): `messages_ready`, `messages_unacknowledged`, queue/connection metrics.
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener containers, prefetch, and consumption mechanics.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `acknowledgeMode`, `defaultRequeueRejected`, `forceCloseChannel`, `forceStop`, `prefetchCount`, and `shutdownTimeout`.
- [Spring AMQP — Enable Listener Endpoint Annotations](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html): `@RabbitListener(ackMode="MANUAL")`, `Channel`, and delivery tags.
- [Spring AMQP — Container Management](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html): stop/start and requeuing prefetched messages.
- [Spring AMQP — Asynchronous Listener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): ACKs tied to `CompletableFuture`/`Mono` completion.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): handling rejected, expired, or limit-exceeded deliveries to DLX/DLQ.
