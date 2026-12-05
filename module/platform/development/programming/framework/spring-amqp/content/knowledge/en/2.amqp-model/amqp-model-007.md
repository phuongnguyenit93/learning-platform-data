# Consumer Acknowledgement and Publisher Confirm Are Two Independent Mechanisms

In RabbitMQ's AMQP model, a message crosses **two distinct responsibility boundaries**: the publishing application hands the message to the broker, and then the broker delivers the message to the consumer. Spring AMQP supports both directions through `RabbitTemplate` and `@RabbitListener`, yet a response in one direction **does not replace** a response in the other.

For example: an order service sends an `order.created` event using `RabbitTemplate`. RabbitMQ can confirm that it accepted that publish, while the order-processing service has not yet received it, failed while processing it, or has not acknowledged the message. Thus, the question "did the broker receive the message?" is completely different from "did the consumer finish processing the message?".

## 1. Distinguishing Confirmation Scopes

| Aspect | Publisher confirm | Consumer acknowledgement |
|---|---|---|
| Who emits the signal? | RabbitMQ sends feedback back to the **publisher** | Consumer sends feedback back to **RabbitMQ** |
| What is being confirmed? | RabbitMQ's status handling a single **publish** | The consumer's status handling a single **delivery** |
| Signal direction | Broker → publisher | Consumer → broker |
| Spring AMQP side | `RabbitTemplate`, `ConfirmCallback`, `CorrelationData` | `@RabbitListener`, ACK mode, and `Channel.basicAck/basicNack/basicReject` |
| Identifier tied to the response | Publish sequence number on the publishing channel; `CorrelationData` can be attached on the app side | `deliveryTag` on the receiving channel |
| A successful ACK means... | The broker confirmed the publish under the publisher confirms mechanism | The broker can treat the corresponding delivery as acknowledged by the consumer and remove it from the queue |
| ACK does **not** prove | That a consumer received/processed it; that the message was definitely routed to a queue | That the publisher received a confirm; that business operations are guaranteed free of duplicates |

```mermaid
sequenceDiagram
    participant P as Publisher (RabbitTemplate)
    participant B as RabbitMQ (exchange/queue)
    participant C as Consumer (@RabbitListener)
    P->>B: basic.publish(exchange, routingKey, message)
    par Feedback toward publisher
        B-->>P: publisher confirm (basic.ack / basic.nack)
    and Feedback toward consumer
        B->>C: basic.deliver(message, deliveryTag)
        C-->>B: consumer basic.ack / basic.nack / basic.reject
    end
    Note over P,C: Both responses belong to separate channels/lifecycles; actual order may differ.
```

Note: the AMQP 0-9-1 protocol uses the command name `basic.ack` in both directions. **Sharing the same command name does not mean sharing the same meaning.** A consumer's `deliveryTag` cannot be matched against a publisher's publish sequence number; each is meaningful only within its own channel.

## 2. Consumer Acknowledgement: The Broker Needs to Know How a Delivery Was Handled

When manual acknowledgement is enabled, the broker puts a message into the **unacked** state after delivering it to a consumer. The application decides when to respond:

- `channel.basicAck(deliveryTag, false)`: confirms the delivery was processed; RabbitMQ clears that delivery from the unacked state.
- `channel.basicNack(deliveryTag, false, true)`: reports processing did not succeed and requests **requeue**. The message may be redelivered, even to a different consumer.
- `channel.basicNack(deliveryTag, false, false)` or `channel.basicReject(deliveryTag, false)`: rejects and **does not requeue**; the message goes to a dead-letter exchange if the queue has a dead-letter configuration, otherwise it is discarded.

For `basicAck`/`basicNack`, the `multiple=false` parameter scopes the operation to **a single delivery tag**. When `multiple=true`, the broker can apply ACK/NACK to multiple unacknowledged deliveries on the same channel up to that tag; using it carelessly can accidentally acknowledge messages that are not yet finished.

If the consumer's channel or connection closes while deliveries remain unacknowledged, RabbitMQ can place the unacked messages back into the queue for redelivery. This prevents losing work when a consumer crashes, yet it also introduces **duplicate processing** risk: business logic committed data, and then the process crashed before sending `basicAck`.

### ACK Modes in Spring AMQP

Three common listener modes:

| Mode | How It Works |
|---|---|
| `AcknowledgeMode.AUTO` | The **listener container** automatically ACKs upon successful execution; automatically applies reject/error handling when the listener throws an exception. |
| `AcknowledgeMode.MANUAL` | The application must explicitly send ACK/NACK/REJECT, typically using `com.rabbitmq.client.Channel`. |
| `AcknowledgeMode.NONE` | Uses broker-side mode without waiting for consumer acknowledgement (`autoAck`); the broker does not wait for the business processing callback. |

Spring listener container's name `AUTO` is easy to misread: it means *the container auto-acknowledges after the listener runs*, unlike RabbitMQ's `autoAck=true` mode (which corresponds to Spring `NONE`). This lesson uses `MANUAL` so the ACK decision point is clearly visible.

The design rule is to **ACK only after the business work that needs protection has finished**. If there is a database transaction, let the transaction commit successfully before ACKing; do not ACK immediately upon receiving the message. For transient errors, apply a bounded retry or backoff policy rather than infinite `requeue=true`, which creates a CPU-burning loop. For permanent data errors, typically reject without requeue and route to a DLQ for inspection.

## 3. Publisher Confirm: The Broker Responds to a Publish

Publisher confirms are enabled on the **publishing channel**. After the publisher sends `basic.publish`, RabbitMQ responds asynchronously with an ACK or NACK tied to that publish. In Spring AMQP, `publisher-confirm-type: correlated` lets you track the result via `RabbitTemplate.ConfirmCallback` and correlate it with `CorrelationData`.

How to interpret each outcome correctly:

| Publisher Outcome | Interpretation and Action |
|---|---|
| `ack=true` | The broker confirmed the publish. This **does not prove a consumer processed it** and by itself does not guarantee the message entered a queue that has consumers. |
| `ack=false` (`nack`) | The broker reports it could not confirm the publish; log the reason and evaluate retries according to policy. |
| No confirm before timeout, connection lost | **Unknown state**: do not conclude the broker definitely did not receive it. If replaying, you must tolerate possible duplicate messages. |

Having `rabbitTemplate.convertAndSend(...)` return normally only tells you that the send call completed on the application side at that moment; **it does not mean a publisher confirm has arrived**. Confirms are handled via the callback or corresponding future, and timeouts must also be monitored.

### A Confirm ACK Can Still Accompany a Message with No Receiving Queue

A publish to an **existing exchange** whose `routingKey` matches no binding can still receive a broker **confirm ACK**, even though the message was routed to zero queues. When `mandatory` and publisher returns are enabled, RabbitMQ returns the unroutable message with `basic.return`; in Spring AMQP, this is handled via `ReturnsCallback`.

- **Confirm callback** answers: how did the broker respond to the publish?
- **Returns callback** answers: was the message **returned by the broker because it was unroutable**?
- **Consumer ACK** answers: has the consumer acknowledged a specific delivery?

These three signals cannot substitute for one another. Seeing both a `return` and a `confirm ACK` is **valid**, not contradictory: the broker successfully handled the publish operation but found no matching queue. Without `mandatory`/returns enabled, an unroutable message may be dropped while the publisher still receives a confirm ACK.

Publisher confirms must also be paired with proper durability design: use durable queues/exchanges when needed, persistent messages where appropriate, understand the storage/replication policy of the queue type, and monitor routing errors. Do not infer an "exactly-once processing" guarantee from confirms alone.

## 4. Example with Spring Boot and Spring AMQP

Suppose RabbitMQ has an exchange `orders.events`, a queue `orders.created.q`, and a binding with routing key `order.created`. These names are illustrative; the exchange, queue, and binding must be pre-declared or declared by the application using `Declarables`/`RabbitAdmin`.

### 4.1. Enabling Confirms, Returns, and Manual Acknowledgement

```yaml
# application.yml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: manual
```

`publisher-confirm-type` and `publisher-returns` configure the **publisher**, while `listener.simple.acknowledge-mode` controls the **consumer listener container** (for `simple` containers). They govern two independent directions.

### 4.2. Publisher Side: Attaching a Correlation ID and Handling Feedback

```java
@Configuration
class PublisherConfig {
    private static final Logger log = LoggerFactory.getLogger(PublisherConfig.class);

    @Bean
    RabbitTemplate rabbitTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setMandatory(true);

        template.setConfirmCallback((correlation, ack, reason) -> {
            String eventId = correlation == null ? "unknown" : correlation.getId();
            if (ack) {
                log.info("Broker confirmed publish, eventId={}", eventId);
            } else {
                log.error("Broker NACK, eventId={}, reason={}", eventId, reason);
            }
            // Real application: durably update publish state.
        });

        template.setReturnsCallback(returned -> {
            log.error("Unroutable: exchange={}, key={}, reason={}",
                returned.getExchange(),
                returned.getRoutingKey(),
                returned.getReplyText());
            // Real application: record the unrouted event.
        });
        return template;
    }
}

@Component
class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    void publishOrderCreated(String eventId, String jsonPayload) {
        CorrelationData correlation = new CorrelationData(eventId);
        rabbitTemplate.convertAndSend(
            "orders.events", "order.created", jsonPayload, correlation);
        // At this point, we cannot yet assert a confirm ACK has arrived.
    }
}
```

The Java snippets above focus on the API; include the corresponding Spring AMQP, Spring Framework, and SLF4J imports. `eventId` should be unique and persisted alongside event publish state for reconciliation after application restarts. Callbacks that only log are observability examples, **not** a durable retry/reconciliation mechanism. A `RabbitTemplate` typically has only one `ConfirmCallback` and one `ReturnsCallback`; if multiple components need visibility, centralize callback registration in one place.

### 4.3. Consumer Side: Completing Business Logic Before ACKing

```java
@Component
class OrderConsumer {
    private final OrderProcessingService orderService;

    OrderConsumer(OrderProcessingService orderService) {
        this.orderService = orderService;
    }

    @RabbitListener(queues = "orders.created.q", ackMode = "MANUAL")
    public void consume(Message message, Channel channel) throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        String payload = new String(message.getBody(), StandardCharsets.UTF_8);

        try {
            // Service performs idempotent processing and commits DB before returning.
            orderService.processIdempotently(payload);
        } catch (NonRetryableOrderException e) {
            channel.basicReject(tag, false);   // Do not requeue; DLX if configured.
            return;
        } catch (Exception e) {
            channel.basicNack(tag, false, true); // Example transient error.
            return;
        }

        channel.basicAck(tag, false);            // ACK after successful processing.
    }
}
```

`OrderProcessingService` and `NonRetryableOrderException` are business types to implement in your application. A practical implementation of `processIdempotently` runs inside a database transaction, inserts `eventId` with a `UNIQUE` constraint, checks whether the event was already applied, and applies business updates only if absent. The transaction should complete when the service method returns, **before** the `basicAck` call in the listener.

If `basicAck` fails due to a dropped connection after the DB commits, the broker can still redeliver the message. That is why the `eventId` check cannot be omitted. Conversely, if you ACK first and DB processing fails, the broker may have already removed the delivery from the queue and the work is lost.

The `basicNack(..., true)` call only illustrates the requeue branch. In production, limit attempt counts, classify errors, and consider TTL + DLX or Spring AMQP's retry mechanisms to avoid endless immediate redelivery. `basicReject(..., false)` only reaches a DLQ if the topology has a matching dead-letter configuration.

## 5. Connecting the States: One ACK Does Not Imply the Other

| Situation | What Does the Publisher See? | What Can Happen at Broker/Consumer? | Consequence |
|---|---|---|---|
| Broker receives and routes successfully; consumer finishes | Confirm ACK | Consumer ACKs after processing | Happy path, though idempotency is still needed for any possible redelivery. |
| Broker receives message; consumer fails processing | Confirm ACK | Consumer NACKs/requeues or rejects/DLX | Publisher confirm **does not change** when the consumer fails processing. |
| Broker receives message; consumer crashes mid-processing | Confirm ACK | Unacked message may be redelivered when channel closes | A new consumer may encounter a message the old consumer partially handled or already committed to DB. |
| Wrong routing key, no matching queue | May still confirm ACK | Message is returned when `mandatory` is enabled; no consumer ACK | Must monitor **returns** and bindings, not just confirms. |
| Publisher loses connection before seeing confirm | NACK or timeout/unknown result | Broker may have already received the message before the drop | Retrying can create duplicates; use event IDs and reconciliation. |

There is no single "end-to-end" ACK connecting publisher confirms with consumer acknowledgements. They belong to **two different channels, two different response messages, and two different points of responsibility**. Even when `ack=true` is observed on both sides, writing to the producer DB, passing a message through the broker, and updating the consumer DB do not automatically form a single distributed transaction.

## 6. Building Reliability from Two Independent Mechanisms

1. **Track publishes separately:** attach `eventId`/`CorrelationData`, handle confirm ACK/NACK, timeouts, and `ReturnsCallback`; do not treat `convertAndSend` returning as confirmed.
2. **Track deliveries separately:** on the consumer, ACK after business work commits; distinguish transient from permanent errors when choosing retry/requeue/DLX.
3. **Expect duplicates:** the same event may be republished or redelivered; design idempotent consumers using `eventId`, data constraints, and transactions.
4. **Verify topology:** exchanges, routing keys, bindings, queues, durable/persistent policies, and DLXs must match data-loss and recovery requirements.
5. **Isolate publisher data risk:** if publishing a message must accompany a database update, consider the **transactional outbox** pattern so there is no gap between DB commit and message send; the outbox worker still needs confirms, returns, and resend handling.
6. **Observe independent metrics:** messages awaiting publish confirm, returned/unroutable messages, queue ready/unacked counts, ACK/NACK rates, redeliveries, retries, and DLQ depth. Prolonged growth in unacked messages can indicate slow consumers, missing ACKs, or high prefetch.

## 7. Hands-On Verification Exercise

Using the topology `orders.events` → (`order.created`) → `orders.created.q`, perform each step:

1. **Normal flow:** publish an `eventId`, observe `ConfirmCallback(ack=true)`, have the consumer process it and send `basicAck`; cross-check logs at both ends.
2. **Wrong routing key:** publish with `order.unknown` when no matching binding exists; observe `ReturnsCallback` if `mandatory` is enabled, while confirm may still ACK. Verify no consumer receives it.
3. **Processing error:** trigger a transient error in the consumer; observe NACK and redelivery. Verify the earlier publisher confirm does not change. Stop the test promptly to avoid endless requeuing.
4. **Post-commit failure:** simulate the consumer process terminating after writing to the DB but before ACKing; when the message is redelivered, verify `eventId` prevents duplicate business execution.
5. **Lost confirm:** induce a connection failure on the publisher around send time; record the uncertain outcome and retry with the same `eventId`. Verify idempotency before treating retries as safe.

**Self-check:** If the log says `publisher confirm: ACK`, can you conclude the order was processed successfully? **No.** You only know the broker confirmed that publish; consumer/business execution must be observed separately. If the consumer has ACKed, can you conclude the corresponding publish just received a confirm? **Also no.** Consumer ACK belongs to a delivery on the receiving channel, completely separate from publisher confirms.
