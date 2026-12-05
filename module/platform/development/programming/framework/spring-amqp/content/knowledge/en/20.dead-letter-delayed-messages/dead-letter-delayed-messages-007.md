# Limiting retry loops and the final quarantine queue

In an asynchronous system using **RabbitMQ and Spring AMQP**, a message that fails processing should not be put back onto the queue indefinitely. Transient errors such as an overloaded partner API may recover after a pause; by contrast, a malformed payload or business rule violation will keep failing no matter how many times it is processed. This lesson builds a **bounded, delayed retry mechanism that moves terminal failures to a final quarantine queue** (commonly called a *parking-lot queue* or *quarantine queue*).

This is the next step in **Dead-letter and delayed messages**: using Spring AMQP exchanges, queues, bindings, TTL, `RabbitTemplate`, and `@RabbitListener` to control message flow, confirm delivery, and observe failure cases.

## 1. Why limit retries?

Consider a consumer receiving `OrderCreated` events and calling a payment service:

- Payment service returns HTTP 503: **transient error**, worth retrying after 30 seconds.
- `orderId` does not exist or data is invalid: **permanent error**, needs isolation for investigation.
- Consumer always calls `basicNack(tag, false, true)` on error: the message immediately returns to the queue, potentially creating a tight loop that burns CPU and starves valid messages.

A safe design must clearly answer four questions: **at most how many processing attempts**, **how long to wait between attempts**, **where it goes after exhausting attempts**, and **who decides when to replay quarantined messages**.

In this lesson, the convention `MAX_BUSINESS_ATTEMPTS = 4` means **at most four actual invocations of the business handler**, including the initial delivery; it is not four retries *after* the first attempt.

| Concept | Meaning | Does it increment `x-death`? |
|---|---|---|
| Business attempt | Consumer invokes the handler for a message | Not necessarily |
| Retry within one delivery (Spring Retry) | Handler is re-invoked directly inside the consumer thread | No, if not dead-lettered yet |
| `basicNack(tag, false, true)` | Asks the broker to requeue directly | Not a dead-letter event |
| `basicReject(tag, false)` | Rejects **without** requeue; broker uses DLX if configured | Yes, with reason `rejected` |
| Message TTL expires in retry queue | Broker dead-letters due to expiration | Yes, with reason `expired` |

**Important distinction:** the `redelivered` flag only indicates that the broker marked a redelivery, not an accurate counter. Do not use this bit to determine retry counts.

## 2. Pattern: work queue → retry queue → work queue or quarantine

We use three queues and three exchanges (all declared durable):

| Component | Role | Rules |
|---|---|---|
| `orders.work.x` + `orders.work.q` | Receives and processes orders | On reject with `requeue=false`, dead-letters to `orders.retry.x` |
| `orders.retry.x` + `orders.retry.q` | Holds messages for 30 seconds | On TTL expiration, dead-letters back to `orders.work.x` |
| `orders.parking.x` + `orders.parking.q` | Quarantines unprocessable messages | Never auto-routes back to work queue; no automatic retry consumer |

~~~mermaid
flowchart TD
    P["Publisher"] --> WX["orders.work.x"]
    WX --> WQ["orders.work.q"]
    WQ --> C{"@RabbitListener processes"}
    C -->|Success| A["basicAck"]
    C -->|"Transient error, attempts left"| N["basicReject(requeue=false)"]
    N --> RX["orders.retry.x"]
    RX --> RQ["orders.retry.q — TTL 30s"]
    RQ -->|TTL expired, dead-letter| WX
    C -->|"Permanent error / attempts exhausted"| PX["RabbitTemplate publish + publisher confirm"]
    PX --> PQ["orders.parking.x → orders.parking.q"]
    PQ -->|Confirmed and routed| PA["Ack original message"]
    PX -->|Unconfirmed| N
    PQ -.-> OPS["Investigate, fix root cause, manual replay"]
~~~

The normal flow is: first delivery on the work queue → processing fails → broker dead-letters to the retry queue → wait out TTL → broker routes back to the work queue. **The consumer only moves the message to quarantine on permanent errors or once attempts are exhausted.** A quarantined message is no longer inside the automatic retry cycle.

Using TTL on the **retry queue** avoids calling `Thread.sleep` in the consumer and avoids keeping messages in *unacked* state while waiting. The 30-second TTL is a target wait time, not a millisecond-exact guarantee under broker load.

## 3. Counting return cycles with `x-death`

RabbitMQ appends the `x-death` header whenever a message is dead-lettered. It is a history list grouped by **queue + reason** pair, containing `count` and details such as exchange and timestamp; the broker may merge multiple dead-letter events for the same pair into one record.

For example, after a message has returned to the work queue twice, the header may hold information equivalent to:

~~~yaml
x-death:
  - queue: orders.work.q
    reason: rejected
    count: 2
  - queue: orders.retry.q
    reason: expired
    count: 2
~~~

To know how many times the message **failed at the main consumer**, read only the entry with `queue = orders.work.q` and `reason = rejected`. Do not sum all `x-death` entries, because each retry cycle also adds an `expired` entry on the retry queue; summing both double-counts.

When the message arrives at the work queue:

**Current attempt number = 1 + prior `rejected` count at `orders.work.q`.**

| Arrival at work queue | `x-death` for work/rejected before processing | Outcome if transient error repeats |
|---:|---:|---|
| 1 | 0 | Reject → 30-second retry |
| 2 | 1 | Reject → 30-second retry |
| 3 | 2 | Reject → 30-second retry |
| 4 | 3 | Reached 4 attempts → move to quarantine, ack original |
| 5 (only if quarantine failed) | 4 | **Do not execute business logic again**, only attempt to quarantine |

Note: `x-death` reflects **dead-letter** history; it does not automatically count Spring Retry local attempts, direct requeues, or cases where a publisher sends a new message. If your design switches to *republishing* for retries, you need another counting mechanism (e.g., a controlled `retryCount` application header) and explicit caps.

## 4. Declaring the topology in Spring AMQP

The example below uses Spring Boot and `spring-boot-starter-amqp`. Exchange, routing key, and queue names are centralized in one class to prevent mismatches between publisher and consumer.

~~~java
import org.springframework.amqp.core.*;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitTopology {
    public static final String WORK_EXCHANGE = "orders.work.x";
    public static final String WORK_QUEUE = "orders.work.q";
    public static final String WORK_KEY = "orders.work";

    public static final String RETRY_EXCHANGE = "orders.retry.x";
    public static final String RETRY_QUEUE = "orders.retry.q";
    public static final String RETRY_KEY = "orders.retry";

    public static final String PARKING_EXCHANGE = "orders.parking.x";
    public static final String PARKING_QUEUE = "orders.parking.q";
    public static final String PARKING_KEY = "orders.parking";

    @Bean
    DirectExchange workExchange() {
        return new DirectExchange(WORK_EXCHANGE, true, false);
    }

    @Bean
    DirectExchange retryExchange() {
        return new DirectExchange(RETRY_EXCHANGE, true, false);
    }

    @Bean
    DirectExchange parkingExchange() {
        return new DirectExchange(PARKING_EXCHANGE, true, false);
    }

    @Bean
    Queue workQueue() {
        return QueueBuilder.durable(WORK_QUEUE)
                .deadLetterExchange(RETRY_EXCHANGE)
                .deadLetterRoutingKey(RETRY_KEY)
                .build();
    }

    @Bean
    Queue retryQueue() {
        return QueueBuilder.durable(RETRY_QUEUE)
                .ttl(30_000)
                .deadLetterExchange(WORK_EXCHANGE)
                .deadLetterRoutingKey(WORK_KEY)
                .build();
    }

    @Bean
    Queue parkingQueue() {
        return QueueBuilder.durable(PARKING_QUEUE).build();
    }

    @Bean
    Binding workBinding(
            @Qualifier("workQueue") Queue queue,
            @Qualifier("workExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(WORK_KEY);
    }

    @Bean
    Binding retryBinding(
            @Qualifier("retryQueue") Queue queue,
            @Qualifier("retryExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(RETRY_KEY);
    }

    @Bean
    Binding parkingBinding(
            @Qualifier("parkingQueue") Queue queue,
            @Qualifier("parkingExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(PARKING_KEY);
    }
}
~~~

In this example, `orders.work.q` has `orders.retry.x` as its dead-letter exchange. Calling `basicReject(tag, false)` from the consumer therefore causes RabbitMQ to automatically route the message to the retry queue. The retry queue sets `x-message-ttl = 30000` and a DLX pointing back to the work exchange. The quarantine queue is bound separately with no TTL/DLX pointing back to the work queue.

Spring Boot can use `RabbitAdmin` to declare these topology beans at startup. In production systems, manage DLX, TTL, and bindings via deployment configuration or **RabbitMQ policies** when adjustments are needed without altering existing queue arguments. RabbitMQ may reject redeclaring an existing queue under the same name with different arguments.

## 5. Attempt-limited consumer confirming quarantine delivery

To avoid ACKing the original message before the copy reaches the quarantine queue, configure **publisher confirms and returns**:

~~~yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

`publisher-confirm-type: correlated` lets you wait for broker publish confirmation; `publisher-returns` with `mandatory: true` detects messages that could not route to any queue. Only when the publish is confirmed **and not returned** do you ACK the original message. Because these are two separate operations, a duplicate is still possible if the connection drops after publish confirmation and before ACK; downstream processing must be **idempotent**.

The example below uses `@RabbitListener` with manual acknowledgment. Assume `OrderProcessor.process(byte[])` runs business logic and `PermanentOrderException` marks errors that retrying cannot fix (such as invalid data).

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class OrderListener {
    private static final long MAX_BUSINESS_ATTEMPTS = 4;

    private final OrderProcessor processor;
    private final RabbitTemplate rabbitTemplate;

    public OrderListener(OrderProcessor processor, RabbitTemplate rabbitTemplate) {
        this.processor = processor;
        this.rabbitTemplate = rabbitTemplate;
    }

    @RabbitListener(queues = RabbitTopology.WORK_QUEUE, ackMode = "MANUAL")
    public void consume(Message message, Channel channel) throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        long attempt = 1 + priorRejections(message);

        // Quarantine may have failed previously: never run business logic a 5th time.
        if (attempt > MAX_BUSINESS_ATTEMPTS) {
            parkOrRetry(message, channel, tag, attempt, "parking_unavailable");
            return;
        }

        try {
            processor.process(message.getBody());
        } catch (PermanentOrderException ex) {
            parkOrRetry(message, channel, tag, attempt, "permanent_error");
            return;
        } catch (Exception ex) {
            if (attempt < MAX_BUSINESS_ATTEMPTS) {
                channel.basicReject(tag, false); // DLX → retry queue
            } else {
                parkOrRetry(message, channel, tag, attempt, "attempts_exhausted");
            }
            return;
        }

        channel.basicAck(tag, false); // Only ack after processing succeeds.
    }

    private long priorRejections(Message message) {
        Object raw = message.getMessageProperties().getHeaders().get("x-death");
        if (!(raw instanceof List<?> deaths)) {
            return 0;
        }
        for (Object item : deaths) {
            if (!(item instanceof Map<?, ?> death)) {
                continue;
            }
            boolean fromWork = RabbitTopology.WORK_QUEUE.equals(
                    String.valueOf(death.get("queue")));
            boolean rejected = "rejected".equals(
                    String.valueOf(death.get("reason")));
            Object count = death.get("count");
            if (fromWork && rejected && count instanceof Number number) {
                return number.longValue();
            }
        }
        return 0;
    }

    private void parkOrRetry(
            Message source, Channel channel, long tag,
            long attempt, String failureType) throws IOException {

        MessageProperties props = new MessageProperties();
        props.setContentType(source.getMessageProperties().getContentType());
        props.setContentEncoding(source.getMessageProperties().getContentEncoding());
        props.setCorrelationId(source.getMessageProperties().getCorrelationId());
        props.setMessageId(UUID.randomUUID().toString());
        props.setHeader("originalMessageId",
                source.getMessageProperties().getMessageId());
        props.setHeader("businessAttempts", attempt);
        props.setHeader("failureType", failureType);
        Message parked = new Message(source.getBody(), props);

        boolean published = false;
        try {
            CorrelationData correlation =
                    new CorrelationData(UUID.randomUUID().toString());
            rabbitTemplate.send(
                    RabbitTopology.PARKING_EXCHANGE,
                    RabbitTopology.PARKING_KEY,
                    parked,
                    correlation);
            CorrelationData.Confirm confirm =
                    correlation.getFuture().get(5, TimeUnit.SECONDS);
            published = confirm.isAck() && correlation.getReturned() == null;
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            // Log/alert in a real application.
        } catch (Exception ex) {
            // Log/alert: could not confirm quarantine publish.
        }

        if (published) {
            channel.basicAck(tag, false);
        } else {
            // Do not lose original message; send back through retry queue via DLX,
            // then only attempt quarantine again (never re-run business logic).
            channel.basicReject(tag, false);
        }
    }
}
~~~

Key decision points in the code:

1. **Count only work queue `x-death` entries with reason `rejected`.** For a new message, the attempt number is 1; after three dead-letters from the work queue, the next run is attempt 4.
2. **Permanent errors** go straight to quarantine. **Transient errors** use the DLX/TTL loop while attempts remain.
3. **Failures after the 4th attempt** are sent to quarantine and the original message is ACKed *after* publish confirmation.
4. **If quarantine cannot be confirmed**, reject the original so the broker sends it through the retry queue. Upon return, the `attempt > MAX_BUSINESS_ATTEMPTS` guard prevents executing business logic again. Emit an alert because quarantine may be degraded.
5. Headers on the parked message record the original message ID, failure reason, and attempt count. Do not forge or edit `x-death`: that is broker-managed history.

In production code, selectively copy the business/trace headers needed for investigation (such as schema version or correlation ID) rather than blindly copying every broker header. This sample omits logging, metrics, and detailed exception classification rules to keep the focus on retry termination conditions.

## 6. Quarantine is a stop for investigation, not the next retry queue

Messages in `orders.parking.q` should be preserved for operations or a controlled admin workflow. Each quarantined record should support traceability:

- Original message ID and correlation ID; receipt timestamp, source exchange/queue.
- Payload and schema version needed to reproduce the error; mask sensitive data in logs.
- Attempt count, error code, failure category (transient/permanent), consumer version.
- Handling state: uninvestigated, root cause identified, replayed, or intentionally discarded.

**Manual replay workflow**: fix root cause → verify message is still valid → perform a controlled publish back to `orders.work.x` → wait for publisher confirm → only then acknowledge/delete the quarantined message. Before replaying, reset the retry counter *per application convention* and keep a link to the original message for audit; do not propagate raw `x-death` headers as a custom counter. A replayed message can re-trigger business side effects, so consumers need an idempotency key based on business keys (e.g., `orderId` + event type).

The quarantine queue must not have an automatic binding back to the work queue, must not schedule infinite retries, and must not have a consumer blindly calling `basicNack(requeue=true)`. You can set appropriate retention and access controls to manage capacity, but deletion windows must align with investigation needs and data policies.

## 7. Distinction from quorum queue delivery limits

RabbitMQ also supports a delivery limit (*delivery limit*) on **quorum queues**, triggered when a message is repeatedly returned to the same queue with `requeue=true`. Once the threshold is exceeded, the broker can dead-letter the message to a configured DLX/quarantine.

Example of a **different** model, without the work → TTL retry loop shown above:

~~~java
@Bean
Queue quorumWorkQueue() {
    return QueueBuilder.durable("orders.quorum.work.q")
            .withArgument("x-queue-type", "quorum")
            .withArgument("x-delivery-limit", 5)
            .deadLetterExchange("orders.parking.x")
            .deadLetterRoutingKey("orders.parking")
            .build();
}
~~~

In this model, the broker manages the redelivery limit on the quorum queue; the consumer must choose an appropriate requeue strategy. The `x-delivery-count` header reflects failed redeliveries recorded by the quorum queue, with different semantics from `x-death`. **Do not treat a quorum queue's `x-delivery-limit` as an interchangeable counter** for the TTL + DLX retry queue cycle: these are two distinct mechanisms with different counting milestones. If you want backoff in the quorum requeue model, you must design it explicitly, because direct requeues can execute very rapidly.

With consumer-side Spring Retry as well, `maxAttempts(3)` only controls **three invocations inside the application**, not three RabbitMQ dead-letter cycles. When combining Spring Retry with a broker loop, verify the actual maximum executions, which can equal the product of both limits.

## 8. Testing failure flows and operational observability

Before deploying, test at least these scenarios:

| Scenario | Expected outcome |
|---|---|
| Succeeds on first attempt | One business execution, ack; retry and quarantine remain empty |
| Transient failure twice then succeeds | Three executions, two passes through TTL retry, nothing in quarantine |
| Permanent error on first attempt | Moves to quarantine with `businessAttempts = 1`, without waiting for remaining attempts |
| Message always hits transient error | Exactly four business executions, then quarantined |
| Parking exchange has no binding | Publisher return; original is not acked; retries via TTL and raises alert |
| Broker disconnects after quarantine publish | Duplicate may occur on redelivery; trace and deduplicate by message/business key |
| Recovering message from quarantine | Replay only after fixing bug; confirm publish before deleting parked copy |

Signals to monitor include depth and age of `orders.retry.q`/`orders.parking.q`, reject/dead-letter rate, limit-exceeded counts, publish/confirm/return failures, post-retry success rate, and messages awaiting manual action. If quarantine keeps growing, that is an incident requiring investigation—not a sign the system healed itself.

Common implementation mistakes:

- **`basicReject(false)` without declaring a valid DLX/binding:** messages risk being dropped. Verify queue arguments, exchange existence, and routing keys/bindings.
- **Summing all `x-death` entries:** one work/retry cycle creates both `rejected` and `expired`, causing early termination.
- **ACKing before quarantine publish is confirmed:** risks message loss if publishing fails or is unroutable.
- **Assuming publisher confirm + consumer ack form an atomic transaction:** connection failures can split the two; prepare for *at-least-once delivery* and duplicates.
- **Auto-replaying quarantine:** poison messages can recreate an infinite loop beyond planned retry limits.
- **Calling `Thread.sleep` in a listener:** ties up consumers and keeps messages unacked, hurting throughput; use TTL retry queues or an appropriate scheduling/delay mechanism for longer waits.

## 9. Design principles to remember

Retry limits must be measured in one clear unit: business executions, dead-letter rounds, or broker redeliveries. For a **Spring AMQP + RabbitMQ DLX/TTL** flow, filter `x-death` by **work queue + reason rejected**, count the first execution as 1, and terminate in an independent **parking-lot queue**. Only ACK the original message after business success or confirmed quarantine handoff; measure quarantine handoff failures, enforce idempotency, and require human oversight for replays.
