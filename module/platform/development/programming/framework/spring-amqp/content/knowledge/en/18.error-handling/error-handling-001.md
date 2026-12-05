# Connection Errors, Message Conversion Errors, and Business Errors in Spring AMQP

A system using **RabbitMQ and Spring AMQP** can encounter errors at different points: the application cannot connect to the broker, a message arrives at a queue but cannot be decoded, or `@RabbitListener` receives a valid payload and then fails when writing to the database. All three cases may appear in the logs as exceptions, yet **the same retry strategy should not be applied to them**.

For example, an order-processing service receives an `order.created` event:

- RabbitMQ is temporarily unreachable → **connection/infrastructure** error; requires detecting and recovering the connection while avoiding losing unconfirmed publish state.
- The producer sends a non-JSON body, while the consumer only accepts JSON → **conversion/data contract** error; infinite retries will not fix malformed bytes.
- The JSON is valid, but the consumer's database is overloaded → **transient business or dependency** error; can be retried with backoff and limits.
- The JSON is valid, but the order has already been canceled or violates business rules → **permanent business** error; requires deciding whether to reject, send to a DLQ, or record a rejection result.

This lesson belongs to the **Error Handling** chapter, within the scope of Spring AMQP: `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, delivery acknowledgements, retries, dead-lettering, transactions, and observability. The goal is not merely catching exceptions, but **determining where the message is, who is responsible for handling it next, and what signal is sufficient to record success**.

After this lesson, you will be able to classify error groups by layer, identify errors occurring before or after listener invocation, configure safe ACK/NACK and retries, build a DLQ for poison messages, and verify behavior with logs, metrics, and intentional fault tests.

## 1. Placing Errors in the Pipeline

```mermaid
flowchart LR
    P["Publisher application<br/>RabbitTemplate"] --> CF["ConnectionFactory<br/>channel"]
    CF -->|"basic.publish"| EX["Exchange"]
    EX -->|"routing key + binding"| Q["Queue"]
    Q --> CON["Listener container<br/>@RabbitListener"]
    CON --> CV["MessageConverter<br/>deserialize"]
    CV --> BIZ["Business handler<br/>DB, HTTP, transaction"]
    EX -. "publisher confirm/return" .-> P
    CON -. "consumer ACK/NACK" .-> Q
```

In practice, the converter on the receiving side is invoked by the listener adapter/container before the method receives the DTO, and connections/channels also exist on the consumer side. The diagram orders the steps by primary responsibility rather than describing every internal framework class.

| Error Group | Step Where It Occurs | Examples | Should You Retry As-Is? |
| --- | --- | --- | --- |
| **Connection/infrastructure** | Opening TCP/TLS, authentication, AMQP channel, publish/consume | Broker disconnected, network timeout, connection closed | Possibly after checking conditions, with backoff |
| **Topology/permissions** | Declare/publish/bind/consume | Exchange does not exist, wrong vhost, `ACCESS_REFUSED` | Do not hot-retry before fixing configuration |
| **Message conversion** | Encoding payload on send; decoding before listener | Malformed JSON, wrong `contentType`, incompatible DTO | Usually **no**, if the fixed payload is already invalid |
| **Validation/contract** | Validating data after decoding | Missing `orderId`, unsupported version | Usually no; fix the source or quarantine invalid data |
| **Transient business** | Executing listener | DB timeout, HTTP 503, lock contention | Usually yes, with backoff and limits |
| **Permanent business** | Executing listener | Invalid order, disallowed business rule | Do not retry the same data infinitely |
| **Unknown outcome** | Connection lost between publish and confirm/ACK | Broker received it, but ACK/confirm never reached caller | Requires tracing and idempotency, not guessing |

**A Java exception alone does not tell you whether the broker received the message.** To understand accurately, you need to identify the **error stage**, **vhost/queue**, **exchange/routing key**, **event ID**, and **acknowledgement state**.

## 2. Connection Errors: Failures Before, During, and After Message Delivery

RabbitMQ uses connections and channels per AMQP 0-9-1. Spring AMQP typically manages them via `CachingConnectionFactory`; `RabbitTemplate` and listener containers borrow or maintain resources as needed.

### 2.1. Typical Causes

| Scenario | Common Symptoms | What to Check |
| --- | --- | --- |
| Broker not running, wrong host/port | Connection failure, timeout, connection refused | DNS, TCP 5672/5671, service, firewall |
| Wrong TLS or credentials | Handshake error, authentication failure, connection shutdown | Truststore, hostname, user/password, TLS policy |
| Wrong/missing virtual host | Connection to vhost fails or publish cannot find resources | `virtual-host` configuration, user permissions |
| Unstable network | Connection closes/reopens, heartbeat timeout | Network path, broker logs, heartbeat, timeouts |
| Broker restart/failover | Listener reconnects, channels/consumers are recreated | Recovery, topology, queue availability |
| Channel closed by broker | `404 NOT_FOUND`, `403 ACCESS_REFUSED`, `406 PRECONDITION_FAILED` depending on operation | Exchange/queue, permissions, equivalent declarations |
| Broker reports resource shortage | Connection blocked, slow publish | Memory/disk alarms, queue backlog |
| Client resource exhaustion | Waiting for channel/connection, checkout timeout | Channel cache, concurrency, executor, connection count |

For example, `NOT_FOUND - no exchange ...` when publishing to a non-existent exchange usually **closes the channel**, not necessarily the entire connection. This is a topology/protocol error, **not** a returned message due to an unmatched routing key.

A `PRECONDITION_FAILED` error when declaring a queue with the same name but different durability/arguments can also close the channel; retrying the same declaration will not change the outcome without resolving the topology conflict.

### 2.2. Connection Retry Differs from Publish Retry

Suppose a client sends event `evt-1001`:

```mermaid
sequenceDiagram
    participant A as Publisher
    participant C as AMQP channel
    participant B as RabbitMQ broker
    A->>C: basic.publish(evt-1001)
    C->>B: Publish frames
    B-->>C: Broker processes publish
    Note over A,B: Connection lost before confirm reaches application
    C--xA: Connection/channel shutdown
    A->>A: Publish outcome undetermined
    Note over A,B: Resending may create duplicate events if the previous attempt was received
```

When the connection recovers, **do not assume** the previous publish definitely failed. Publisher confirms/returns help track outcomes; if the response is lost, the case may be **UNKNOWN**. To replay safely, you need:

- Assign a **stable event ID** to each business event.
- For DB transactions that produce events, consider a **transactional outbox** to retain unconfirmed records.
- Only delete/mark outbox records complete upon a confirmed publish outcome (e.g., confirm ACK and no return when routing is mandatory).
- Design **consumer idempotency** because publish retries can produce duplicates.
- Use retries with backoff, limits, and alerts; avoid infinite loops when the broker is unavailable.

**Publisher confirm** is feedback for a publish attempt; **consumer ACK** confirms a delivery after processing. They do not replace each other, nor do they form an atomic transaction with the database.

### 2.3. Listener Recovery on Connection Loss

Spring AMQP's listener container has mechanisms to re-establish consumers when a connection/channel drops under recovery conditions. However:

1. When a connection drops, **unacked** deliveries may be redelivered by the broker after detecting the closed channel.
2. The listener may have already committed side effects in the DB before the ACK was lost.
3. Container recovery does not automatically deduplicate events.
4. Re-declaring exchanges/queues/bindings depends on `RabbitAdmin` configuration or provisioning workflows.
5. Missing queues, incorrect permissions, or conflicting declarations can prevent the listener from starting or recovering as expected.

`missingQueuesFatal`, recovery/backoff strategies, and handling missing queues are settings distinct from retrying **a single message with a business error**. Do not use them to "fix" a malformed JSON message.

### 2.4. Timeout Does Not Have a Single Meaning

| Timeout | Interpretation |
| --- | --- |
| TCP connection timeout | Failed to establish a connection to RabbitMQ within the limit |
| Heartbeat / socket read failure | Detected that the connection failed or peer is unresponsive |
| `channelCheckoutTimeout` | Waiting for a channel/connection from `CachingConnectionFactory` when limits are enabled |
| Publisher confirm wait timeout | Did not receive publish confirmation within the tracking deadline |
| `RabbitTemplate.replyTimeout` | Did not receive a reply for a request–reply/RPC call |
| Listener retry backoff | Waiting between message processing attempts, not a network timeout |

When investigating, record the **exception type, root cause, timestamp, and running API**, rather than lumping everything together as "RabbitMQ timeout".

## 3. Message Conversion Errors: Data Rejected Before Business Logic

Spring AMQP exchanges bodies as `byte[]` alongside properties such as `contentType`, `contentEncoding`, message ID, and headers. `MessageConverter` determines how Java objects and messages are converted between one another.

### 3.1. Can Occur at Publisher or Consumer

**Publisher:**

```java
// The converter configured on RabbitTemplate turns the payload into a Message.
rabbitTemplate.convertAndSend("orders.events", "order.created", event);
```

An encoding error can occur **before publishing** if the object is not supported by the converter, cannot be serialized, or has an invalid format. Distinguish this from a broker error.

**Consumer:**

```java
@RabbitListener(queues = "orders.created")
public void handle(OrderCreatedEvent event) {
    // Method is only called once the adapter/converter has mapped the payload.
}
```

If the incoming body is not valid JSON, has the wrong `contentType`, or has mismatched type metadata, conversion can fail **before the `handle` method is invoked**. In that case:

- A `try/catch` **inside** `handle` cannot catch exceptions thrown before the method call.
- The error surfaces in the listener adapter/container or `MessageConverter`.
- Handling policy depends on the error handler, retry advice, Spring AMQP version, and ACK state.
- The message can become a **poison message**: every redelivery fails the exact same way.

### 3.2. Common Conversion Errors

| Error | Cause | Recommended Action |
| --- | --- | --- |
| Malformed JSON body | Corrupted bytes or producer sent wrong format | Reject/quarantine, fix producer |
| Wrong `contentType` | Sending JSON while declaring text or Java serialization | Align converter and contract |
| Incompatible class/DTO | Renamed fields, changed structure, or schema version | Versioning/migration, compatibility support |
| Untrusted type header | Sender controls invalid type mapping | Restrict trusted types; use explicit DTOs |
| Unsafe Java native deserialization | Untrusted serialized object data | Avoid Java serialization; use allowlist/filter if legacy is unavoidable |
| Payload too large | Deep JSON, huge arrays, body exceeding limit | Enforce size/depth limits before and during parsing |
| Incorrect encoding | UTF-8 bytes read with a different encoding by consumer | Fix encoding contract |
| Gzipped message not decompressed | Converter parses GZIP bytes as JSON | Perform controlled decompression before conversion |

**Do not blindly add every class to the trusted list** just to get past deserialization errors. Doing so can expand object instantiation privileges from untrusted data. For new contracts, prefer controlled JSON/schemas and explicit DTOs.

### 3.3. Which Errors Does the Default Error Handler Handle?

In commonly used Spring AMQP versions, the listener container uses `ConditionalRejectingErrorHandler` as its default error handler. This handler classifies certain **fatal** errors, such as conversion/invalid listener argument errors, to reject without requeuing in order to avoid infinitely reprocessing an unreadable payload.

However, **do not assume every parse error automatically goes to a DLQ**:

- Which errors are treated as fatal varies by exception chain and version.
- Retry advice may intercept before the error handler makes the final decision.
- `defaultRequeueRejected` and special exceptions can control requeuing.
- The queue needs a **proper DLX and binding** for the broker to dead-letter; otherwise a rejected non-requeued message can be dropped from the main queue.

Testing directly with **malformed JSON** and an unsupported DTO/schema is better than inferring from exception names.

## 4. Business Errors: Separating Transient from Permanent

A listener receiving a **syntactically valid** message is not guaranteed to succeed. For example, payment processing might temporarily lose database access, or the order might not exist.

| Category | Examples | Handling Approach |
| --- | --- | --- |
| **Transient** | Database timeout, HTTP 503, network timeout to another service, retryable deadlock | Bounded retry + backoff; then retry queue/DLQ or alert |
| **Permanent/domain** | Nonsensical order ID, disallowed business state, unknown schema version | No hot retry; reject, DLQ/quarantine, or persist rejection outcome |
| **Programming defect** | Null pointer, flawed data assumption in code | Track error, fix code; do not treat infinite retry as a solution |
| **Duplicate event** | Producer resend or broker redelivery | Idempotency by event ID/business key; ACK if safely processed |
| **Unknown outcome** | DB committed, but RabbitMQ connection closed before ACK | May redeliver; requires idempotency |

### 4.1. Listener Responsibilities

A reliable consumer should:

1. Validate event ID, schema version, and business data.
2. Check whether the event ID has already been processed.
3. Execute side effects under an appropriate transaction, **committing before acknowledging delivery**.
4. If processing succeeds or the event was already safely processed, let the listener complete/ACK.
5. If a transient error occurs, throw an exception so the retry policy can classify it.
6. If a permanent error occurs, route to a DLQ/quarantine or record a rejected state; avoid hot requeueing.

No ACK mode automatically makes a database transaction and a RabbitMQ ACK into an **end-to-end atomic transaction**. Redelivery after a commit must be handled idempotently.

## 5. What Do ACK/NACK Decide When a Listener Fails?

Suppose the main queue receives events and the listener uses Spring's `AcknowledgeMode.AUTO`.

```mermaid
flowchart TD
    Q["RabbitMQ queue"] --> L["Spring listener container"]
    L --> V{"Read payload<br/>and process?"}
    V -->|"Success"| A["basic.ack"]
    V -->|"Transient error"| R["Bounded retry<br/>with backoff"]
    R -->|"Success"| A
    R -->|"Retries exhausted"| N["basic.reject/nack<br/>requeue=false"]
    V -->|"Permanent error"| N
    N --> DLX["Dead-letter exchange<br/>if configured"]
    DLX --> DLQ["DLQ / quarantine"]
```

### 5.1. AUTO, MANUAL, and NONE in Spring

| Mode | When Listener Succeeds | When Listener Fails |
| --- | --- | --- |
| **`AUTO`** | Spring container sends ACK per policy | Container/error handler/retry decides reject/NACK and whether to requeue |
| **`MANUAL`** | Application explicitly calls `basicAck` on the right channel/tag | Application explicitly calls `basicReject`/`basicNack`; must handle ACK errors |
| **`NONE`** | RabbitMQ consumes in no-ack mode | Broker **does not wait** for ACK; a Java processing error does not automatically return that delivery |

**Spring's AUTO is not broker auto-ack.** If you want to recover unprocessed deliveries after a consumer crash, AUTO/MANUAL are usually more appropriate than NONE.

### 5.2. defaultRequeueRejected and Control Exceptions

Under typical configuration, when a listener throws an exception and there is no special recoverer/logic, the container may reject with requeue according to `defaultRequeueRejected`.

- `defaultRequeueRejected=true` risks **infinitely requeueing** a permanently failing message.
- `defaultRequeueRejected=false` rejects without requeuing at the final handling stage, but does not create a DLQ.
- `AmqpRejectAndDontRequeueException` expresses explicit intent not to requeue the failed message.
- `ImmediateRequeueAmqpException` expresses explicit intent to requeue immediately via the corresponding Spring listener mechanism.

Do not use requeue exceptions as an unsupervised "infinite retry". For transient errors, **backoff and a finite attempt limit** are usually better.

### 5.3. ACK Ordering Affects Duplicate Processing

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant L as Listener AUTO
    participant DB as Database
    B->>L: Deliver evt-1001
    L->>DB: Begin + write idempotency/event + business logic
    DB-->>L: Commit succeeded
    Note over L,B: Connection fails before ACK
    B--xL: basic.ack not received
    B->>L: May redeliver evt-1001 after recovery
    L->>DB: Check evt-1001 already processed
    DB-->>L: Already exists
    L->>B: basic.ack after safe verification
```

A message may be delivered **multiple times at the delivery layer**, while its business effect can be made **idempotent**. This is a more practical goal than assuming RabbitMQ always delivers exactly once.

## 6. End-to-End Example: Classifying Errors by Contract and Business Logic

The example design uses a **topic exchange** `orders.events`, queue `orders.processing`, routing key `order.created`, dead-letter exchange `orders.dlx`, and DLQ `orders.processing.dlq`.

### 6.1. Declaring Exchange, Queue, Binding, DLX, and DLQ

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.ExchangeBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderMessagingTopology {
    public static final String EVENTS = "orders.events";
    public static final String PROCESSING = "orders.processing";
    public static final String ROUTING_KEY = "order.created";
    public static final String DLX = "orders.dlx";
    public static final String DLQ = "orders.processing.dlq";

    @Bean
    TopicExchange ordersEvents() {
        return ExchangeBuilder.topicExchange(EVENTS)
                .durable(true).build();
    }

    @Bean
    DirectExchange ordersDlx() {
        return ExchangeBuilder.directExchange(DLX)
                .durable(true).build();
    }

    @Bean
    Queue ordersProcessing() {
        return QueueBuilder.durable(PROCESSING)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("order.failed")
                .build();
    }

    @Bean
    Queue ordersProcessingDlq() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding ordersProcessingBinding(
            Queue ordersProcessing, TopicExchange ordersEvents) {
        return BindingBuilder.bind(ordersProcessing)
                .to(ordersEvents).with(ROUTING_KEY);
    }

    @Bean
    Binding ordersDlqBinding(
            Queue ordersProcessingDlq, DirectExchange ordersDlx) {
        return BindingBuilder.bind(ordersProcessingDlq)
                .to(ordersDlx).with("order.failed");
    }
}
```

These beans describe the topology. They are declared in RabbitMQ only when `RabbitAdmin` or the provisioning workflow runs appropriately; **they must share the same virtual host** as the publisher and consumer.

In production, DLX policies via **RabbitMQ policy** are often easier to change than fixed queue arguments. When using queue arguments as in this example, changing them on an existing queue may require a migration plan; do not delete a queue holding live data just for a "quick fix".

### 6.2. Message Contract

To avoid native Java serialization, the example sends **JSON** and the consumer reads into an explicit DTO:

```java
public record OrderCreatedEvent(
        String eventId,
        String orderId,
        int schemaVersion
) {}
```

The event ID must remain stable across replays of the same event. The consumer must validate the version and required fields; a successful converter pass does not mean the message is business-valid.

### 6.3. Publisher Generates JSON and Writes Metadata

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final ObjectMapper mapper;
    private final RabbitTemplate template;

    public OrderEventPublisher(ObjectMapper mapper, RabbitTemplate template) {
        this.mapper = mapper;
        this.template = template;
    }

    public void publish(OrderCreatedEvent event)
            throws JsonProcessingException {
        byte[] json = mapper.writeValueAsBytes(event);

        Message message = MessageBuilder.withBody(json)
                .setContentType(MessageProperties.CONTENT_TYPE_JSON)
                .setContentEncoding("UTF-8")
                .setMessageId(event.eventId())
                .setDeliveryMode(MessageDeliveryMode.PERSISTENT)
                .setHeader("schemaVersion", event.schemaVersion())
                .build();

        template.send(
                OrderMessagingTopology.EVENTS,
                OrderMessagingTopology.ROUTING_KEY,
                message);
    }
}
```

Here the publisher **explicitly serializes JSON**; if the JSON serializer cannot process the object, the error occurs on the publisher before sending. Meanwhile, network/publish errors may come from `RabbitTemplate.send` or be observed **asynchronously** via publisher confirms/channel shutdown.

**Sending does not mean the broker durably persisted the message.** If guarantees are needed, enable correlated publisher confirms, returns, and mandatory according to the routing contract, then handle the outcomes.

### 6.4. Consumer Parses JSON and Classifies Errors

This example listener receives `Message` directly to **explicitly define the conversion boundary**. This avoids having the converter automatically map the DTO before the method runs; with listeners taking a DTO directly, parse errors can occur outside the method.

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderProcessingListener {
    private final ObjectMapper mapper;
    private final OrderProcessingService service;

    public OrderProcessingListener(
            ObjectMapper mapper, OrderProcessingService service) {
        this.mapper = mapper;
        this.service = service;
    }

    @RabbitListener(
            queues = OrderMessagingTopology.PROCESSING,
            containerFactory = "ordersListenerFactory")
    public void onMessage(Message message) {
        MessageProperties properties = message.getMessageProperties();

        if (!MessageProperties.CONTENT_TYPE_JSON
                .equals(properties.getContentType())) {
            throw new AmqpRejectAndDontRequeueException(
                    "Unsupported content type: " + properties.getContentType());
        }

        final OrderCreatedEvent event;
        try {
            event = mapper.readValue(
                    message.getBody(), OrderCreatedEvent.class);
        } catch (IOException malformed) {
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid JSON event", malformed);
        }

        if (event.eventId() == null || event.eventId().isBlank()
                || event.orderId() == null || event.orderId().isBlank()
                || event.schemaVersion() != 1) {
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid or unsupported event contract");
        }

        // Service must manage transactions and idempotency itself.
        // If DB/service fails transiently, the exception is propagated.
        service.process(event);
    }
}
```

`OrderProcessingService` in this example is an application-implemented **business service**: it should handle the event ID idempotently and commit the DB before the listener method returns. Do not replace this with a background side effect that returns immediately when the container uses AUTO.

**Note when adding retry advice:** a generic retry interceptor may retry even `AmqpRejectAndDontRequeueException` before it reaches the container. To avoid wasting attempts on permanent errors, design a **retry classifier/policy** that only retries transient exceptions; do not assume throwing a "dont requeue" exception alone causes every retry layer to skip it immediately.

### 6.5. Fail-Safe Listener Configuration

Example using `SimpleRabbitListenerContainerFactory` with Spring-managed ACK and reject without requeue at the final step:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderListenerConfiguration {

    @Bean("ordersListenerFactory")
    public SimpleRabbitListenerContainerFactory ordersListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setConcurrentConsumers(2);
        factory.setPrefetchCount(10);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

The configuration above **does not yet enable retry**: an exception not handled by an appropriate recovery layer can lead to reject/NACK without requeue, and then to the DLX if the topology from section 6.1 exists.

This is a starting point for testing **error classification**. For transient exceptions, a production system can attach Spring Retry advice with a classifier, or route messages to a retry queue with TTL/backoff. Do not assume `defaultRequeueRejected=false` is a retry strategy.

### 6.6. Spring Boot Configuration

Example connection and publish-observability configuration for the application above:

```yaml
# application.yml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:/orders}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
```

The `/orders` vhost must exist and the user must have appropriate declare/publish/consume permissions. Because the example listener specifies `containerFactory="ordersListenerFactory"`, the Java factory bean configuration is the source of truth for that endpoint; **do not assume every `listener.simple.*` property automatically applies to a manually created factory**.

If using Spring Boot's auto-configured factory, you can set `spring.rabbitmq.listener.simple.default-requeue-rejected` and `listener.simple.retry.*`; however, verify the **property names, policy, and running version**. A generic retry configuration may retry permanent errors if no classifier is set.

## 7. Designing Retries: How Many Times, How Long to Wait, Where to Retry?

There are at least three places where retries can happen:

1. **Publisher retry:** when sending fails or the publish outcome is undetermined.
2. **Local listener retry:** retrying business logic on the same delivery within the consumer process before ACK/NACK.
3. **Broker-delayed retry:** routing the message through a retry queue/exchange with TTL/DLX or a designed delay mechanism, then redelivering.

They have **different semantics** and should not be stacked indiscriminately, as the total number of side-effect executions can explode.

### 7.1. Local Retry with Spring Retry

Spring AMQP supports an advice chain to insert a retry interceptor into the listener container. Illustrative configuration snippet:

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;

SimpleRabbitListenerContainerFactory factory =
        new SimpleRabbitListenerContainerFactory();
factory.setConnectionFactory(connectionFactory);
factory.setDefaultRequeueRejected(false);

factory.setAdviceChain(
        RetryInterceptorBuilder.stateless()
                .maxAttempts(3)
                .backOffOptions(1_000L, 2.0, 5_000L)
                .recoverer(new RejectAndDontRequeueRecoverer())
                .build()
);
```

This is an **illustrative configuration snippet**, not a complete factory bean. By default, this kind of retry may retry **many exception types**, including permanent data errors. For production, add a classifier/policy, appropriate attempt limits, logging, metrics, and tests to avoid retrying poison messages.

`maxAttempts(3)` includes the **initial processing attempt** plus retries; do not mistake it for "three extra retries" beyond the first attempt. `backOffOptions` here illustrates wait times in milliseconds with a multiplier and maximum cap. Exact builders/APIs depend on the Spring AMQP and Spring Retry versions in use.

### 7.2. Retry and Backoff Are Tools, Not the Sole Source of Reliability

- **Transient errors** may recover after waiting a few hundred milliseconds or a few seconds.
- **Permanent errors** cannot be cured merely by waiting.
- **Prolonged system outages** can cause retry storms; capping attempts, delays, concurrency, and using circuit breakers help reduce load.
- **While local retry runs**, the delivery may remain **unacked**, occupying a prefetch slot and consumer resources.
- **Broker-level retry** frees up the consumer but requires proper topology/properties; dead-letter/re-publish operations must maintain appropriate reliability tracking.

For transient errors lasting minutes, holding a consumer thread waiting for a long time can be inefficient. You can choose a retry queue with TTL/backoff, or manage job state in the DB.

### 7.3. Dead-Lettering Does Not Mean "Automatic Retry"

RabbitMQ can dead-letter a message when it is rejected/nacked without requeuing, exceeds TTL, hits queue length limits, or hits certain delivery limits for a queue type. If a DLX routes to a DLQ, it only **relocates the message**. To replay it, the application or operations process must have an explicit policy.

When designing a DLX/TTL retry loop, avoid:

- Unbounded queue A → retry queue → A loops.
- Retrying messages with permanent schema errors.
- Losing event ID, correlation ID, or inconsistently incrementing attempt counts.
- Generating high DLX throughput that overloads the broker.
- Confusing RabbitMQ's `x-death` header with the sole business state for deduplication.

**A DLQ is a place to isolate and inspect terminal failures**, not a dumping ground where important messages are forgotten.

## 8. Distinguishing Error Handlers and Exceptions at Each Boundary

### 8.1. try/catch Inside a Listener Only Catches Errors After the Listener Starts

```java
@RabbitListener(queues = "orders.processing")
public void process(OrderCreatedEvent event) {
    try {
        domainService.process(event);
    } catch (TemporaryDatabaseException ex) {
        // Can log with eventId then propagate for container handling.
        throw ex;
    }
}
```

If the converter cannot construct `OrderCreatedEvent`, code inside the method **never runs**. To handle conversion errors, configure the message converter, container error handler, and DLQ/monitoring path at the right layer.

Do not catch `Exception`, only log it, and return normally in an AUTO listener; doing so lets the container consider the message **successfully processed** and ACK it, even though business logic failed.

### 8.2. ConditionalRejectingErrorHandler and RabbitListenerErrorHandler Are Not the Same

- **`ConditionalRejectingErrorHandler`:** handles errors at the container level, including classifying certain fatal errors; typically tied to reject/no-requeue policy.
- **`RabbitListenerErrorHandler`:** custom error-handling hook at the annotation endpoint adapter layer in supported contexts; does not replace the full container error handler and does not guarantee catching every error before listener invocation is created.
- **Spring Retry advice/recoverer:** intervenes in listener retry execution and can conclude with an exception/rejection once attempts are exhausted.
- **`RabbitTemplate` publish exception/confirm callback:** belongs to the sending side and is not handled by listener error handlers.

Do not write a catch-all global handler that arbitrarily returns "success" for every error; that usually turns serious failures into **ACKs that drop messages**.

### 8.3. MANUAL ACK Demands Greater Responsibility

If you switch the factory to `AcknowledgeMode.MANUAL`, the application must ACK/NACK with the exact `deliveryTag` on the **receiving channel**. A delivery already ACKed cannot be NACKed again. A code path that forgets to ACK can leave the message unacked until the channel closes; ACKing an invalid tag can close the channel.

With Spring AUTO, keep listeners synchronous and simple first; use MANUAL only when explicit ACK boundaries are required and thoroughly fault-tested.

## 9. Observability: Determining Whether an Error Is Client, Broker, or Business

A useful error report should include:

| Field/Metric | Meaning |
| --- | --- |
| Event ID, correlation ID, schema version | Correlate logs across publisher–consumer and detect duplicates |
| Exchange, routing key, queue, virtual host | Distinguish routing, topology, and consumption errors |
| Connection/channel shutdown reason | Diagnose network, permission, `404 NOT_FOUND`, `406 PRECONDITION_FAILED` |
| Publisher confirm ACK/NACK/timeout, returns | Sender-side status; shows how the broker accepted/routed the message |
| Consumer `messages_ready` / `messages_unacknowledged` | Backlog and unacknowledged deliveries |
| Retry count / redelivery / DLQ depth | Detect poison messages and retry loops |
| Parse/validation error count | Identify producers sending non-conforming contracts |
| Business latency, DB timeout, external 5xx | Pinpoint post-parse bottlenecks |
| Consumer count, prefetch, ACK rate | Evaluate throughput and processing capacity |

RabbitMQ Management UI, Spring and RabbitMQ server logs, Micrometer/Actuator if available, and custom dashboards complement one another. `messages_ready=0` alone does not prove every event succeeded: messages may have been ACKed, dead-lettered, or currently sitting in `unacked`.

### 9.1. Useful RabbitMQ CLI Commands

```bash
# Inspect exchanges, queues, and bindings in the test vhost
rabbitmqctl list_exchanges -p /orders name type durable
rabbitmqctl list_bindings -p /orders source_name destination_name routing_key
rabbitmqctl list_queues -p /orders name messages_ready messages_unacknowledged consumers

# Inspect connections/channels on the broker
rabbitmqctl list_connections name user vhost state channels
rabbitmqctl list_channels connection number consumer_count messages_unacknowledged
```

Appropriate administrative permissions are required to run these commands. When listeners run quickly, CLI snapshots may miss rapid fluctuations; combine event ID logs and time-window metrics rather than relying on a single read.

### 9.2. Quick Diagnostic Table

| Symptom | Likely Cause | Check First |
| --- | --- | --- |
| Publisher occasionally times out | Network, broker blocked, slow confirms, channel pool wait | Connection logs, resource alarms, timeout type |
| Log shows `NOT_FOUND - no exchange` | Wrong exchange name or missing in vhost | `list_exchanges`, vhost, and permissions |
| Listener not called despite queue backlog | Queue/consumer not ready or converter failing before method | Consumer count, listener startup, error handler |
| Messages enter queue and go straight to DLQ | Fatal conversion/validation, reject-without-requeue policy | DLQ headers, stack trace, schema, and content type |
| Same message repeats continuously | Hot requeue, retry loop, or duplicate publisher sends | Retry policy, ACK/NACK, event ID, and `x-death` |
| Queue has many `unacked` messages | Slow handler, high prefetch, unfinished ACK/transaction | DB latency, listener threads, channel status |
| DB updated yet message reappears | Lost ACK or publisher retry | Event ID, transaction commit, and idempotency |
| Failed message appears "lost" | Rejected without requeue and no proper DLX, or using no-ack | Queue arguments/policy and ACK mode |
| Error deserializing Java objects | Incompatible converter/format or blocked deserialization | Converter, contentType, allowlist, classpath |
| Failures spike after scaling consumers | DB/client pool, channel/thread, or broker overload | Concurrency, CPU, cache, prefetch, and downstream limits |

## 10. Pre-Production Test Scenarios

Use a **test vhost** and distinguishable event IDs. Never delete production queues or shut down a live broker to reproduce failures.

### 10.1. Recommended Test Suite

| Scenario | How to Execute | Expected Result to Verify |
| --- | --- | --- |
| Broker unreachable | Stop test broker or block connectivity | Publisher reports error/undetermined outcome; listener reconnects after recovery |
| Wrong credentials/vhost | Misconfigure test environment | Clear error logged, no unbounded hot retry |
| Non-existent exchange | Intentionally publish to wrong name | Broker closes channel with `404 NOT_FOUND`; distinguish from routing return |
| Wrong routing key | Exchange exists, no matching binding | With mandatory/returns, receive returned message; do not mistake for channel error |
| Malformed JSON | Send malformed body with `contentType=application/json` | Conversion/validation rejected, DLQ policy verified |
| Unsupported DTO/schema | Send event with unknown version | No hot retry; logged and quarantined |
| Transient DB failure | Simulate connection timeout in service | Bounded retry/backoff, then recover or DLQ |
| Permanent business error | Invalid order ID | Not retried infinitely with the same payload |
| Consumer crash before ACK | Kill test process after DB commit but before ACK | Message may redeliver; idempotency prevents duplicate side effects |
| Publisher retry after confirm timeout | Simulate lost confirm response | Potential duplicate event; stable ID and idempotent consumer handle it |
| Queue missing DLX | Reject without requeue in isolated environment | Verify what is dropped; configure proper DLQ topology |
| Backlog and overload | Publish faster than consumption rate | Observe ready/unacked, consumer throughput, latency, resources |

### 10.2. Investigation Sequence for Production Errors

1. **Isolate:** is the failure in the publisher, broker, conversion, listener, or downstream?
2. **Identify the message:** event ID, exchange/routing key, queue, vhost, and timestamp.
3. **Determine state:** publish confirm/return, queue ready/unacked, ACK/NACK, DLQ.
4. **Classify:** transient, permanent, topology, or unknown outcome?
5. **Choose action:** fix configuration, retry with backoff, quarantine message, reconcile, or replay.
6. **Check side effects:** could DB commits/emails have already happened? Is idempotency in place?
7. **Prevent recurrence:** add validation, policies, alerts, regression tests, and resource limits.

Never fix errors by disabling ACKs, raising retries to infinity, or swallowing exceptions. Those shortcuts hide root causes and make message recovery harder.

## 11. Error Handling Design Checklist

- [ ] Know where exceptions arise: publisher, network/channel, converter before listener, or business handler.
- [ ] Distinguish publish confirms, publisher returns, and consumer ACK/NACK.
- [ ] Distinguish topology/permission errors from transient connection errors; do not retry a wrong exchange name as-is.
- [ ] Do not treat confirm timeouts or connection drops as proof that a message never reached the broker.
- [ ] Define clear payload format, `contentType`/encoding, and schema version contracts.
- [ ] Do not deserialize untrusted Java objects; use DTO/JSON and proper validation.
- [ ] Test errors occurring **before `@RabbitListener` method invocation** using malformed messages.
- [ ] Classify transient vs. permanent; retry only recoverable failures, with backoff and limits.
- [ ] Understand that Spring `AUTO` sends ACK based on listener outcome; broker auto-ack corresponds to Spring `NONE`.
- [ ] Configure DLX/DLQ on the correct vhost and binding; do not just set `defaultRequeueRejected=false`.
- [ ] Prevent hot retry loops and preserve event ID/attempt count appropriately.
- [ ] Commit side effects under proper transactions and use idempotency for redeliveries or duplicate publishes.
- [ ] If events must be published after a DB commit, consider a transactional outbox.
- [ ] Monitor queue ready/unacked, channel errors, publisher confirms, retries, DLQ, and business latency.
- [ ] Rehearse broker unavailability, malformed payloads, DB timeouts, consumer crashes, and controlled replays.

**Key takeaway:** **Connection** errors require resource recovery and handling potentially undetermined publish/ACK states; **message conversion** errors are usually contract failures that should not be retried forever; **business** errors must be classified as transient or permanent before choosing retry, reject, or DLQ. In Spring AMQP, reliable error handling comes from combining proper topology, publisher/consumer acknowledgements, bounded retries, dead-lettering, idempotency, business transactions, and boundary-level observability—not a single catch-all `try/catch` block.

### References

- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html)
- [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Receiving Messages with Listeners](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html)
- [Spring AMQP — Resilience and Recovering from Errors](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
- [Spring AMQP — Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html)
- [Spring AMQP API — ConditionalRejectingErrorHandler](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/rabbit/listener/ConditionalRejectingErrorHandler.html)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Connections](https://www.rabbitmq.com/docs/connections)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
