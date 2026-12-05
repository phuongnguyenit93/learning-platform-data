# Distinguishing Reconnect, Resend, and Reprocess of Messages in Spring AMQP

In an application using **RabbitMQ with Spring AMQP**, the word *retry* can refer to three different actions:

1. **Reconnect**: restoring the TCP/AMQP connection and consumers/channels after a broker or network failure.
2. **Resend / republish**: the publisher re-emits **an event** because the previous send failed or its outcome is uncertain.
3. **Reprocess / reconsume**: the consumer re-executes business logic for a message because the previous processing attempt did not complete successfully.

All three can occur during a single incident, yet they **do not have the same effect**. Reconnecting by itself does not republish an unsent event; resending can create duplicate messages; reprocessing can repeat side effects such as recording an invoice, sending an email, or updating a balance.

This lesson belongs to the **Message Retries** chapter. From `RabbitTemplate`, `@RabbitListener`, and exchange–queue–binding topology to publisher confirms, consumer acknowledgements, dead-lettering, and transactions, you will learn how to **identify the exact layer that failed**, choose the appropriate retry mechanism, bound the number of attempts, and ensure observability.

After this lesson, you will be able to:

- Distinguish reconnect, resend, and reprocess by **failure context, actor, and termination condition**.
- Understand when a publish or processing outcome is **UNKNOWN**, where success or failure cannot be inferred from a timeout alone.
- Configure publisher-side and listener-side retry/backoff in a controlled way.
- Distinguish **local retry**, **broker redelivery**, and **republishing via a retry queue**.
- Use stable event IDs, publisher confirms/returns, consumer ACKs, idempotency, and DLQs in a reliable asynchronous processing architecture.

## 1. Where Do the Three Retry Loops Sit?

```mermaid
flowchart LR
    P["Publisher<br/>RabbitTemplate"] --> C["Connection / channel"]
    C -->|"basic.publish"| EX["Exchange"]
    EX -->|"matching binding"| Q["Queue"]
    Q -->|"basic.deliver"| L["Consumer<br/>@RabbitListener"]
    L --> DB["Database / external API"]
    C -. "1. Reconnect: reopen<br/>connection/channel" .-> C
    P -. "2. Resend: republish event<br/>with the same event ID" .-> EX
    L -. "3. Reprocess: rerun<br/>handler / redelivery" .-> L
```

The three retry loops differ in what triggers them:

| Aspect | Reconnect | Resend / republish | Reprocess / reconsume |
| --- | --- | --- | --- |
| **Who performs it?** | Connection factory, client, listener container | Publisher or outbox worker | Consumer, retry interceptor, or broker via redelivery |
| **Trigger** | Connection/channel lost, broker unavailable | Publish error, NACK, return, timeout/unknown confirm | Handler error, NACK/requeue, retry advice, DLX/retry queue |
| **Unit being retried** | **Transport/resource**: connection and consumer registration | **Published message**: a new publish attempt | **Business processing** of a delivery or message |
| **Which ACK/confirm is needed?** | Does not confirm a message merely because it reconnected | Publisher confirm/return for **each publish attempt** | Consumer ACK/NACK after processing |
| **Primary risk** | Connection recovers while work has not been published/ACKed | Event published multiple times | Repeated business side effects |
| **Safeguard** | Recovery/backoff, health, readiness | Outbox, stable ID, error classification, confirms | Bounded retry, idempotency, DLQ, appropriate transactions |

**Conclusion:** “RabbitMQ has automatically reconnected” **does not mean** the previous message was republished; “the publisher has resent” **does not mean** the consumer was asked to rerun the old delivery. All three states must be tracked independently.

### 1.1. Do Not Confuse Them with ACK and Confirm

- **Publisher confirm**: the broker reports the handling result of a single publish on the publish channel.
- **Publisher return**: with `mandatory=true`, the broker returns an unroutable message from a valid exchange under the corresponding conditions.
- **Consumer ACK/NACK**: the consumer/container acknowledges or rejects a **delivery** on the receiving channel.
- **Business outcome**: email sent, DB committed, order created... is not determined solely by an ACK or confirm.

A confirm ACK does not prove the listener ran; a consumer ACK does not prove the publisher did not send duplicates. Whichever layer retries must observe the signals of that layer.

## 2. Reconnect: Restoring Transport, Not Completing Messages Automatically

### 2.1. When Is Reconnect Needed?

Common causes include:

- The broker is not ready yet when the application starts.
- Network loss, DNS changes, TCP resets, or heartbeat timeouts.
- Broker restarts, failover, or the node holding the connection stops.
- TLS handshake, credentials, or virtual host errors.
- The broker closes the channel due to a protocol error, such as publishing to a missing exchange (`404 NOT_FOUND`) or declaring a queue with incompatible arguments (`406 PRECONDITION_FAILED`).

Not every case can be recovered by waiting. **A temporary broker disconnect** can recover on its own; **invalid credentials or a missing exchange** requires fixing configuration or declaring resources first. Reconnecting and repeating a broken request only generates extra load and logs.

### 2.2. Role of CachingConnectionFactory and the Listener Container

Spring AMQP typically manages connections/channels through `CachingConnectionFactory`. `RabbitTemplate` acquires resources when sending; the listener container keeps consumers active and attempts to re-establish them after a connection loss according to the container's policy.

```mermaid
sequenceDiagram
    participant L as @RabbitListener container
    participant CF as CachingConnectionFactory
    participant MQ as RabbitMQ broker
    L->>CF: Request connection/channel, register consumer
    CF->>MQ: AMQP connection + basic.consume
    MQ-->>L: basic.deliver evt-101
    Note over L,MQ: Broker/network disruption before consumer ACK
    MQ--xCF: Connection lost
    L->>CF: Reinitialize after backoff
    CF->>MQ: New connection/channel, basic.consume
    MQ-->>L: May redeliver unACKed delivery
```

Two things at the end of the diagram must be distinguished:

1. The container **re-registering the consumer** is *reconnect/recovery*.
2. The broker possibly **redelivering an unACKed message** is *redelivery/reprocessing*. This is a consequence of the consumer ACK state, not a “resend all messages” effect of opening a connection.

When Spring manages these resources, do not blindly enable multiple overlapping recovery mechanisms from the RabbitMQ Java client and assume they will coordinate safely. Always verify the version, which component owns recovery, and the container's policy.

### 2.3. Reconnect Does Not Know the Outcome of the Previous Publish

Suppose the publisher calls `RabbitTemplate.send(...)`; the TCP connection drops before the app receives the publisher confirm. After reconnecting, the application **cannot infer** whether:

- the broker never received the message;
- the broker received it but did not finish persisting it;
- the broker received and routed it successfully, but the confirm was lost.

This is an **unknown outcome**. If the application republishes, it may create an additional message copy. You need to store the event ID and publish status in a durable store (when required by the business), rather than merely reconnecting and concluding the work is done.

### 2.4. Basic Connection Configuration

Spring Boot example:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:/orders}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    connection-timeout: 5s
    requested-heartbeat: 30s
```

The two timeouts above govern **connecting and detecting dead connections**, not the number of message send attempts. Exact property names and behavior must be verified against the Spring Boot version in use.

Containers also have consumer recovery or startup retry policies when a queue temporarily does not exist. Those are **different** from `spring.rabbitmq.listener.simple.retry.*`, which configures **delivery processing** retries.

### 2.5. Which Errors Does Reconnect Not Solve?

| Error | Why is reconnect insufficient? | How to handle |
| --- | --- | --- |
| Wrong password or missing vhost permissions | Reopening the connection is still rejected | Fix secret/permissions |
| Publishing to a nonexistent exchange | Broker closes the channel with `404` on the invalid publish | Declare the exchange or fix name/vhost |
| Queue declared with conflicting arguments | `PRECONDITION_FAILED` keeps occurring | Migrate or fix topology |
| Malformed JSON in the queue | Connection does not alter the body | Check converter/contract, quarantine |
| Consumer DB timeout | Reconnecting RabbitMQ does not recover the DB | Business retry with backoff |
| Lost publisher confirm | Restoring the connection does not tell whether the old publish arrived | Outbox/tracking, safe retry when needed |

## 3. Resend: Retrying from the Publisher

`RabbitTemplate.convertAndSend(...)` or `send(...)` performs a **publish attempt**. If the publisher decides to retry the same event, it performs a **new publish attempt**. RabbitMQ does not automatically deduplicate simply because two messages share the same `messageId`.

### 3.1. Reasons to Consider Resending

- Unable to acquire a channel/connection before sending.
- Broker unreachable or temporary network error.
- Publisher confirm NACK.
- Publisher confirm timeout or connection shutdown leaving the outcome undetermined.
- The message was **publisher-returned** because the exchange had no binding to a queue, after routing has been fixed.
- Work has not been published yet and sits in an outbox because the worker has not run.

Not all cases should be retried immediately. For example, `404 NOT_FOUND` when sending to a missing exchange, `ACCESS_REFUSED`, or `312 NO_ROUTE` requires fixing topology/permissions; republishing to the same broken address only repeats the error.

### 3.2. Observing Confirms, Returns, and UNKNOWN Outcomes

```mermaid
flowchart TD
    P["Publisher emits eventId=evt-101"] --> SEND["RabbitTemplate.send"]
    SEND --> RESULT{"Publish outcome"}
    RESULT -->|"Confirm ACK, no return"| OK["Record broker acceptance<br/>per publish criteria"]
    RESULT -->|"Return / NO_ROUTE"| ROUTE["Fix binding/routing<br/>before replay"]
    RESULT -->|"NACK"| FAILED["Verify cause,<br/>consider resend"]
    RESULT -->|"Timeout / connection lost"| UNKNOWN["UNKNOWN state:<br/>broker may have received it"]
    RESULT -->|"Channel.close 404"| CONFIG["Topology error:<br/>fix exchange/vhost"]
    UNKNOWN --> OUTBOX["Persist outbox state,<br/>replay with stable ID"]
    FAILED --> OUTBOX
    ROUTE --> OUTBOX
    CONFIG --> OUTBOX
```

**Note the signal ordering:** An unroutable `mandatory` message may be returned via `basic.return` yet still receive a **publisher confirm ACK**, because the broker processed the publish. Conversely, publishing to a nonexistent exchange typically triggers **`channel.close` `404`**, not a normal `basic.return` NO_ROUTE.

When a publisher misses a confirm due to connection loss, retrying cannot guarantee exactly-once delivery; safety requires **tolerating duplicates**.

### 3.3. Example of a Publisher Recording a Stable Event ID

Example of a publisher sending a string event whose `messageId` matches the event ID. Use `CorrelationData` to track the confirm for that specific publish attempt:

```java
import java.nio.charset.StandardCharsets;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public CorrelationData publish(String eventId, String orderId) {
        Message message = MessageBuilder
                .withBody(orderId.getBytes(StandardCharsets.UTF_8))
                .setMessageId(eventId)
                .setContentType(MessageProperties.CONTENT_TYPE_TEXT_PLAIN)
                .setContentEncoding("UTF-8")
                .setDeliveryMode(MessageDeliveryMode.PERSISTENT)
                .setHeader("eventType", "order.created")
                .build();

        CorrelationData correlation = new CorrelationData(eventId);
        rabbitTemplate.send(
                "orders.events",
                "order.created",
                message,
                correlation);

        // Publish requested; does NOT mean confirm has been received.
        return correlation;
    }
}
```

Here `messageId` represents the **logical event**, while each resend is a **publish attempt**. Metrics should distinguish those two IDs. If you need to separate `attemptId` and `eventId`, generate a separate attempt ID in logs/correlation for tracing, but **do not change the event ID** on each retry.

The example only illustrates sending; you must configure correlated publisher confirms, returns, and mandatory properly, and have a component that tracks the results. Do not simply call `publish(...)` and immediately mark the event as successfully published in the database.

### 3.4. Configuring Publisher Confirms/Returns

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

With this configuration, the application can observe the confirm result from `CorrelationData` and returned messages when no route exists. You must **handle** these signals rather than merely enabling the properties.

An example of waiting for a confirm with a bounded timeout in a test flow:

```java
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.connection.CorrelationData;

CorrelationData attempt = publisher.publish("evt-101", "ORD-101");

CorrelationData.Confirm confirm =
        attempt.getFuture().get(5, TimeUnit.SECONDS);

if (!confirm.isAck()) {
    throw new IllegalStateException(
            "Publish not confirmed: " + confirm.getReason());
}

if (attempt.getReturned() != null) {
    throw new IllegalStateException(
            "Unroutable: " + attempt.getReturned().getReplyText());
}
```

This is an **illustrative snippet run inside a test method with appropriate exception handling**, assuming `publisher` is initialized and confirms are enabled. In production, avoid blocking a thread per event under high throughput; use asynchronous callbacks/futures with timeouts and explicit outbox states.

If `get(...)` times out, **do not mark it as a definite failure**. Store an UNKNOWN state; if the business requires continuing, replay with controls and idempotency.

### 3.5. Template-Level Retry Differs from Durable Event Replay

Spring AMQP/Spring Boot can enable **`RabbitTemplate` retry** for transient send-operation failures, for example:

```yaml
spring:
  rabbitmq:
    template:
      retry:
        enabled: true
        max-attempts: 3
        initial-interval: 500ms
        multiplier: 2
        max-interval: 2s
```

This group controls **retrying the template call upon eligible errors**, and does not replace awaiting **asynchronous publisher confirms** or persisting an event in an outbox. A template call that returns normally can still fail to publish later at the channel/confirm level.

**Do not enable blind retries** for messages with side effects when the publish outcome is unclear: a resend attempt can duplicate the event on the broker. Use stable event IDs and consumer idempotency even when confirms are enabled.

### 3.6. Transactional Outbox When Events Must Be Emitted Reliably

If business logic both commits to the database and publishes an event, there is a failure gap:

```text
BEGIN DB TRANSACTION
  INSERT orders ...
COMMIT DB
  -> RabbitMQ temporarily unavailable
  -> event is never published
```

**Transactional outbox** changes this to:

```text
BEGIN DB TRANSACTION
  INSERT orders ...
  INSERT outbox(eventId, payload, status=PENDING)
COMMIT DB

Outbox worker:
  -> publish(eventId, payload)
  -> track publisher confirm/return
  -> mark SENT when criteria are met
  -> if ERROR/UNKNOWN: keep record for reconciliation or retry
```

Outbox solves **not losing the intent to emit an event after DB commit**, but it does not provide exactly-once delivery in RabbitMQ. If it publishes and then loses the confirm, the worker may republish the same event. Consumers must handle **event ID idempotency**.

## 4. Reprocess: Retrying Processing on the Consumer Side

Once RabbitMQ has delivered a message to `@RabbitListener`, “retrying” has two main mechanisms:

1. **Local retry at the listener:** code re-processes **the same delivery** multiple times within one process, typically via Spring Retry advice. During this time, the broker may still treat the delivery as **unacked**.
2. **Broker redelivery or republished message:** the consumer NACKs/requeues, loses the channel before ACK, or routes the message through a retry topology and gets it delivered again. That produces a **new delivery**, possibly to a different consumer.

```mermaid
flowchart TB
    Q["Queue holds event evt-101"] --> DEL["Delivery #1 to listener"]
    DEL --> RUN{"Business handler"}
    RUN -->|"Transient error"| LOCAL["Spring Retry at consumer<br/>retries on same delivery"]
    LOCAL --> RUN
    RUN -->|"Success"| ACK["basic.ack"]
    LOCAL -->|"Attempts exhausted"| REJECT["Reject/NACK"]
    REJECT -->|"requeue=true"| Q
    REJECT -->|"requeue=false with DLX"| DLQ["DLX / DLQ"]
    DEL -->|"Connection dies before ACK"| REC["Broker redelivers after recovery"]
    REC --> Q
```

### 4.1. Local Retry and Broker Redelivery Are Not the Same

| Item | Local retry (Spring Retry) | Broker redelivery |
| --- | --- | --- |
| Who runs it? | Listener container/advice in-process | RabbitMQ delivers a delivery again |
| Moves message out of queue and republishes? | No, only retries the handler per retry policy | New delivery from the broker; not necessarily a newly published message |
| During retries | Delivery typically remains unacked | An old delivery is requeued or channel closed, then broker delivers again |
| Can switch consumers? | Usually stays within the same local processing path | Can be delivered to another consumer |
| Signal | Spring Retry attempt/context | `redelivered` flag and broker delivery metrics |
| Delay control | Interceptor backoff | Requeue normally creates no bounded delay; needs retry topology or another mechanism |
| Risk | Occupies threads/prefetch slots, many attempts | Tight requeue loop, duplicated side effects |

**Requeue does not create backoff by itself.** When an exception repeats and `defaultRequeueRejected=true`, a message can loop very rapidly. Use bounded retries, DLQ/quarantine, or a delayed retry queue.

### 4.2. Spring's AUTO, MANUAL, and NONE

- **`AcknowledgeMode.AUTO`**: when the listener succeeds, Spring sends ACK; on error, the container/error handler decides reject/NACK/requeue per configuration.
- **`AcknowledgeMode.MANUAL`**: the application explicitly acknowledges on the right channel and `deliveryTag`; it must choose a point after business effects are safe.
- **`AcknowledgeMode.NONE`**: corresponds to broker auto-ack/no-ack; deliveries do not wait for consumer ACK. You **cannot** expect a Java exception to make the broker redeliver as unacked.

**Spring's AUTO is not RabbitMQ's `autoAck=true`.** To control reprocessing after a consumer crash, you need AUTO/MANUAL and proper ACK/retry policies.

### 4.3. Configuring Local Retry in Spring Boot

Baseline example for `SimpleRabbitListenerContainerFactory` when the application uses the corresponding Spring Boot properties:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 4
        prefetch: 10
        default-requeue-rejected: false
        retry:
          enabled: true
          max-attempts: 3
          initial-interval: 1s
          multiplier: 2
          max-interval: 4s
```

Meaning:

- `max-attempts: 3` generally includes **the initial processing attempt**, not three additional retries.
- `initial-interval`/`multiplier`/`max-interval` define the backoff.
- During local retries, the consumer still holds resources and the delivery remains unacknowledged.
- If all attempts fail, the recoverer/requeue/reject policy decides the next step.
- `default-requeue-rejected: false` **does not create a DLQ automatically**; the queue must have a DLX and corresponding binding.

**Warning:** This is an illustrative configuration to explain the mechanics. Default retry does not necessarily classify transient vs. permanent errors properly. In production, build a classifier so you **do not retry malformed JSON, incompatible schemas, or permanent domain errors**, and verify that the properties actually apply to the listener factory in use.

If `@RabbitListener` specifies a custom factory you created yourself, Boot properties for the default factory **may not be applied**; configure retry directly on that factory.

### 4.4. Which Errors Should Be Retried?

| Error in listener | Can retry the same payload? | Why? |
| --- | --- | --- |
| Temporary DB connection timeout | Yes, with bounded backoff | Infrastructure may recover |
| HTTP 503 from external service | Yes, if call is idempotent or guarded | Dependency may recover |
| Transient DB deadlock | Possible | Retrying an appropriate transaction may succeed |
| Malformed JSON | Usually no | Bytes do not fix themselves after waiting |
| Unsupported `schemaVersion` | Not until a new consumer is deployed | Incompatible contract |
| Order permanently violates business rules | Usually no | Business logic will keep rejecting it |
| Code bug (`NullPointerException` due to bug) | Do not rely on retry as a primary fix | Software fix is needed |
| Event already processed earlier | No need to repeat side effects | Detect via idempotency, then ACK safely |

### 4.5. Listeners and Idempotency

If a delivery is redelivered after a DB commit but before ACK, the listener may run the business logic a second time. The safe pattern to build is:

```text
eventId = evt-101
BEGIN DB TRANSACTION
  If eventId already exists in processed_events:
      do not repeat side effects
  Otherwise:
      apply business logic
      INSERT processed_events(eventId) with UNIQUE constraint
COMMIT
-> Listener finishes successfully
-> Container sends ACK
```

**Merely doing `SELECT exists` followed by `INSERT` is not enough to prevent races** if two deliveries with the same event ID are processed concurrently. Use a unique constraint and an appropriate transaction or controlled atomic/upsert operation. For emails or APIs outside the DB, you need an idempotency key supported by the target system or a separate outbox mechanism.

## 5. Spring AMQP Example: Bounded Publish, Consume, and Error Handling

This example sets up a topic exchange `orders.events`, queue `orders.processing`, and a dead-letter route. Java uses Java 17+ and Spring AMQP. Business/idempotency repositories are the application's responsibility and are not assumed to be auto-created by the framework.

### 5.1. Topology Declaration

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersMessagingTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String ROUTING_KEY = "order.created";
    public static final String QUEUE = "orders.processing";
    public static final String DLX = "orders.dlx";
    public static final String DLQ = "orders.processing.dlq";

    @Bean
    public Declarables ordersResources() {
        TopicExchange exchange =
                new TopicExchange(EXCHANGE, true, false);
        DirectExchange deadLetterExchange =
                new DirectExchange(DLX, true, false);

        Queue processing = QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("order.failed")
                .build();
        Queue deadLetterQueue = QueueBuilder.durable(DLQ).build();

        Binding mainBinding = BindingBuilder.bind(processing)
                .to(exchange).with(ROUTING_KEY);
        Binding deadLetterBinding = BindingBuilder.bind(deadLetterQueue)
                .to(deadLetterExchange).with("order.failed");

        return new Declarables(
                exchange, deadLetterExchange,
                processing, deadLetterQueue,
                mainBinding, deadLetterBinding);
    }
}
```

**Beans only describe the topology.** You need `RabbitAdmin` or another declaration process running with the right user/vhost to actually create the exchange, queues, and bindings. Setting a DLX without a matching queue/binding can cause rejected non-requeued messages to not land in the DLQ you expect.

In production, prefer considering RabbitMQ policies for DLX settings to reduce the need to alter fixed queue arguments; evaluate queue types and the broker's dead-letter guarantees.

### 5.2. Publisher with a Stable ID

The publisher from section 3 can send to `OrdersMessagingTopology.EXCHANGE` / `ROUTING_KEY`. When replaying, call `publish(eventId, orderId)` again with the **same event ID** rather than generating a new event ID for each retry of the same event.

To illustrate a separate business payload, an event could have a JSON schema like this:

```json
{
  "eventId": "evt-101",
  "orderId": "ORD-101",
  "type": "order.created",
  "schemaVersion": 1
}
```

In a real environment, producer and consumer must agree on `contentType`, converter, and validation. The string publish example in section 3 uses `orderId` as the body; the JSON above is **a different contract example**, and you should not expect a String listener to automatically parse JSON into an order ID without a conversion step.

### 5.3. Listener with Error Classification and Event ID

```java
import java.nio.charset.StandardCharsets;

import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersConsumer {
    private final OrdersDomainService domain;

    public OrdersConsumer(OrdersDomainService domain) {
        this.domain = domain;
    }

    @RabbitListener(queues = OrdersMessagingTopology.QUEUE)
    public void process(Message message) {
        String eventId = message.getMessageProperties().getMessageId();
        String orderId = new String(
                message.getBody(), StandardCharsets.UTF_8);

        if (eventId == null || eventId.isBlank()
                || orderId.isBlank()) {
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid order event contract");
        }

        // Domain service must enforce idempotency using transactions
        // and proper data constraints, not merely an in-memory check.
        domain.processIdempotently(eventId, orderId);
        // AUTO: Spring container ACKs when the listener completes normally.
    }
}

// Contract to be implemented by a business service bean.
interface OrdersDomainService {
    void processIdempotently(String eventId, String orderId);
}
```

In a real application:

- If the DB/service is temporarily down, the domain service throws an exception for the retry policy to evaluate.
- If the message was already processed for that event ID, the domain service skips side effects and returns normally so the listener ACKs.
- If the contract is permanently invalid, the application rejects without requeuing.
- Even so, **a generic retry advice might still retry permanent errors** before recovering; use an appropriate classifier/configuration if you want to skip them immediately.
- The illustrative code only runs when you provide a bean implementing `OrdersDomainService`; do not treat a mock interface as a real implementation.

### 5.4. Classifying Errors with an Explicit Policy

A business-level classifier should separate:

```text
TransientInfrastructureException
  -> local retry: 3 attempts, 500 ms -> 1 s -> 2 s
  -> if still failing: delayed retry queue or DLQ + alert

InvalidEventException / unsupported schema
  -> no local retry
  -> reject without requeue
  -> DLQ / quarantine (if topology supports it)

AlreadyProcessedEvent
  -> do not re-run side effects
  -> complete listener, ACK
```

What matters is not how “clean” the exception class name looks, but **whether the failure category can recover on its own**. A Java exception can wrap multiple causes; the system should classify based on the real root cause, with bounds and metrics.

## 6. Retry Queue, Dead-Letter, and Delayed Reprocessing

Local retry works well for very brief failures; however, waiting minutes for a DB to recover while holding a consumer thread and an unacked delivery can cause bottlenecks. One option is moving the message to a **retry queue with TTL/DLX**, then routing it back to the processing queue.

```mermaid
flowchart LR
    MAIN["orders.processing"] -->|"processing failed<br/>after local retries"| RETRY["orders.retry.30s<br/>per-queue TTL"]
    RETRY -->|"TTL expired + DLX"| MAIN
    MAIN -->|"max attempts exceeded<br/>or permanent error"| DLQ["orders.processing.dlq"]
```

### 6.1. Key Characteristics

- A retry queue is a **topology and message-forwarding mechanism**; it is not created automatically when you enable `spring.rabbitmq.listener.simple.retry.enabled`.
- TTL is how long the message waits in the queue; DLX/routing brings the message back to the processing queue when configured properly.
- Set a **maximum attempt limit** and a final DLQ path. An unbounded DLX → retry → DLX loop can keep the broker busy continuously.
- If using multiple delay tiers (e.g., 5s, 30s, 2m), define a strategy for selecting the queue after each failure.
- Per-message TTL can suffer from **head-of-line blocking** in certain queue configurations. Use separate retry queues per delay tier or a supported delay solution, verified against your queue type and version.
- The `x-death` header added by the broker in dead-letter flows is useful for observability, but should not be relied on exclusively as an **immutable source of truth for attempt count** across all republishes/migrations.

### 6.2. Retry Queues and ACK Must Work Together

When a consumer decides to **explicitly publish a copy to a retry queue** and then ACK the original, a data-loss window exists:

```text
Consume from orders.processing
  -> Publish to orders.retry
  -> ACK original message

If publishing the retry fails yet the original is still ACKed:
  -> the message can be lost from both queues.
```

To build retries by **republishing from the consumer**, track publisher confirms/returns or use an appropriate reliable delivery mechanism before ACKing the original; still account for unknown publish outcomes possibly creating duplicates. Another straightforward option is letting the broker dead-letter via DLX/TTL topology, while recognizing that **dead-letter guarantees differ by RabbitMQ queue type and configuration**.

Do not mix `basicNack(requeue=true)` with a delay mechanism expecting RabbitMQ to wait 30 seconds on its own; requeued messages can often be redelivered very quickly.

### 6.3. Using a DLQ for Its Proper Role

A DLQ helps:

- isolate messages that cannot be processed right now;
- preserve payload/metadata for root-cause analysis;
- alert on rising error rates;
- enable replay workflows with approval, versioning, and idempotency.

A DLQ **does not automatically heal** messages. When replaying from a DLQ back to the main queue, it is usually **a new publish of an equivalent message**, semantically distinct from broker redelivery after a channel disconnect. Preserve the event ID, trace history, and mark it as a replay.

## 7. System-Wide Retry Strategy Without Unintended Attempt Multiplication

A pipeline may simultaneously apply:

- 3 `RabbitTemplate` attempts on send errors.
- 3 local retries inside the listener.
- 2 broker redeliveries from the queue.
- 1 operational replay from the DLQ.

When these layers nest, **business effects can execute far more times than expected**. If three publish attempts are all accepted by the broker while the producer thinks some failed, multiple event copies can exist; each copy is then retried by the consumer.

Theoretical example: up to 3 message copies in the queue × 3 local processing attempts each × 2 broker deliveries each = **18 handler invocations** for the same logical event under a bad chain of conditions. This is not a Spring default, but illustrates how multi-layer retries can **multiply side effects**.

### 7.1. Defining a Retry Budget

Every flow should have bounds:

| Layer | Design questions | Observed metrics |
| --- | --- | --- |
| Reconnect | How soon to report unhealthy? When to pause publishing? | Connection/channel failures, recovery duration |
| Publisher resend | Max attempts, backoff, how to handle UNKNOWN? | Publish attempts, confirm timeout/NACK/return, outbox age |
| Consumer local retry | Which transient errors to retry, how long to hold delivery unacked? | Retry count, handler latency, unacked |
| Broker delayed retry | Delay tiers, total attempts, and TTL/queue topology? | Retry queue depth, x-death/attempt tracking |
| DLQ replay | Who approves, fix data or code before replaying? | Replay count, DLQ age, duplicate count |

Respect the end-to-end SLA: an API that must respond in 300 ms should not block for 30 seconds retrying AMQP. For long-running workflows, return a job ID or write to an outbox instead of holding a request thread waiting on the broker.

### 7.2. Exponential Backoff and Jitter

A common backoff formula:

\[
d_n = \min(d_{\max}, d_0 \cdot m^{\,n-1})
\]

Where `d_0` is the initial interval, `m` is the multiplier, and `d_max` is the cap. For example, `d_0 = 500ms`, `m = 2`, `d_max = 4s`:

| Wait between attempts | Delay |
| --- | --- |
| After attempt 1 | 500 ms |
| After attempt 2 | 1 s |
| After attempt 3 | 2 s |
| After attempt 4 | 4 s |
| Subsequent waits | Up to 4 s |

Adding **jitter** prevents hundreds of instances from retrying in lockstep as soon as the broker or downstream service recovers. Spring AMQP/Retry offer various ways to configure backoff depending on the version; verify the actual policy rather than assuming every Spring Boot property provides jitter out of the box.

**Never retry indefinitely.** Once the retry budget is exhausted, persist the work or move it to a DLQ/quarantine with alerts and a clear recovery procedure.

## 8. Testing the Three Retry Loops in Isolation

Use a test RabbitMQ environment/vhost, such as `/orders`. Do not reproduce failures by shutting down a production broker or deleting queues holding live data.

### 8.1. Scenario Matrix

| Scenario | Test action | Expected observation |
| --- | --- | --- |
| **Reconnect after broker restart** | Restart test broker while consumer is running | Connection/channel recover, consumer re-registers; unACKed deliveries may redeliver |
| **Wrong password** | Configure invalid credentials | Does not self-heal via retries; reports configuration failure |
| **Missing exchange** | Publish to a nonexistent exchange name | `channel.close(404 NOT_FOUND)`; not confused with NO_ROUTE |
| **Publisher confirm timeout** | Drop connection during publish or simulate timeout | UNKNOWN outcome; outbox retains event ID, duplicate-safe replay possible |
| **Publisher return** | Valid exchange but routing key matches no binding, `mandatory=true` | Return/NO_ROUTE, possibly alongside confirm ACK |
| **Consumer transient error** | Simulate DB timeout for the first 2 attempts | Local retry with backoff then succeeds |
| **Consumer permanent error** | Malformed schema body or missing event ID | No tight retry loop; rejected/DLQ if configured |
| **Tight requeue loop** | Enable requeue for a handler that always throws | Rapid delivery loop; demonstrates why limits/delay are needed |
| **Crash before ACK** | Stop consumer after side effect before ACK | Redelivery; idempotency prevents duplicate effects |
| **Delayed retry** | Route message through a 30s retry queue | Message returns after delay; goes to DLQ once limit is exceeded |
| **Manual DLQ replay** | Replay event after fixing the bug | Tracked as a new publish attempt; event ID stays stable |

### 8.2. Observing RabbitMQ

With broker admin permissions:

```bash
rabbitmqctl list_exchanges -p /orders name type durable
rabbitmqctl list_bindings -p /orders source_name destination_name routing_key

rabbitmqctl list_queues -p /orders \
  name messages_ready messages_unacknowledged consumers

rabbitmqctl list_connections name user vhost state channels
rabbitmqctl list_channels connection number consumer_count messages_unacknowledged
```

Inspect Spring application logs and the RabbitMQ Management UI to distinguish:

- **Reconnection**: new connection/channel, listener re-registration.
- **Resend**: a new `basic.publish`; two messages with the same `messageId` may appear.
- **Local retry**: multiple business handler invocations without a new publish and not necessarily a new broker delivery.
- **Redelivery**: a new delivery with the `redelivered` flag when applicable; do not treat this flag as absolute proof that the event was never processed.
- **Dead-letter/replay**: message moved to another queue or newly published; record the path and attempt count.

### 8.3. Event ID and Correlation ID for Tracing

A useful set of fields in logs/metrics:

```text
eventId        = evt-101              # same logical event
publishAttempt = 2                    # publisher's second send attempt
correlationId  = evt-101-attempt-2    # maps confirm for this send attempt
queue          = orders.processing
deliveryTag    = 37                   # meaningful only on the current channel
redelivered    = true                 # broker signal about delivery
handlerAttempt = 3                    # local retry attempt in-process
errorCategory  = TRANSIENT_DB
```

Do not bind a `deliveryTag` to an event ID as a system-wide identifier: tags are reused per channel lifecycle. Conversely, one event ID can appear across **multiple publishes** and multiple deliveries; that is the foundation for idempotency.

## 9. Misconceptions That Cause Data Loss or Duplicate Side Effects

| False claim | Why it is wrong | Correct understanding |
| --- | --- | --- |
| “Reconnect automatically resends unconfirmed messages.” | Reconnect only restores transport | Publisher/outbox must actively track and resend |
| “`convertAndSend` not throwing means it entered the queue.” | Publish/confirm is async; routing can fail | Handle confirms, returns, mandatory, and channel shutdowns |
| “Confirm timeout means the broker definitely never received it.” | The confirm could be lost after broker acceptance | Mark UNKNOWN, replay with a stable ID |
| “RabbitMQ deduplicates by `messageId` automatically.” | `messageId` is just metadata | Consumers must implement idempotency |
| “Spring AUTO is broker auto-ack.” | Spring AUTO sends ACK after processing | Broker no-ack corresponds to Spring NONE |
| “Listener retry is a new publish.” | Local retry re-invokes handler on current delivery | Distinguish local retry from broker redelivery |
| “NACK requeue waits a few seconds.” | Requeue can redeliver almost immediately | Use local backoff or a delayed retry queue |
| “DLX/DLQ exists automatically when retry is enabled.” | The broker needs topology and policies | Declare DLX/DLQ/bindings explicitly |
| “Throwing an exception guarantees no message loss.” | Error handlers may reject without requeue; NONE does not await ACK | Check ACK mode, retry, DLX, and test empirically |
| “Nothing can go wrong after DB commit before ACK.” | The delivery may be redelivered | Use idempotent commits and stable event IDs |
| “Multi-layer retries always improve reliability.” | Can multiply attempts, blow SLAs, overload systems | Set retry budgets, classifiers, metrics |
| “Replaying from DLQ is a broker redelivery of the same delivery.” | Usually a new publish with new routing | Track replay separately, preserve event ID |

## 10. Design Checklist for the Three Retry Loops

- [ ] Distinguish the goal: are you recovering **connection**, **publish**, or **business processing**?
- [ ] Identify error categories: transient, permanent, topology/permission, or UNKNOWN outcome.
- [ ] Do not endlessly retry bad credentials, missing exchanges, invalid schemas, or permanent business rule errors.
- [ ] Cross-check `ConnectionFactory`, listener container recovery, and Spring Boot retry properties; avoid unclear overlapping mechanisms.
- [ ] Enable/consume publisher confirms and returns when needed; do not mark SENT just because `send()` returned.
- [ ] For UNKNOWN publishes, preserve the event ID and outbox/state record for reconciliation.
- [ ] Prevent duplicate business effects using consumer idempotency/unique constraints or business keys.
- [ ] Choose bounded listener local retry with backoff, only for recoverable errors.
- [ ] Distinguish local retry, broker requeue/redelivery, and republishing via a retry queue.
- [ ] Do not abuse `basicNack(requeue=true)` for permanent errors.
- [ ] For retry queues, configure TTL/DLX and a final DLQ path with bounded attempts.
- [ ] When republishing from a consumer, do not ACK the original before having sufficient assurance of the new publish.
- [ ] Distinguish Spring `AcknowledgeMode.AUTO` from broker auto-ack/`NONE`.
- [ ] Set an overall retry budget, jitter where appropriate, concurrency, and SLA; avoid retry storms.
- [ ] Observe event ID, publish attempt, handler attempt, confirm, return, ready/unacked, redelivery, and DLQ.
- [ ] Test connection loss before confirm, consumer crash before ACK, malformed messages, and DLQ replay.

**Remember:** **Reconnect** repairs the transport; **resend** emits another publish attempt; **reprocess** re-executes business logic. The three mechanisms can occur in sequence, yet they **do not guarantee one another**. Reliable asynchronous processing with Spring AMQP requires proper exchange–queue–binding topology, publisher confirms/returns, consumer ACK/NACK, bounded retry/backoff, dead-lettering, stable event IDs, idempotency, and durable state when outcomes are uncertain.

### References

- [Spring AMQP — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html)
- [Spring AMQP — RabbitTemplate Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html#publisher-confirms-returns)
- [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring Boot — RabbitMQ and AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Time-to-Live](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — Connections](https://www.rabbitmq.com/docs/connections)
