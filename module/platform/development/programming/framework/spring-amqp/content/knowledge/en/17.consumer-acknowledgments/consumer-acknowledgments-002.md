# Distinguishing Spring's AUTO from Broker Auto-Ack

In asynchronous systems built with **RabbitMQ and Spring AMQP**, the question "has the message been acknowledged?" has at least two interpretations: **Spring decided to send ACK after processing**, or **RabbitMQ did not require an ACK at delivery time**. Both can loosely be called *automatic acknowledgement*, yet they create **completely different reliability contracts**.

This lesson belongs to the **Consumer Acknowledgments** chapter and focuses on the critical distinction:

- **Spring AMQP `AcknowledgeMode.AUTO`:** the Spring listener container **actively sends ACK after the listener succeeds**, and decides reject/NACK on processing errors according to policy.
- **AMQP 0-9-1 broker auto-ack/no-ack:** RabbitMQ **does not wait for a consumer ACK**; upon delivering the message, it considers the delivery settled at the protocol level. In Spring AMQP, the corresponding mode is **`AcknowledgeMode.NONE`**, not `AUTO`.

This distinction directly affects message redelivery, risk of losing work, duplicate handling, retries, dead-lettering, prefetch, and how you implement `@RabbitListener`. At the same time, you must keep clear boundaries between **publisher confirms/returns**, database transactions, and queue state monitoring.

After this lesson, you will be able to accurately explain the two kinds of "auto", configure all three modes AUTO/MANUAL/NONE, know where ACK/NACK happens, choose a model aligned with business guarantees, and verify behavior on RabbitMQ.

## 1. Separating the two meanings of "automatic" from the start

In the RabbitMQ Java client, a consumer is registered via the AMQP `basic.consume` command; a boolean parameter often called `autoAck` or `noAck` (depending on API/terminology) tells the broker **whether it needs to wait for the consumer to send `basic.ack`**.

In Spring, `AcknowledgeMode` describes how **the container manages ACK on behalf of application code**. Mode names reflect *who sends the ACK*, not how RabbitMQ treats delivery state.

| Spring mode | Broker semantics | Who acknowledges the delivery? | When the listener fails after receipt |
| --- | --- | --- | --- |
| **`AcknowledgeMode.AUTO`** | Consumes **requiring consumer ACK** (broker is not in no-ack mode) | **Spring container** sends `basic.ack` after successful processing; on error, uses reject/NACK per policy | May requeue, retry, or route to DLX depending on policy |
| **`AcknowledgeMode.MANUAL`** | Consumes **requiring consumer ACK** | Application code decides `basicAck`, `basicNack`, or `basicReject`; must do so accurately and completely | If neither ACK nor NACK is sent, delivery stays unacked until channel/connection closes or application decides |
| **`AcknowledgeMode.NONE`** | Consumes with **broker auto-ack/no-ack** | No manual ACK per delivery | Message is already considered handled by the broker; listener error does not make the broker redeliver it via ACK mechanics |

**Core takeaway:** Spring's `AUTO` is **not** RabbitMQ's `autoAck=true`. For most business processing that can fail and requires recovery, AUTO (or MANUAL when truly needed) is usually far more appropriate than NONE.

### 1.1. Visualizing the two timelines

```mermaid
sequenceDiagram
    participant Q as RabbitMQ queue
    participant S as Spring container (AUTO)
    participant L as @RabbitListener
    Q->>S: basic.deliver, awaiting ACK
    S->>L: Invoke listener method
    L-->>S: Processing succeeded
    S->>Q: basic.ack(deliveryTag)
    Note over Q,S: Delivery acknowledged after processing
```

```mermaid
sequenceDiagram
    participant Q as RabbitMQ queue
    participant S as Spring container (NONE)
    participant L as @RabbitListener
    Q->>S: basic.deliver in no-ack mode
    Note over Q,S: Broker does not wait for basic.ack
    S->>L: Invoke listener method
    L--xS: Exception or process crash
    Note over Q,L: Broker does not redeliver this delivery just because the listener failed
```

Both models can run on **a durable queue** bound properly to an exchange, yet **a durable queue cannot rescue a delivery already considered finished due to broker auto-ack**.

## 2. What does ACK confirm, and what does it NOT confirm?

In AMQP 0-9-1, RabbitMQ delivers messages to a consumer over a channel. In acknowledged modes, each delivery carries a **`deliveryTag` scoped to that specific channel**. ACK tells the broker that the consumer has taken responsibility for processing this delivery so RabbitMQ can remove it from the unacknowledged state.

### 2.1. A complete publish–consume chain

```mermaid
flowchart LR
    P["Publisher<br/>RabbitTemplate"] -->|"basic.publish"| E["Exchange"]
    E -->|"routing/binding"| Q["Queue"]
    Q -->|"basic.deliver"| L["Spring @RabbitListener"]
    E -. "Publisher confirm ACK/NACK" .-> P
    E -. "basic.return if unroutable + mandatory" .-> P
    L -. "Consumer basic.ack/nack" .-> Q
```

Keep these distinct:

- **Publisher confirm:** the broker responds regarding **a publish attempt**, which does not prove the listener executed successfully.
- **Publisher return:** a `mandatory` message could not be routed from the exchange to any queue under the matching conditions; distinct from consumer reject.
- **Consumer ACK/NACK:** the receiver's response about **a specific delivery**, independent of publisher confirms.
- **Business outcome:** whether the database committed, an email was actually sent, or an external transaction succeeded is **the application's responsibility to guarantee**; ACK does not create a transaction spanning those systems.

ACK normally removes the delivery from `messages_unacknowledged` and marks it complete from the broker's viewpoint. It **does not guarantee end-to-end exactly-once**: the same event can still be published twice or redelivered if an ACK is lost.

### 2.2. Why you must always consider the failure window

Consider Notification processing event `evt-1001`:

1. The consumer receives the message and writes a log.
2. The consumer calls the email service; the email is sent.
3. Before Spring can send `basic.ack`, the connection drops.
4. RabbitMQ never receives the ACK, so it may redeliver the message once the channel/connection closes.

In AUTO, this mechanism **reduces the risk of losing work**, at the cost of accepting possible **duplicate processing**. The consumer should use an event ID, state table, or idempotency key so it does not send the same business email twice.

Conversely, in NONE, the broker never waits for step 3. If the process dies between steps 1 and 2, that delivery **is not recovered via consumer ACK**. This is why choosing a mode must tie directly to business requirements.

## 3. Spring AUTO: the container sends ACK after processing

`AcknowledgeMode.AUTO` is the standard mode when using `@RabbitListener`. The listener simply executes business logic and either returns normally or throws an exception; the Spring container manages `basic.ack` and `basic.reject`/`basic.nack`.

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderNotificationListener {

    @RabbitListener(queues = "orders.notifications")
    public void onMessage(String orderId) {
        // In a real system, check event ID / idempotency.
        // If this work throws an exception, Spring applies the error policy.
        sendNotification(orderId);
    }

    private void sendNotification(String orderId) {
        System.out.println("Send notification for " + orderId);
    }
}
```

### 3.1. When the method returns normally

Under the standard synchronous model:

1. The broker delivers the message and marks it awaiting acknowledgement.
2. Spring passes the message to the listener, potentially via a `MessageConverter`.
3. The listener runs successfully and returns.
4. The container sends ACK according to container configuration.

The phrase "after processing" should be understood accurately: with certain **batch ACK** settings, transactions, or framework-supported async listeners, the moment the ACK frame is sent may not coincide exactly with a synchronous method returning. Still, the essential fact remains that **Spring owns sending the ACK**, rather than broker no-ack.

### 3.2. When the listener throws an exception

If the listener throws an error, the container can:

- Apply a retry interceptor (if configured), retrying with limits/backoff.
- Reject/NACK and **requeue** so the broker redelivers, when policy dictates.
- Reject/NACK **without requeue** so the broker dead-letters it if the queue has a valid DLX.
- Use an error handler to classify fatal errors, such as malformed message conversion; exact behavior depends on Spring AMQP version/configuration.

For instance, setting `defaultRequeueRejected=false` causes final rejected errors to **not return to the original queue**. **That alone does not create a DLQ**: a dead-letter exchange, queue, and binding must be properly declared, otherwise the message can be discarded.

### 3.3. AUTO does not guarantee background tasks have finished

A dangerous anti-pattern:

```java
// Example NOT RECOMMENDED for critical side effects:
@RabbitListener(queues = "orders.notifications")
public void onMessage(String orderId) {
    executor.execute(() -> sendNotification(orderId));
    // Method returns before the task actually completes.
}
```

With a synchronous `void` listener, the container treats **scheduling the task** as completing the listener and sends ACK. If the background task fails after ACK, the broker no longer holds the delivery to redeliver.

Safer approaches:

1. Perform the work synchronously inside the listener, returning only after side effects finish.
2. Persist a job into **durable storage** within an appropriate transaction before ACK, then let a separate worker process it.
3. Use an **asynchronous listener return type** supported by your Spring AMQP version; verify that the framework defers ACK until the future/mono completes and handles errors properly.
4. Use MANUAL ACK if you genuinely need to coordinate completion, while carefully managing channels, delivery tags, and threading.

**Simply adding `@Async` or calling `CompletableFuture.runAsync(...)` without changing the ACK contract does not solve reliability.**

## 4. Broker auto-ack: corresponding to Spring AcknowledgeMode.NONE

In the RabbitMQ Java client, you can register a consumer as:

```java
// Illustrative RabbitMQ Java client API, not Spring:
channel.basicConsume("orders.notifications", true, deliverCallback, cancelCallback);
//                                           ^^^^
// true = autoAck: broker does not wait for basic.ack from the consumer.
```

When using `AcknowledgeMode.NONE` with Spring AMQP, the idea is equivalent: the broker does not wait for manual client ACKs. In that mode:

- RabbitMQ treats the message as completed upon delivering it to the consumer under auto-ack semantics, without waiting for Java processing.
- Parsing failures, database errors, or a JVM crash after delivery **do not cause the broker to automatically requeue that delivery for missing an ACK**.
- The application **must not manually call `basicAck`/`basicNack`** for deliveries that have no pending acknowledgement state.
- The broker does not track that delivery in `messages_unacknowledged` the way it does for AUTO/MANUAL.
- Consumer backpressure via unacked-prefetch **does not work the same way**; auto-ack risks flooding the client with messages and spiking resource consumption if it falls behind.

### 4.1. Does NONE have legitimate use cases?

Yes, though narrow: **best-effort** data, droppable messages, non-critical telemetry, or ephemeral notifications whose source can be replayed cleanly from another system and where losing some deliveries is acceptable to the business.

For example, a dashboard displaying live status hints may use broker auto-ack if an event merely triggers a UI refresh and a fresh snapshot arrives next cycle. However, sending invoices, debiting accounts, placing orders, or unlosable batch jobs are generally **unsuitable**.

Keep in mind that high throughput via NONE can back up in client memory; it is **not automatically a safe throughput-boosting strategy**.

### 4.2. Do not infer behavior from the word "automatic" in older docs

Terminology:

| Term | Technically accurate meaning | Common misconception |
| --- | --- | --- |
| **Spring AUTO** | Spring container ACKs based on listener outcome | Thinking the broker already ACKed upon delivery |
| **RabbitMQ autoAck=true / noAck** | Broker does not require consumer `basic.ack` | Thinking Spring still monitors success to send ACK |
| **Spring NONE** | Spring setting selecting broker-side no-ACK consumption | Thinking it means "unconfigured default" |
| **Spring MANUAL** | Application sends ACK/NACK on the matching channel | Thinking you must ACK right when starting to process |

In most standard listener container configurations, **Spring's AUTO is the effective default**, though you should check Boot properties, listener factories, and per-listener overrides before assuming.

## 5. MANUAL: when the application chooses when to acknowledge

With `AcknowledgeMode.MANUAL`, code receives the `Channel` and `deliveryTag`, then calls `basicAck` or `basicNack`/`basicReject`. This fits when you need to tie ACK to a specific business commit point, custom retry control, or intentionally designed asynchronous processing.

```java
import java.io.IOException;
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualOrderConsumer {

    @RabbitListener(
            queues = "orders.notifications",
            containerFactory = "manualAckListenerFactory")
    public void onMessage(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            // Synchronous, idempotent business processing.
            processOrder(message);
            channel.basicAck(tag, false);
        } catch (IllegalArgumentException badPayload) {
            // Permanently invalid message: send to DLX if queue is configured.
            channel.basicReject(tag, false);
        } catch (Exception transientError) {
            // Example: do not immediately requeue; use a designed DLX/retry flow.
            channel.basicNack(tag, false, false);
        }
    }

    private void processOrder(Message message) {
        if (message.getBody().length == 0) {
            throw new IllegalArgumentException("Empty event");
        }
        // Write business state to DB and commit before ACK.
        System.out.println("Handled event");
    }
}
```

Parameter explanation:

- `basicAck(tag, false)`: acknowledges exactly one delivery. With `multiple=true`, ACKs all unacknowledged deliveries up to and including `tag` on the same channel; do not use indiscriminately.
- `basicReject(tag, false)`: rejects a single delivery, **without requeue**.
- `basicNack(tag, false, false)`: NACKs a delivery without requeue; if the broker has a matching DLX, the message can enter the dead-letter flow.
- `basicNack(tag, false, true)`: NACKs and requests **requeue**; avoid tight hot loops on permanent errors.
- `deliveryTag` is valid only on **the channel that received the message**. ACKing on another channel or ACKing the same tag twice causes a protocol error and closes the channel.

This snippet illustrates a **handling policy**, not a universal template for every domain: real systems need to separate transient vs. permanent errors, cap retries, route to DLQ/quarantine, coordinate DB transactions, and alert operations. If the ACK/NACK call fails or the connection drops, the processing state can be uncertain; idempotency remains mandatory.

**Do not run this MANUAL listener and the AUTO listener from section 3 simultaneously on the same queue during testing**, as both will compete for deliveries and make ACK observation confusing.

## 6. Spring Boot configuration for AUTO, MANUAL, and NONE

When using Spring Boot with Spring Rabbit/AMQP 0-9-1, you can choose the ACK mode on the listener container. Example for **SimpleRabbitListenerContainerFactory**:

```yaml
# application.yml: recommended baseline configuration
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:/orders}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 4
        prefetch: 20
        default-requeue-rejected: false
```

Key properties:

| Property | Explanation |
| --- | --- |
| `listener.simple.acknowledge-mode: auto` | Spring container sends ACK/NACK based on processing result |
| `listener.simple.concurrency` | Initial number of consumers |
| `listener.simple.max-concurrency` | Upper consumer scaling bound per container rules |
| `listener.simple.prefetch` | Cap on unacknowledged deliveries granted to a consumer (when using an ACK mode) |
| `listener.simple.default-requeue-rejected: false` | By policy, final errors typically reject without requeue; DLQ requires separate setup |

If using `DirectMessageListenerContainer`, configuration lives under **`spring.rabbitmq.listener.direct.*`**, and concurrency uses `consumers-per-queue` rather than `simple.concurrency`. Always check the actual container type when analyzing unacked counts and ACK behavior.

### 6.1. Defining separate factories to practice all three modes

When testing AUTO, MANUAL, and NONE without rewriting the whole application, you can create explicitly named factories:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AckModeConfiguration {

    private SimpleRabbitListenerContainerFactory base(ConnectionFactory cf) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(cf);
        factory.setPrefetchCount(10);
        factory.setConcurrentConsumers(1);
        return factory;
    }

    @Bean("autoAckListenerFactory")
    public SimpleRabbitListenerContainerFactory autoFactory(
            ConnectionFactory cf) {
        SimpleRabbitListenerContainerFactory f = base(cf);
        f.setAcknowledgeMode(AcknowledgeMode.AUTO);
        f.setDefaultRequeueRejected(false);
        return f;
    }

    @Bean("manualAckListenerFactory")
    public SimpleRabbitListenerContainerFactory manualFactory(
            ConnectionFactory cf) {
        SimpleRabbitListenerContainerFactory f = base(cf);
        f.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        return f;
    }

    @Bean("brokerAutoAckListenerFactory")
    public SimpleRabbitListenerContainerFactory brokerAutoFactory(
            ConnectionFactory cf) {
        SimpleRabbitListenerContainerFactory f = base(cf);
        f.setAcknowledgeMode(AcknowledgeMode.NONE);
        return f;
    }
}
```

Example listener explicitly selecting a factory:

```java
@RabbitListener(
        queues = "orders.notifications",
        containerFactory = "autoAckListenerFactory")
public void onEvent(String orderId) {
    process(orderId);
}
```

These factories are **three alternatives**. In comparison experiments, enable **only one listener on the queue** at a time or create **independent queues**; sharing one queue makes listeners compete so a single delivery will not go to all three.

With `NONE`, setting `prefetch` on the factory does not turn that mode into a delivery-bounded ACK mechanism like AUTO/MANUAL. Monitor real resource usage and queued backlog rather than assuming `prefetch=10` bounds in-flight data identically.

### 6.2. Can you override at the `@RabbitListener` level?

Some Spring AMQP versions allow specifying `ackMode` directly on the annotation, for example:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

@RabbitListener(
        queues = "orders.notifications",
        ackMode = "MANUAL")
public void handleManually(
        org.springframework.amqp.core.Message message,
        com.rabbitmq.client.Channel channel) throws java.io.IOException {
    long tag = message.getMessageProperties().getDeliveryTag();
    channel.basicAck(tag, false);
}
```

This is **an alternative** to factory configuration and should only be used when your Spring AMQP version supports the `ackMode` attribute. It does not create extra queues or switch other listeners to MANUAL. Always verify the active runtime mode of a specific endpoint.

## 7. Why AUTO usually suits critical business flows

Scenario: processing an `order.created` event that updates shipping status.

| Failure point | Spring AUTO (with ACK) | Broker auto-ack / Spring NONE |
| --- | --- | --- |
| JVM dies before listener starts | Broker can redeliver unacked delivery when channel/connection closes | Delivery sent in no-ack mode is not recovered via ACK |
| Listener fails before DB commit | Container can NACK/requeue/DLX per policy | Broker didn't wait for ACK; delivery can be lost from a business standpoint |
| DB commits but ACK hasn't reached broker | May redeliver → idempotency required | No ACK-driven redelivery; yet caller has no guarantee of completion |
| Listener succeeds and ACKs broker | Delivery finishes per ACK semantics | Broker already considered delivery settled at dispatch time |

When every message matters, **AUTO shrinks the window of message loss on consumer crashes**, in exchange for possible duplicate deliveries. **At-least-once** processing does not materialize simply by turning on AUTO: it requires reliable publishing, durable queues as expected, sound error/requeue/DLX handling, event IDs, and idempotency.

NONE typically targets **at-most-once delivery per broker dispatch** within consumer acknowledgement scope; if Java processing fails, there is no unacked-state redelivery. Even then, if a publisher sends duplicates, the application can still observe duplicate messages—delivery-level at-most-once **does not** guarantee the whole system never sees the same logical event twice.

## 8. Retry, DLX, and special exceptions in AUTO

A common misconception is "AUTO = Spring always requeues on error." In truth, AUTO only determines **who sends ACK/NACK**; **whether to requeue** depends on configuration and exception type.

### 8.1. `defaultRequeueRejected` and permanent errors

With a listener container configured with `defaultRequeueRejected=true`, many ordinary errors cause reject and requeue, sending the message back to consumers. If the message is permanently malformed, that cycle repeats endlessly.

Setting `defaultRequeueRejected=false` helps curb infinite requeues, yet without a DLX/quarantine, rejected messages can be dropped. Design the error path first.

Spring provides exceptions that control requeue behavior, for example:

- `AmqpRejectAndDontRequeueException`: requests not requeuing the failed message.
- `ImmediateRequeueAmqpException`: requests immediate requeue according to the container's semantics.

Note that these exceptions belong to **Spring listener mechanics**; the broker does not inspect Java class names. When switching to MANUAL or NONE, interactions with error handlers differ; do not copy identical behavior expectations across modes.

### 8.2. DLX/DLQ only works when topology matches

Diagram:

```mermaid
flowchart LR
    EX["orders.events"] -->|"order.created"| Q["orders.notifications"]
    Q --> L["@RabbitListener AUTO"]
    L -->|"success"| ACK["basic.ack"]
    L -->|"permanent error<br/>reject requeue=false"| DLX["orders.dlx"]
    DLX --> DLQ["orders.notifications.dlq"]
```

For failed messages to actually reach the DLQ, the primary queue must specify a **dead-letter exchange** via policy or queue arguments, the DLX must exist, and the DLQ binding must match the dead-lettered message's routing key.

Example topology in Spring AMQP:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.amqp.core.ExchangeBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderAckTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String MAIN = "orders.notifications";
    public static final String DLX = "orders.dlx";
    public static final String DLQ = "orders.notifications.dlq";

    @Bean public TopicExchange ordersEvents() {
        return ExchangeBuilder.topicExchange(EXCHANGE).durable(true).build();
    }

    @Bean public DirectExchange ordersDlx() {
        return ExchangeBuilder.directExchange(DLX).durable(true).build();
    }

    @Bean public Queue orderNotifications() {
        return QueueBuilder.durable(MAIN)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("order.failed")
                .build();
    }

    @Bean public Queue orderNotificationsDlq() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean public Binding mainBinding(
            Queue orderNotifications, TopicExchange ordersEvents) {
        return BindingBuilder.bind(orderNotifications)
                .to(ordersEvents).with("order.created");
    }

    @Bean public Binding deadLetterBinding(
            Queue orderNotificationsDlq, DirectExchange ordersDlx) {
        return BindingBuilder.bind(orderNotificationsDlq)
                .to(ordersDlx).with("order.failed");
    }
}
```

This example uses DLX/DLQ to **preserve failed data for inspection**. Do not use `defaultRequeueRejected=false` as a shortcut to "discard messages faster" if the business still needs to recover them later. In production RabbitMQ, also consider publish permissions on the DLX, dead-letter reliability, and retention policies appropriate to the queue type/version.

### 8.3. Conversion errors can happen before `@RabbitListener`

If the message body fails to parse or the converter cannot map it to a listener parameter, an exception can occur **before the method is invoked**. In that situation:

- `try/catch` inside the listener method will never catch the error.
- The container's error handler decides ACK/reject/requeue.
- Errors Spring treats as fatal may be rejected without requeue depending on version and handler, even if default requeue is configured differently.

Therefore, **test with schema-invalid messages** and verify logs, the error handler, and the DLQ rather than testing only exceptions thrown from business code.

## 9. AUTO and MANUAL with transactions, batching, or async

### 9.1. ACK and database transactions are not automatically atomic

Suppose a listener runs with Spring `@Transactional` to write to a database:

```java
@RabbitListener(queues = "orders.notifications")
@Transactional
public void onOrder(String orderId) {
    orderRepository.markNotified(orderId);
}
```

**This short snippet has implied dependencies/methods**; the key point is that a Spring database transaction does not merge RabbitMQ ACK with the database into a single distributed transaction.

- DB commit can succeed while ACK fails → the message is redelivered.
- DB rollback can cause the method to throw, letting the container NACK/requeue per policy.
- If using separate AMQP transactions, understand their limits; they are not automatically atomic with DB transactions.
- Build **idempotent** listeners, such as recording processed `eventId` values with a unique constraint or applying state-conditional business updates.

### 9.2. Batching ACK changes when it is sent, not who sends it

SMLC and DMLC offer different mechanisms for tuning ACK frequency depending on version: `batchSize`, `messagesPerAck`, `ackTimeout`, or related container settings.

Under `AcknowledgeMode.AUTO`, the container batching multiple ACKs **does not turn the mode into NONE**. The broker still awaits consumer ACKs, and `messages_unacknowledged` can rise while waiting for the batch condition.

If a consumer dies before sending the batch ACK, unacknowledged deliveries can redeliver; more messages may need reprocessing compared to per-message ACK. Tune batch ACK against throughput/SLA targets and idempotency tolerance.

### 9.3. Async listeners must clearly define who completes the ACK

In certain Spring AMQP versions, a listener can return `CompletableFuture<?>`, `Mono<?>`, or a container-supported asynchronous return type. When using the proper API, the framework can **wait for the async result to complete** before deciding ACK/NACK and adjusting the ACK mode accordingly.

However, **do not assume** that returning any future or using `@Async` behaves identically across containers. Always check your version, how the listener adapter handles async results, error paths, and threads/channels; write a test simulating **the future failing after the original method returned**.

For side-effect-heavy code, the safer approach is usually **synchronous work with AUTO**, or persisting a durable job/outbox record before ACK and letting a separate worker execute it, rather than wiring channels and threads manually and hoping ACKs align.

## 10. Hands-on: observing AUTO, MANUAL, and NONE

### 10.1. Setup

Use a test vhost, such as `/orders`, declare the queues and exchange/bindings as in section 8.2, then publish messages with `RabbitTemplate`:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String orderId) {
        rabbitTemplate.convertAndSend(
                "orders.events",
                "order.created",
                orderId);
    }
}
```

Enable each mode **one at a time**, avoiding running three competing listeners on the same queue when you want clear comparisons. For error tests, attach an event ID to correlate messages and avoid touching real business state.

### 10.2. Test A: slow-processing listener

In AUTO, temporarily pause the listener for 3 seconds:

```java
@RabbitListener(
        queues = "orders.notifications",
        containerFactory = "autoAckListenerFactory")
public void slowHandler(String orderId) throws InterruptedException {
    Thread.sleep(3000L);
    System.out.println("Finished " + orderId);
}
```

Right after delivery while the method is still running, RabbitMQ typically reports the message as **unacked**. Once the method returns and the container sends ACK, unacked drops.

In NONE with the same handler body (selecting `brokerAutoAckListenerFactory` instead of AUTO), the queue **does not wait for ACK**, and `messages_unacknowledged` does not track in-flight deliveries that way. Thus, never rely on `unacked=0` to conclude a NONE listener finished business work.

### 10.3. Test B: listener throwing an exception

```java
@RabbitListener(
        queues = "orders.notifications",
        containerFactory = "autoAckListenerFactory")
public void failedHandler(String orderId) {
    throw new IllegalStateException("Simulated downstream failure");
}
```

Under AUTO with `defaultRequeueRejected=false` and a DLX configured as in section 8.2, the message is generally rejected without requeue after the error handler runs and moves to the DLQ. Under NONE, a Java exception cannot ask the broker to redeliver via consumer ACK because the broker is in no-ack mode.

Note that exact behavior also depends on the error handler, retry advice, and version; **use broker inspection to verify**, rather than relying solely on console stack traces.

### 10.4. Test C: connection loss before ACK

In a test environment, kill the consumer process or drop the connection while the AUTO listener is still processing a message. After the broker detects the closed channel/connection, the unacknowledged delivery can be **requeued and redelivered**. Once a new consumer connects, check:

- `message.getMessageProperties().isRedelivered()` (if inspecting the raw `Message`).
- Whether the event ID was already processed (idempotency).
- `messages_ready` and `messages_unacknowledged` before and after recovery.

Under NONE, if the broker already delivered the message in no-ack mode, disconnecting afterward **does not trigger recovery from an unacked state**.

### 10.5. RabbitMQ CLI commands and metrics

```bash
# Inspect queues in the test vhost
rabbitmqctl list_queues -p /orders \
  name messages_ready messages_unacknowledged consumers

# Inspect channels and unacked counts
rabbitmqctl list_channels \
  connection number consumer_count messages_unacknowledged

# Inspect bindings and dead-letter queue
rabbitmqctl list_bindings -p /orders \
  source_name destination_name routing_key
```

The RabbitMQ Management UI also displays deliveries, acks, redeliveries, queue ready/unacked counts, and consumer modes. Numbers change rapidly while consumers are active; in exercises, log by event ID and take snapshots near the moment messages are published.

## 11. Common misconceptions

| False claim | Why it is wrong | Correct understanding |
| --- | --- | --- |
| "Spring AUTO is broker auto-ack." | The word AUTO operates at two different layers | Spring AUTO **sends ACK after processing**; broker auto-ack corresponds to Spring NONE |
| "AUTO guarantees zero loss and exactly-once." | ACKs can be lost, publishers can send duplicates | AUTO enables recovery via redelivery; idempotency is still required |
| "NONE is faster, so use it for every queue." | Skipping ACK risks losing work and buffering in the client | Only use for droppable data, after load testing |
| "If the method returns, `@Async` tasks inside must be done." | The method can return as soon as the task is submitted to an executor | ACK upon actual completion or persist a durable job before ACK |
| "`defaultRequeueRejected=false` automatically creates a DLQ." | It is only a no-requeue reject policy | You must configure DLX, queue, binding, and permissions |
| "ACKing a delivery means the database committed too." | The two systems have separate transaction boundaries | Commit DB before ACK and enforce idempotency |
| "`unacked=0` means all processing is finished." | NONE has no unacked deliveries in that sense | Check mode, job state, and business metrics |
| "MANUAL just needs ACK called on any channel." | Delivery tags are scoped to a channel | ACK the exact tag on the exact channel; avoid double ACKs |
| "Publisher confirm ACK means the consumer ACKed." | They are two separate acknowledgement flows | Monitor publisher confirms and consumer ACKs independently |
| "Parse errors in a listener will always be caught in the method." | Errors can happen before dispatch | Inspect the message converter and container error handler |

## 12. Which mode should you pick for your use case?

Use these questions to decide:

1. **Are messages critical and must they be processed after a consumer crash?** Prefer **AUTO**; consider MANUAL only when a custom ACK boundary is required.
2. **Is it best-effort display/processing where losing a delivery on client death is acceptable?** **NONE** may fit.
3. **Must the application acknowledge after a specific processing/commit step that the container cannot cover?** Use **MANUAL** with carefully controlled ACK/NACK code.
4. **Does the consumer run asynchronous work?** Define **completion and ACK** explicitly; never return early and assume redelivery if the background task fails.
5. **Where do permanent errors go?** Design DLX/DLQ/quarantine and bounded retry/backoff before production.
6. **Does business logic require processing an event effectively once?** Use a stable event ID, idempotency, unique constraints, or a transactional outbox; do not rely on the ACK mode name.

### Implementation checklist

- [ ] Verify the listener container type and effective `AcknowledgeMode` of each `@RabbitListener`.
- [ ] Distinguish Spring `AUTO`, `MANUAL`, `NONE` from AMQP `autoAck=true`/no-ack.
- [ ] For AUTO, understand when Spring ACKs, error handlers, default requeue, and retry advice.
- [ ] For MANUAL, ACK/NACK the right `deliveryTag` on the right `Channel`; test errors before and after commit.
- [ ] For NONE, choose it only when the business **tolerates losing deliveries**, without assuming durable queues prevent loss.
- [ ] Configure queues/exchanges/bindings and DLX/DLQ in the right virtual host with proper RabbitMQ permissions.
- [ ] Inspect prefetch, consumer concurrency, `messages_ready`, `messages_unacknowledged`, and redeliveries.
- [ ] Avoid `void` listeners offloading side effects and ACKing before completion.
- [ ] Test listener exceptions, conversion failures, connection drops before ACK, and broker reconnects.
- [ ] Distinguish publisher confirms/returns from consumer ACKs and business transaction outcomes.
- [ ] Use event IDs/idempotency to guard against duplicate processing after redelivery or publisher retries.
- [ ] Monitor DLQ depth, retry rate, ACK rate, latency, and business state after deployment.

**Key takeaway:** **Spring's `AcknowledgeMode.AUTO`** means *the container sends ACK after the listener succeeds and decides reject/NACK on failure*. **Broker auto-ack** means *RabbitMQ never waits for a consumer ACK from the moment of delivery*, corresponding to **`AcknowledgeMode.NONE`** in Spring. Confusing the two can cause message loss on consumer crashes or give a false sense of retry/DLQ protection when the broker already marked the delivery complete. Building reliable asynchronous processing requires the right ACK mode, exchange–queue–binding topology, publisher confirms, retry/dead-lettering, idempotency, and observability.

### References

- [Spring AMQP — Listener Acknowledge Mode](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Handling Listener Exceptions](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html)
- [Spring AMQP API — AcknowledgeMode](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/core/AcknowledgeMode.html)
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers)
