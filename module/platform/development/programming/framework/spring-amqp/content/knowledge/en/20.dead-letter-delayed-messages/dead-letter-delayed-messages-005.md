# Retry queues using TTL and DLX for delayed processing

In applications using **Spring AMQP** and **RabbitMQ**, transient errors such as an overloaded payment service, a partner API returning HTTP 503, or a briefly dropped database connection should not necessarily cause a message to fail permanently. We often want to **retry after a waiting period**, without having the consumer immediately re-receive and fail the same message over and over. A common approach combines a **retry queue**, **TTL (time to live)**, and a **DLX (dead-letter exchange)**.

This lesson focuses on designing delayed retry queues, declaring the topology in Spring AMQP, deciding retries in `@RabbitListener`, and testing error scenarios. It is part of building reliable asynchronous processing flows with exchanges, queues, bindings, `RabbitTemplate`, acknowledgements, and dead-lettering.

## 1. Why do we need a retry queue?

Suppose a consumer receives an `OrderPlaced` event to call an external service, and the call times out:

- **ACK immediately**: the broker deletes the message from the queue; unfinished work can be lost.
- **`basicNack(requeue=true)` immediately**: the message returns to the processing queue and may be redelivered instantly. If the outage persists, the system falls into a hot retry loop, spiking CPU, logs, and load against the struggling downstream service.
- **`basicReject(requeue=false)`**: the message is removed from the current queue and routed through the DLX if configured; suitable for unrecoverable errors or exhausted retries.
- **Move to a TTL retry queue**: the message leaves the processing queue and waits inside a retry queue; when the TTL expires, RabbitMQ dead-letters it back to the processing exchange. The consumer only sees the message again after RabbitMQ routes it back.

A retry queue is therefore a mechanism to **wait before retrying**, whereas a dead-letter queue (DLQ) is where **ultimately unprocessable messages are quarantined**. Both queue types serve different goals even though both rely on a DLX.

## 2. The TTL + DLX mechanism

RabbitMQ supports several reasons for dead-lettering a message, including **TTL expiration**, **reject/nack with `requeue=false`**, and **exceeding queue length limits**. With a retry queue, we leverage the *expired* reason:

1. The consumer receives a message from `order.work.q` and detects a transient error.
2. The application uses `RabbitTemplate` to publish the message to exchange `order.retry.x`, with a routing key selecting the desired delay tier.
3. The exchange routes the message to the corresponding retry queue, e.g., `order.retry.5s.q`.
4. The retry queue has `x-message-ttl = 5000` and `x-dead-letter-exchange = order.work.x`; once the message expires, the broker forwards it to the DLX.
5. The DLX uses routing key `order.process` to return the message to `order.work.q`. The consumer can attempt processing again.
6. When the retry limit is exceeded or an unrecoverable error occurs, the consumer rejects the message with `requeue=false`; the **work queue's** DLX moves it to `order.dead.q`.

```mermaid
flowchart LR
    P["Producer"] --> WX["order.work.x"]
    WX --> WQ["order.work.q"]
    WQ --> C["@RabbitListener"]
    C -->|"Transient error: publish"| RX["order.retry.x"]
    RX -->|"retry.5s"| R5["order.retry.5s.q<br/>TTL 5 seconds"]
    RX -->|"retry.30s"| R30["order.retry.30s.q<br/>TTL 30 seconds"]
    R5 -->|"TTL expired: DLX"| WX
    R30 -->|"TTL expired: DLX"| WX
    C -->|"Success: ACK"| DONE["Done"]
    C -->|"Permanent error / retries exhausted:<br/>reject(false)"| DX["order.dead.x"]
    DX --> DQ["order.dead.q (DLQ)"]
```

**Distinction to keep clear:** A DLX is an **exchange**, not a queue. RabbitMQ can only route a dead letter to a queue if a matching binding exists. In this example:

| Component | Role |
| --- | --- |
| `order.work.x` / `order.process` | Exchange and routing key delivering messages into the main processing flow |
| `order.work.q` | Queue the consumer actually listens on; configured with DLX pointing to `order.dead.x` |
| `order.retry.x` | Exchange receiving messages that need delay from the consumer |
| `order.retry.5s.q`, `order.retry.30s.q` | Wait-only queues; each has its own TTL and a DLX pointing back to `order.work.x` |
| `order.dead.x` / `order.dead.q` | Exchange and queue isolating messages that ultimately cannot be processed |

Do not attach a `@RabbitListener` to a retry queue. If a consumer pulls messages from the retry queue before the TTL expires, the delay loses its purpose.

### TTL is not an exact timer

`x-message-ttl` is the TTL in **milliseconds** applied to messages in a queue. `5000` means 5 seconds; this is **not** `x-expires` (how long an unused queue lives before deletion).

TTL defines when a message becomes **eligible for expiration**, not a guarantee that the consumer will receive it again at that exact instant. Actual delay is affected by how the broker processes expired messages, backlogs, routing, system load, and consumer availability. Messages using per-message TTL can also suffer from queue ordering effects (*head-of-line blocking*). Therefore, this example uses **time-bucketed queues** with fixed TTLs rather than mixing arbitrary delays into one queue via per-message expiration properties.

## 3. Declaring the topology in Spring AMQP

This example uses Spring Boot with `spring-boot-starter-amqp` and a running RabbitMQ broker. Place these declarations in a configuration class:

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderRetryTopology {
    @Bean
    public Declarables orderRetryDeclarables() {
        DirectExchange workX = new DirectExchange("order.work.x", true, false);
        DirectExchange retryX = new DirectExchange("order.retry.x", true, false);
        DirectExchange deadX = new DirectExchange("order.dead.x", true, false);

        // Main processing queue: reject(false) routes to DLQ.
        Queue workQ = QueueBuilder.durable("order.work.q")
                .deadLetterExchange("order.dead.x")
                .deadLetterRoutingKey("order.dead")
                .build();

        // Retry queues only hold messages until TTL expires.
        Queue retry5s = QueueBuilder.durable("order.retry.5s.q")
                .ttl(5_000)
                .deadLetterExchange("order.work.x")
                .deadLetterRoutingKey("order.process")
                .build();

        Queue retry30s = QueueBuilder.durable("order.retry.30s.q")
                .ttl(30_000)
                .deadLetterExchange("order.work.x")
                .deadLetterRoutingKey("order.process")
                .build();

        Queue deadQ = QueueBuilder.durable("order.dead.q").build();

        return new Declarables(
                workX, retryX, deadX,
                workQ, retry5s, retry30s, deadQ,
                BindingBuilder.bind(workQ).to(workX).with("order.process"),
                BindingBuilder.bind(retry5s).to(retryX).with("retry.5s"),
                BindingBuilder.bind(retry30s).to(retryX).with("retry.30s"),
                BindingBuilder.bind(deadQ).to(deadX).with("order.dead")
        );
    }
}
```

Queues and exchanges are declared **durable** so they survive broker restarts. However, queue durability **does not automatically make every message persistent**; set `deliveryMode=PERSISTENT` when publishing. The broker can use the `RabbitAdmin` configured by Spring Boot to declare these objects upon connecting.

Note the two distinct paths:

```text
Retry: order.retry.x --retry.5s--> order.retry.5s.q
       --TTL/DLX: order.work.x + order.process--> order.work.q

DLQ:   order.work.q --reject(false)/DLX: order.dead.x
       + order.dead--> order.dead.q
```

**Configuration trap:** If `order.retry.5s.q` lacks an `x-dead-letter-routing-key` matching `order.work.x`'s binding, messages will not return to `order.work.q`. If processing fails again and keeps republishing to retry without a cap, you can create an infinite loop.

### Key queue arguments

| RabbitMQ argument | Spring AMQP builder | Meaning |
| --- | --- | --- |
| `x-message-ttl` | `.ttl(5_000)` | Messages in the queue expire after 5,000 ms |
| `x-dead-letter-exchange` | `.deadLetterExchange("order.work.x")` | Exchange receiving dead-lettered messages |
| `x-dead-letter-routing-key` | `.deadLetterRoutingKey("order.process")` | Routing key used when dead-lettering |

In operations, RabbitMQ **policies** are generally more flexible than hard-coding TTL/DLX into queue declarations. Changing arguments on an **existing queue** and redeclaring under the same name can fail with `PRECONDITION_FAILED` due to inequivalent properties; plan queue migrations or policies accordingly.

## 4. Configuring manual listener ACK and publisher confirms

To control exactly when the original message is removed, set `acknowledge-mode: manual`. To avoid ACKing before the retry copy is accepted by the broker, enable publisher confirms and also check for **unrouted** messages:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 10
```

`publisher-confirm-type: correlated` lets you verify the broker confirmed the publish; `publisher-returns: true` combined with `mandatory: true` detects messages that reached no queue. These are two separate signals: **a broker ACK on a publish does not guarantee the message routed to a destination queue**. In the example, we can use `CorrelationData` to wait for the confirm and inspect any returned message.

Only ACK the message on the work queue **after** publishing to the retry exchange is confirmed. If you ACK first and the publish fails, the original message can be lost. Conversely, if the publish is confirmed but the app crashes before ACKing, a **duplicate** can appear when the original message is redelivered. Hence this flow has application-level *at-least-once* semantics and handlers must be *idempotent*.

## 5. Writing a retry-bounded consumer

To observe clearly, the example uses string payloads and a simulated handler:

- `ok:42` succeeds.
- `fail-once:42` fails on the first attempt, then succeeds.
- `always-fail:42` always hits a transient error, eventually going to the DLQ.
- `invalid:42` is a permanent data error, routed straight to the DLQ.

This Java example pairs with `OrderRetryTopology` above; in a real application, replace `processBusiness(...)` with your business service. Messages are sent using the same routing key `order.process`.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class OrderConsumer {
    private static final String RETRY_EXCHANGE = "order.retry.x";
    private static final String RETRY_COUNT = "x-app-retry-count";
    private static final int MAX_RETRIES = 3;

    private final RabbitTemplate rabbitTemplate;

    public OrderConsumer(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    @RabbitListener(queues = "order.work.q")
    public void consume(Message incoming, Channel channel) throws IOException {
        long tag = incoming.getMessageProperties().getDeliveryTag();

        try {
            processBusiness(incoming);
        } catch (PermanentOrderFailure e) {
            // order.work.q's DLX routes the message to order.dead.q.
            channel.basicReject(tag, false);
            return;
        } catch (Exception temporaryFailure) {
            retryOrDeadLetter(incoming, channel, tag);
            return;
        }

        channel.basicAck(tag, false);
    }

    private void retryOrDeadLetter(Message original,
                                   Channel channel,
                                   long deliveryTag) throws IOException {
        int previousRetries = retryCount(original);
        if (previousRetries >= MAX_RETRIES) {
            channel.basicReject(deliveryTag, false);
            return;
        }

        // Retry #1 after 5s; retries #2 and #3 after 30s.
        String key = previousRetries == 0 ? "retry.5s" : "retry.30s";

        Message toRetry = MessageBuilder.fromMessage(original)
                .setHeader(RETRY_COUNT, previousRetries + 1)
                .setDeliveryMode(MessageDeliveryMode.PERSISTENT)
                .build();

        try {
            CorrelationData correlation =
                    new CorrelationData(UUID.randomUUID().toString());

            rabbitTemplate.send(RETRY_EXCHANGE, key, toRetry, correlation);

            CorrelationData.Confirm confirm =
                    correlation.getFuture().get(5, TimeUnit.SECONDS);

            if (!confirm.isAck() || correlation.getReturned() != null) {
                throw new IllegalStateException("Retry publish not confirmed/routed");
            }

            // Only ACK the original after the retry copy is accepted and routed by the broker.
            channel.basicAck(deliveryTag, false);
        } catch (Exception publishFailure) {
            // Do not ACK the original when publish success is uncertain.
            channel.basicNack(deliveryTag, false, true);
            // A real system needs logging/metrics/alerts here to avoid prolonged hot retries.
        }
    }

    private int retryCount(Message message) {
        Object value = message.getMessageProperties()
                .getHeaders().get(RETRY_COUNT);
        return value instanceof Number n ? Math.max(0, n.intValue()) : 0;
    }

    private void processBusiness(Message message) {
        String payload = new String(message.getBody(), StandardCharsets.UTF_8);
        int retries = retryCount(message);

        if (payload.startsWith("invalid:")) {
            throw new PermanentOrderFailure("Invalid order payload");
        }
        if (payload.startsWith("always-fail:")
                || (payload.startsWith("fail-once:") && retries == 0)) {
            throw new IllegalStateException("Temporary dependency failure");
        }

        System.out.println("Processed " + payload + ", retries=" + retries);
    }

    static class PermanentOrderFailure extends RuntimeException {
        PermanentOrderFailure(String message) {
            super(message);
        }
    }
}
```

In the example, `MAX_RETRIES = 3` means **three retries after the initial execution**, i.e., at most four business invocations. If `always-fail:42` is sent to the work queue, the expected schedule is:

| Processing round | `x-app-retry-count` header on receipt | Action after error | Wait time |
| --- | ---: | --- | --- |
| Initial | 0 (header absent) | Publish to `retry.5s` | ~5 seconds |
| Retry #1 | 1 | Publish to `retry.30s` | ~30 seconds |
| Retry #2 | 2 | Publish to `retry.30s` | ~30 seconds |
| Retry #3 | 3 | `basicReject(false)` to DLQ | No extra wait |

Total theoretical wait before the final attempt is **65 seconds**, excluding processing time and broker delay. With `fail-once:42`, the message succeeds on retry #1 and gets ACKed without entering the DLQ.

### Why use a separate retry header?

When RabbitMQ dead-letters a message, the broker maintains metadata such as the `x-death` header (queue, reason, and dead-letter count). This header is useful for **investigating the actual path**, but its structure reflects broker dead-letter events rather than directly representing your business retry policy. A message can pass through multiple queues and multiple dead-letter reasons.

The application therefore uses a dedicated header `x-app-retry-count`, incremented once each time it **actively sends to the retry exchange**. Do not write or edit `x-death` manually. In real deployments, validate incoming messages and sanitize headers so external producers cannot spoof retry counts to bypass expected processing.

## 6. Sending messages and observing behavior

You can send via `RabbitTemplate` from any test bean, or publish directly to the `order.work.x` exchange in the RabbitMQ Management UI using routing key `order.process`:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;

// Snippet callable inside a CommandLineRunner or test service.
rabbitTemplate.convertAndSend("order.work.x", "order.process", "ok:42");
rabbitTemplate.convertAndSend("order.work.x", "order.process", "fail-once:42");
rabbitTemplate.convertAndSend("order.work.x", "order.process", "always-fail:42");
rabbitTemplate.convertAndSend("order.work.x", "order.process", "invalid:42");
```

For important real-world messages, the producer should also use publisher confirms and persistent messages just as the consumer does when routing to retry. The snippet above is shortened to illustrate the flow.

Observations in the RabbitMQ Management UI (typically `http://localhost:15672` when the management plugin is enabled):

1. `ok:42`: listener prints the result and ACKs; never appears in retry queues or the DLQ.
2. `fail-once:42`: message goes into `order.retry.5s.q`, returns to `order.work.q` once TTL expires, and then succeeds.
3. `always-fail:42`: traverses the retry queues on the 5s → 30s → 30s schedule; ultimately lands in `order.dead.q`.
4. `invalid:42`: consumer calls `basicReject(false)` on the first attempt; message goes to `order.dead.q`.

For each failure, you can correlate `x-app-retry-count`, dead-letter records (`x-death`), ready/unacked counts, and processing logs. During testing, verify **no consumer is listening on the retry queues**, bindings exist, and no messages route to a routing key without a receiving queue.

## 7. Common implementation mistakes

| Symptom | Common cause | How to fix |
| --- | --- | --- |
| Message reprocessed continuously with no delay | Using `basicNack(requeue=true)` for business errors | Publish to retry queue, then ACK original once publish is confirmed |
| Message expires TTL but never returns to work queue | Wrong DLX, wrong routing key, or missing binding | Check `x-dead-letter-exchange`, `x-dead-letter-routing-key`, and work exchange bindings |
| Message enters DLQ immediately on a transient error | Calling `basicReject(false)` on the work queue | Use reject only for permanent errors or after retry exhaustion; retries must publish to retry exchange |
| Message never expires | Confusing `x-expires` with `x-message-ttl`, or a consumer is reading the retry queue | Use `.ttl(...)` and do not consume the retry queue |
| Message processed twice | Retry publish succeeded but original ACK failed; broker redelivered | Handle idempotently by message ID or business key |
| New deploy fails with `PRECONDITION_FAILED` | Redeclaring an old queue with a different TTL/DLX | Manage queue/policy changes deliberately; avoid incompatible argument edits |
| Retries never stop | Not tracking retry count or wrong routing logic | Increment `x-app-retry-count`, cap attempts, and route to DLQ |

### Operational notes for true reliability

**Error classification.** Timeouts, 429, 503, or brief infrastructure glitches are usually worth retrying; malformed schemas, missing required fields, or unmet business invariants usually cannot be fixed by waiting. Never `catch (Exception)` and retry infinitely for all errors.

**Backoff and jitter.** The 5s/30s two-bucket example is easy to follow, not the only policy. Larger systems may use 5s → 30s → 2m → 10m buckets, or add jitter at the orchestration layer so bursts of messages do not wake up simultaneously and spike load. With fixed-TTL queues, jitter requires extra buckets, time grouping, or another scheduling mechanism.

**Idempotency.** RabbitMQ + manual ACK + publisher confirms do not form an atomic transaction across business work, publishing the new message, and ACKing the old message. Store a unique processing key, use upserts or unique constraints, and define behavior on redelivery.

**Publisher confirms, returned messages, and DLX.** Confirms/returns verify the **application's publish** to the retry exchange. The **broker dead-lettering from the retry queue back to the work exchange** is a separate stage; safety and forwarding guarantees depend on RabbitMQ configuration, queue type, and broker failure modes. Monitor unroutable/dead-lettered messages, keep queues durable, and choose mechanisms aligned with your data guarantees.

**Monitoring and handling the DLQ.** Monitor message counts in `order.retry.*.q` and `order.dead.q`, queue age, retry counts, and post-retry success rate. A DLQ needs a process to investigate, fix root causes, and replay with control; never automatically drain the entire DLQ back into the work queue in an infinite loop.

**Republish failures.** In the example, when a publish cannot be confirmed, the consumer calls `basicNack(requeue=true)` on the original to avoid losing work. This is a recovery fallback during infrastructure problems, but it can cause a hot retry loop if the broker keeps rejecting publishes. Real systems should emit logs/metrics/alerts, rate-limit, or pause the consumer during prolonged outages.

**Wait-time precision.** TTL + DLX fits approximate bucketed delays. If you need exact wall-clock schedules or must orchestrate millions of tasks with individual due dates, evaluate a scheduler, job manager, or dedicated delayed messaging mechanism.

## 8. Self-check questions

1. Why does `basicNack(requeue=true)` fail to create a steady retry wait?
2. Which event moves a message from the retry queue back to the work queue? Which exchange and binding decide the destination?
3. How does `x-message-ttl` differ from `x-expires`?
4. Why should the original message be ACKed **after** the retry publish is confirmed? Where does duplicate risk still remain?
5. With `MAX_RETRIES = 3`, at most how many times does the consumer process the message before rejecting it to the DLQ?
6. Why are retry limits, permanent-error classification, and idempotency still required even when you have a DLQ?

**Key takeaway:** The consumer actively publishes retryable messages to a retry exchange. TTL holds messages in the retry queue; upon expiration, the DLX returns them to the work queue. Terminal failures go to the DLQ, while ACKs, confirms, retry caps, and idempotency keep message loss and duplicate processing under control.
