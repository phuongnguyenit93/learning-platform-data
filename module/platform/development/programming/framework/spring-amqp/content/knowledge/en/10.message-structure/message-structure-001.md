# org.springframework.amqp.core.Message and MessageProperties

## Lesson Objectives

In **Spring AMQP**, producers typically use **RabbitTemplate** to send messages through an exchange, the broker routes them according to routing keys and bindings to queues, and consumers process them using **@RabbitListener**. To build reliable asynchronous systems, we need to understand precisely **what data a message carries**, **where metadata lives**, **which metadata is added by the broker during delivery**, and **which component is responsible for payload conversion**.

After this lesson, you will be able to:

1. Distinguish between **org.springframework.amqp.core.Message**, **MessageProperties**, **org.springframework.messaging.Message**, and RabbitMQ Java Client messages.
2. Construct a message from **byte[] body** and **MessageProperties**, and read content type, encoding, headers, messageId, correlationId, and deliveryMode.
3. Distinguish between metadata **provided by the producer** and metadata added by Spring when **received by the consumer**.
4. Use **RabbitTemplate.send**, **convertAndSend**, and **@RabbitListener** to work with raw messages or converted payloads.
5. Design an event envelope, handle decoding errors, and support retry, dead-lettering, and idempotency without confusing headers with delivery guarantees.

## 1. What is a Message in Spring AMQP?

The two central classes of this lesson reside in the **org.springframework.amqp.core** package:

~~~java
org.springframework.amqp.core.Message
org.springframework.amqp.core.MessageProperties
~~~

**Message** represents an AMQP message with **two main parts**:

- **body:** raw data of type **byte[]**; it can contain UTF-8 text, JSON, binary data, or another format.
- **messageProperties:** a **MessageProperties** object storing message metadata such as contentType, contentEncoding, messageId, correlationId, deliveryMode, headers, and message delivery information.

Spring AMQP provides the basic constructor:

~~~java
Message(byte[] body, MessageProperties messageProperties)
~~~

Visualizing the structure:

~~~mermaid
flowchart LR
    P["Producer / RabbitTemplate"] --> M
    subgraph M["Spring AMQP Message"]
        direction TB
        B["body: byte[]<br/>JSON / text / binary"]
        H["MessageProperties<br/>contentType, headers,<br/>messageId, correlationId, ..."]
    end
    M --> X["Exchange"]
    X -->|"Routing key + binding"| Q[("Queue")]
    Q --> L["@RabbitListener"]
~~~

**Message does not have a generic type**: it is not **Message&lt;OrderCreated&gt;**. The body of an AMQP Message is always represented as a byte array, while turning JSON into a Java object is the responsibility of a **MessageConverter** or decoding code written by the application.

### Distinguishing similarly named classes

| Data type | Library | Characteristics | When to use |
| --- | --- | --- | --- |
| **org.springframework.amqp.core.Message** | Spring AMQP | Contains **byte[]** and **MessageProperties** | Working directly with RabbitTemplate.send or a listener that needs the raw message |
| **org.springframework.amqp.core.MessageProperties** | Spring AMQP | Metadata for an AMQP Message | Reading/writing content type, headers, identifiers, delivery fields |
| **org.springframework.messaging.Message&lt;T&gt;** | Spring Messaging | Payload of type **T** and MessageHeaders | @RabbitListener or a converted abstraction layer |
| **com.rabbitmq.client.Delivery** | RabbitMQ Java Client | Envelope, properties, and body of a message delivery | Using RabbitMQ Java Client directly instead of the Spring wrapper |

Do not accidentally import **org.springframework.messaging.Message** when you want to call **message.getBody()** for a byte array; the Spring Messaging type uses **getPayload()**.

## 2. Body is byte[]: content type does not automatically decode data

A JSON message might contain bytes:

~~~json
{
  "eventId": "5b05ff4c-2e97-40fd-bd6e-63df8b7f073b",
  "eventType": "order.created",
  "schemaVersion": 1,
  "orderId": "ORD-1001",
  "occurredAt": "2026-11-26T02:00:00Z"
}
~~~

At the AMQP layer, the JSON above is encoded into **byte[]**. **MessageProperties.contentType="application/json"** is only metadata describing how to interpret the body; RabbitMQ does not automatically parse JSON, validate the schema, or convert it into a Java object.

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;

String json = "{\"eventType\":\"order.created\",\"orderId\":\"ORD-1001\"}";

MessageProperties properties = new MessageProperties();
properties.setContentType(MessageProperties.CONTENT_TYPE_JSON);
properties.setContentEncoding(StandardCharsets.UTF_8.name());

Message message = new Message(
        json.getBytes(StandardCharsets.UTF_8),
        properties);

byte[] rawBody = message.getBody();
String decoded = new String(rawBody, StandardCharsets.UTF_8);

System.out.println(decoded);
System.out.println(message.getMessageProperties().getContentType());
~~~

**Keep contentType aligned with the actual data**:

| Body | Typical content type | Notes |
| --- | --- | --- |
| Plain text | **text/plain** | Needs an agreed charset; UTF-8 is the common choice |
| JSON | **application/json** | Needs a matching schema and JSON parser/converter |
| XML | **application/xml** | Needs a matching XML converter/parser |
| Protobuf | **application/x-protobuf** or an agreed type | Must share schema and version between producer/consumer |
| Arbitrary binary | **application/octet-stream** | Do not attempt to decode as a String |

**contentEncoding** (for example **UTF-8**) describes the encoding; it is not a flag that automatically compresses data. If the body is gzip-compressed, both sides must agree on the format, identifying headers, and decompression/size-limit handling.

**Do not assume the body is valid JSON just because the header says so.** The consumer still needs to parse, validate, check schemaVersion, and handle invalid data.

## 3. What metadata groups does MessageProperties contain?

**MessageProperties** gathers most of the metadata that Spring AMQP code manipulates. Some properties correspond to fields in **AMQP BasicProperties**; others are populated by Spring when receiving and dispatching a message.

### 3.1. Payload description and identification group

| Property / getter | Meaning | Example |
| --- | --- | --- |
| **contentType / getContentType()** | MIME type of the body | **application/json** |
| **contentEncoding / getContentEncoding()** | Charset or encoding per contract | **UTF-8** |
| **contentLength / getContentLength()** | Length metadata, if present | **128** |
| **messageId / getMessageId()** | ID assigned by publisher/converter/application | **event-1001** |
| **correlationId / getCorrelationId()** | Links the message to a request/workflow | **checkout-2026-1001** |
| **type / getType()** | String describing message type per contract | **order.created** |
| **timestamp / getTimestamp()** | Timestamp assigned by publisher if set | **Date** |
| **appId / getAppId()** | Source application indicator if assigned | **order-service** |
| **replyTo / getReplyTo()** | Reply address for request/reply patterns | Queue name or reply-to address |

**messageId and correlationId are not automatically guaranteed to be unique by RabbitMQ.** If the application needs idempotency, the producer must generate a **stable eventId** and the consumer must actually persist/compare processed IDs. CorrelationId is used to link steps of the same workflow; it is not implicitly a unique key for each event.

**contentLength should not be used instead of message.getBody().length** when processing the actual body: if code constructs messages manually, length metadata may be absent or fail to reflect modified data. Measure the actual bytes when checking size.

### 3.2. Delivery control group

| Property | Meaning | Limitations to know |
| --- | --- | --- |
| **deliveryMode** | PERSISTENT or NON_PERSISTENT | Setting persistent alone does not guarantee a message survives every failure |
| **priority** | Message priority | Only meaningful for queue types and configurations that support priority |
| **expiration** | Per-message TTL, represented as a millisecond string per AMQP 0.9.1 | Does not replace queue TTL or a retry policy |
| **userId** | AMQP user-id property if sent | The broker may verify user-id per connection context; do not treat it as a business auth token |
| **headers** | Custom key/value table | Not every Java object type converts safely into an AMQP field table |

Example:

~~~java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;

MessageProperties props = new MessageProperties();
props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
props.setPriority(5);
props.setExpiration("60000"); // Per-message TTL: 60,000 ms.
props.setMessageId("event-1001");
props.setCorrelationId("checkout-2026-1001");
props.setAppId("order-service");
props.setType("order.created");
~~~

**Broker-side conditions still determine the outcome**:

- Persistent messages require appropriate queue/topology setup, publisher confirms, and broker policies to achieve the needed durability.
- Priority only takes effect when the queue type supports it and **x-max-priority** is configured appropriately (such as a classic priority queue); do not set priority and assume every stream/quorum queue reorders messages.
- Per-message **expiration="60000"** does not mean “wait 60 seconds and automatically retry”. When expired, the message may be dropped or dead-lettered if the queue has a DLX and conditions apply; actual ordering and timing depend on queue policy.
- Mutating metadata on an already-published message **does not alter the copy residing in RabbitMQ**; you must publish a new message if a new payload or properties are needed.

### 3.3. Custom headers group

**MessageProperties.getHeaders()** provides a Map containing headers outside the standard AMQP properties group.

~~~java
MessageProperties props = new MessageProperties();
props.setHeader("eventType", "order.created");
props.setHeader("schemaVersion", 1);
props.setHeader("tenantScope", "retail");

String eventType = props.getHeader("eventType");
Object schemaVersion = props.getHeaders().get("schemaVersion");
~~~

Fields in headers are suitable for small data used for **routing, schema compatibility, tracing, and processing policies**. Do not put entire business objects, login tokens, or sensitive data into headers.

Distinguish:

- **props.setHeader("eventType", ...)** adds a custom header to the AMQP message.
- **props.setContentType(...)** sets the standard MIME property of the message.
- **rabbitTemplate.send(exchange, routingKey, message)** determines the **publish destination**; the routing key is not automatically taken from a custom header named **routingKey**.
- Only a **headers exchange** can use headers to match via bindings; direct/topic exchanges normally rely on the routing key.

Some Spring converters add headers for type conversion, such as **__TypeId__** and related headers. These are **converter metadata**, not a substitute for **eventType** and **schemaVersion** fields in a business contract.

## 4. What metadata appears when the consumer receives a message?

AMQP has a **delivery envelope**, including the exchange/routing key and delivery tag. Spring merges the observed delivery details into the **MessageProperties** of the received message alongside properties sent by the publisher.

| Getter on receive | What does it reflect? | What should it be used for? |
| --- | --- | --- |
| **getReceivedExchange()** | The exchange from which the message arrived in this delivery | Routing diagnostics |
| **getReceivedRoutingKey()** | The routing key provided by the broker for the delivery | Diagnostics or handling multiple event types |
| **getConsumerQueue()** | The queue from which the consumer received the message | Logging and source classification |
| **getConsumerTag()** | Consumer tag of the subscription | Listener/consumer diagnostics |
| **getDeliveryTag()** | Delivery tag of the **current receiving channel** | Only use on that same channel for ACK/NACK when using manual ack |
| **isRedelivered()** | Broker flag indicating whether the delivery is marked as redelivered | Observation; not complete proof of business duplication |
| **getReceivedDeliveryMode()** | Delivery mode received from the wire | Distinguishing inbound metadata from properties used when publishing |

These fields are typically **not set by the producer** via arbitrary custom headers. They describe the **delivery context**. A message that has been dead-lettered and routed through another exchange/queue may be delivered under a different routing key and delivery info than before.

### Why is deliveryTag not a messageId?

**deliveryTag** is only meaningful **within the scope of a single AMQP channel**, used with that same Channel when acknowledging. If the connection drops or the message is redelivered, the deliveryTag can change. Do not use deliveryTag as an eventId, idempotency key, or correlationId.

**redelivered=true** only tells you RabbitMQ flagged the message as redelivered. Business duplicates can also come from the **producer republishing the same event**, retries, or an outbox sending twice; in those cases redelivered can be false. Deduplication must rely on a **stable business identifier**.

### Do not mix publish-time properties with receive-time properties

~~~text
Producer creates:
  body, contentType, contentEncoding, messageId,
  correlationId, deliveryMode, headers, ...

RabbitTemplate:
  basic.publish(exchange, routingKey, body + BasicProperties)

RabbitMQ:
  exchange routes to queue via binding

Consumer receives:
  body + properties from publisher
  + receivedExchange + receivedRoutingKey
  + consumerQueue + consumerTag + deliveryTag + redelivered
~~~

The **routing key** in the publish call is an argument to the **send** method, whereas **receivedRoutingKey** is information about the delivery. Do not assume every field in MessageProperties is a property sent intact by the producer.

## 5. Spring AMQP Example: declaring topology and manually sending a Message

This example uses **Spring Boot 3.x** and **spring-boot-starter-amqp**. For other Spring Boot branches, check the corresponding dependency/starter; the logic of **Message** and **MessageProperties** remains the core focus.

### 5.1. Dependency and topology

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderAmqpTopology {
    @Bean
    TopicExchange orderExchange() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    Queue auditOrderEventsQueue() {
        return QueueBuilder.durable("orders.events.audit").build();
    }

    @Bean
    Binding auditOrderBinding(Queue auditOrderEventsQueue,
                              TopicExchange orderExchange) {
        return BindingBuilder.bind(auditOrderEventsQueue)
                .to(orderExchange)
                .with("order.*");
    }
}
~~~

This queue receives **order.created**, **order.paid**, and similar two-segment routing keys. The binding **order.*** does not automatically match multi-level strings like **order.payment.completed**; use a different binding or **order.#** if multi-level matching is desired. To run, the broker must support RabbitMQ AMQP 0.9.1 with valid connection credentials and **RabbitAdmin**/provisioning to declare the topology.

### 5.2. Producer explicitly building both body and MessageProperties

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Date;
import java.util.UUID;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishOrderCreated(
            String orderId, String correlationId) {
        String eventId = UUID.randomUUID().toString();
        String json = "{\"eventId\":\"" + eventId
                + "\",\"eventType\":\"order.created\""
                + ",\"schemaVersion\":1"
                + ",\"orderId\":\"" + orderId + "\"}";

        MessageProperties props = new MessageProperties();
        props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        props.setContentEncoding(StandardCharsets.UTF_8.name());
        props.setMessageId(eventId);
        props.setCorrelationId(correlationId);
        props.setType("order.created");
        props.setTimestamp(new Date());
        props.setAppId("order-service");
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        props.setHeader("eventType", "order.created");
        props.setHeader("schemaVersion", 1);

        Message message = new Message(
                json.getBytes(StandardCharsets.UTF_8), props);

        rabbitTemplate.send(
                "orders.events", "order.created", message);
    }
}
~~~

In this illustrative example, **orderId** should be validated/serialized using a JSON library in a real application rather than concatenating JSON strings; the snippet is only meant to show **new Message(body, props)**. OrderId values containing double quotes or special characters will require proper JSON serialization.

**RabbitTemplate.send** accepts a **pre-built Message**; it does not need to guess how a Java payload should be converted into bytes. The sender has full control to set contentType, messageId, and headers within AMQP limits.

**Do not equate send() returning with end-to-end success.** For the producer to know the broker accepted the publish, **publisher confirms** are required, and to detect unroutable messages that did not reach a queue, **mandatory + returns** or an equivalent mechanism is needed. Durable queues and persistent messages alone also cannot replace retry/outbox design.

### 5.3. Consumer reading raw Message

~~~java
import java.nio.charset.StandardCharsets;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class AuditOrderListener {
    private static final Logger log =
            LoggerFactory.getLogger(AuditOrderListener.class);

    @RabbitListener(queues = "orders.events.audit")
    public void onEvent(Message message) {
        MessageProperties props = message.getMessageProperties();

        String json = new String(
                message.getBody(), StandardCharsets.UTF_8);

        log.info("eventId={}, type={}, route={}, queue={}",
                props.getMessageId(),
                props.getHeader("eventType"),
                props.getReceivedRoutingKey(),
                props.getConsumerQueue());

        // In production: parse JSON, validate schema, and write audit to DB
        // with an idempotency mechanism keyed by eventId.
        log.debug("Payload size={} bytes", message.getBody().length);
    }
}
~~~

Here the listener receives **org.springframework.amqp.core.Message** to access both the body and properties. If you only need business content as a DTO, use a **MessageConverter** and receive the decoded payload instead of having every listener parse byte[] manually.

**Do not log the entire body when it contains sensitive data.** For example, log only the ID, type, routing key, and size. When raw messages must be persisted for diagnostics, restrict access, limit retention, and mask sensitive fields.

## 6. How do send() and convertAndSend() differ?

These two **RabbitTemplate** APIs share the same AMQP infrastructure but divide responsibilities differently:

| API | Input | Who creates byte[] and MessageProperties? | Best suited for |
| --- | --- | --- | --- |
| **send(exchange, key, Message)** | Raw AMQP Message | **Application builds it directly** | Needing exact control over payload and metadata |
| **convertAndSend(exchange, key, Object)** | Java object | **MessageConverter** | Simple payloads or DTOs with a suitable converter |
| **convertAndSend(..., MessagePostProcessor)** | Java object + Message-editing callback | Converter builds Message, post-processor adjusts before publish | Adding headers/messageId after conversion |
| **receive(queueName)** | Queue name | Returns **raw AMQP Message** | Reading body and metadata from a queue |
| **receiveAndConvert(queueName)** | Queue name | **MessageConverter** turns Message into Java object | Needing already-decoded data |

### 6.1. MessagePostProcessor for adding metadata

~~~java
import java.util.UUID;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

String eventId = UUID.randomUUID().toString();
String text = "Order ORD-1001 has been created";

rabbitTemplate.convertAndSend(
        "orders.events",
        "order.created",
        text,
        message -> {
            MessageProperties props = message.getMessageProperties();
            props.setMessageId(eventId);
            props.setCorrelationId("checkout-1001");
            props.setHeader("eventType", "order.created");
            props.setHeader("schemaVersion", 1);
            return message;
        });
~~~

With the default **SimpleMessageConverter**, a String input is typically encoded using the configured charset and tagged with a text content type, so a listener expecting **String** can work directly.

**MessagePostProcessor** can modify the Message produced by the converter, but it does not turn a JSON string into a Java DTO and does not prove the message was sent successfully. If you need to change the body format, the data must actually be re-converted.

### 6.2. MessageConverter and format choices

Spring AMQP defines the interface:

~~~java
public interface MessageConverter {
    Message toMessage(Object object, MessageProperties messageProperties);
    Object fromMessage(Message message);
}
~~~

**SimpleMessageConverter** is the converter RabbitTemplate uses by default when no other converter is configured:

- **String:** converts to a byte array, setting a text-appropriate content type.
- **byte[]:** kept as binary.
- **Serializable:** supports Java serialization subject to configured security policies, though Java native serialization should not be chosen as an inter-service contract.
- On receive, the converter inspects content type and encoding to decide whether to return **String**, **byte[]**, or another object.

For multi-service systems, a **JSON converter** is usually better suited for DTOs and schemas independent of Java implementation details. The converter name depends on the Spring AMQP branch:

| Library branch | Commonly used JSON converter | Notes |
| --- | --- | --- |
| **Spring AMQP 3.x** | **Jackson2JsonMessageConverter** | Based on Jackson 2 |
| **Spring AMQP 4.x** | **JacksonJsonMessageConverter** | Based on Jackson 3; verify configuration and APIs for the branch |

Illustrative configuration example for **Spring AMQP 3.x**:

~~~java
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class JsonMessageConfig {
    @Bean
    MessageConverter jsonMessageConverter() {
        return new Jackson2JsonMessageConverter();
    }
}
~~~

When using a JSON converter, ensure producer and consumer agree on the converter, expected payload type, Content-Type, deserializable classes/records, and schema evolution rules. For **@RabbitListener** methods receiving DTOs, the listener container's converter must also match; having a converter bean in the context **does not guarantee every custom listener factory automatically uses it** if the factory is created manually. Verify the configuration of both RabbitTemplate and RabbitListenerContainerFactory.

### 6.3. Why just changing contentType is not enough

Suppose a producer calls **convertAndSend(String json)** with SimpleMessageConverter and then uses a post-processor to change **contentType** to **application/json**. The body is still **byte[] containing JSON text**. On the receiving side with SimpleMessageConverter, a non-text contentType can cause the converted payload to be **byte[]**, so a listener declaring **String** may not behave as expected.

Therefore, choose one of two clear paths:

1. **Raw message:** build the JSON body with a serializer, set application/json, have the listener receive **Message**, and parse in a controlled way.
2. **Typed message:** use a JSON MessageConverter on both sides and have the listener receive a DTO matching the contract.

Never treat **contentType** as a data transformation operation.

## 7. What can @RabbitListener receive from a Message?

A **@RabbitListener** method can receive **Message**, **MessageProperties**, **com.rabbitmq.client.Channel**, **@Header**, **@Headers**, or the payload decoded by a converter.

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class OrderHeaderListener {

    @RabbitListener(queues = "orders.events.audit")
    public void inspect(Message message,
                        MessageProperties properties,
                        @Header("eventType") String eventType) {
        System.out.println(eventType);
        System.out.println(properties.getMessageId());
        System.out.println(message.getBody().length);
    }
}
~~~

Within an application, choose **one primary listener** to perform business side effects on that queue. If both **AuditOrderListener** from section 5.3 and **OrderHeaderListener** here are enabled simultaneously on the same queue, they become **competing consumers**: each message is delivered to one consumer, not both by default. Use separate queues if each function must receive its own copy of the event.

To receive **@Header**, ensure the header is present or declare a default value / required=false when the system has multiple producer versions. For example, **@Header("eventType")** will not automatically derive an eventType value from the routing key.

**org.springframework.messaging.Message&lt;T&gt;** is a different abstraction that Spring AMQP can construct after conversion; in that case use **getPayload()** and **getHeaders()** per Spring Messaging. Do not mix the two types in the same example without explicitly stating so.

## 8. MessageProperties in ACK/NACK and redelivery

To understand the message lifecycle, distinguish three layers of acknowledgement:

| Operation | Who acknowledges whom? | Related metadata |
| --- | --- | --- |
| **Publisher confirm** | Broker acknowledges publisher | Publish channel/confirm sequence, producer callback |
| **Consumer ACK/NACK** | Consumer acknowledges broker for a delivery | **deliveryTag on the receiving channel** |
| **Business completion** | Application confirms DB/external side effects committed | **eventId**, transaction state, idempotency record |

**MessageProperties.getDeliveryTag()** is only useful while the callback is processing the message received on that channel. Do not use a deliveryTag from an earlier delivery to ACK on a new connection/channel.

### Manual acknowledgement example

If the listener factory is configured with **AcknowledgeMode.MANUAL**, the listener can explicitly ACK once business logic has been processed:

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualAckAuditListener {

    @RabbitListener(
            queues = "orders.events.audit",
            containerFactory = "manualAckFactory")
    public void onMessage(Message message, Channel channel)
            throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            processAndCommitAudit(message);
            channel.basicAck(tag, false);
        } catch (RuntimeException ex) {
            // Do not requeue infinitely. Configure DLX/error handling flow.
            channel.basicNack(tag, false, false);
        }
    }

    private void processAndCommitAudit(Message message) {
        // Replace with schema validation + DB write with idempotency.
    }
}
~~~

**This is an illustrative manual ack example and must not be enabled alongside other example listeners on the same queue if you want to observe a single handler.** You must actually configure the **manualAckFactory** bean in MANUAL mode before running. **basicNack(tag, false, false)** tells the broker not to requeue; the message is only dead-lettered if the queue has a DLX and matching conditions, otherwise it may be dropped. For transient errors, design dedicated retry/backoff; avoid infinite requeue loops that spin rapidly.

In Spring listener container's **AcknowledgeMode.AUTO**, application code usually does not call basicAck itself: the container ACKs when the handler completes successfully; when the handler throws an exception, reject/requeue behavior depends on error handling. **AUTO does not mean the broker ACKs before business code runs**.

### redelivered is not enough for deduplication

~~~text
T0: Consumer receives event E, deliveryTag = 15
T1: Consumer writes to DB successfully
T2: Connection drops before broker receives ACK
T3: Broker redelivers E, new deliveryTag may be = 1 on a new channel
T4: Consumer must recognize that E's eventId was already processed
~~~

A redelivered message may carry the **redelivered** flag, but a publisher might also publish the same event twice with this flag set to false. **Idempotency must be based on the business eventId**, not solely on redelivered or deliveryTag.

## 9. Designing an evolvable message contract

In multi-service systems, data structures must remain stable over time and have clear versioning rules. Example payload:

~~~json
{
  "eventId": "e9bd609d-4da6-49d7-b585-a7753499b2c2",
  "eventType": "order.created",
  "schemaVersion": 2,
  "occurredAt": "2026-11-26T02:00:00Z",
  "aggregateId": "ORD-1001",
  "aggregateVersion": 3,
  "data": {
    "orderId": "ORD-1001",
    "totalAmount": 150000,
    "currency": "VND"
  }
}
~~~

Metadata can be attached alongside it:

~~~text
contentType:   application/json
contentEncoding: UTF-8
messageId:     e9bd609d-4da6-49d7-b585-a7753499b2c2
correlationId: checkout-session-46
type:          order.created
headers:
  eventType:     order.created
  schemaVersion: 2
~~~

Having certain fields appear in both the body and metadata is **intentional**: headers enable fast routing and observability, while the body keeps a **self-contained business contract** for storage, replay, or broker migration. However, duplicated values must stay consistent; if **schemaVersion in the header differs from the body**, the consumer needs a policy to reject or detect the mismatch.

| Field | Where to place it? | Reason |
| --- | --- | --- |
| **eventId** | In the body; can also be set as messageId | Durable idempotency key across republishes |
| **eventType** | In the body; can repeat in header/type | Enables dispatching and observability |
| **schemaVersion** | In the body; can repeat in header | Handles format compatibility |
| **occurredAt** | In the body | Business occurrence time; differs from broker receive time |
| **aggregateVersion** | In the body if business logic needs ordering | Detects late or out-of-order events |
| **correlationId** | Property/header and logs/tracing | Links multiple steps of a workflow |
| **deliveryTag** | Only in receive-time metadata | ACK/NACK; never include in the event envelope |

### Schema evolution rules

1. **Distinguish required and optional fields.** Define clear defaults for older consumers when adding new fields.
2. **Never silently change the meaning of an existing field.** If units change from dollars to cents or status names change meaning, bump the schema version and plan a migration step.
3. **Consumers must handle unsupported schemas.** Log the identifier, route to a controlled error flow, and alert; do not retry indefinitely.
4. **Do not depend on Java class names in cross-service messages.** Use eventType/schemaVersion under a language-agnostic contract, avoiding coupling to converter **__TypeId__** headers.
5. **Control body and header sizes.** Overly large messages increase memory usage, network traffic, and the risk of listener latency or timeouts.

## 10. Headers during retry, dead-lettering, and observability

When a message is rejected/nacked or expires in a queue configured with a proper dead-letter setup, RabbitMQ can forward the message to a **dead-letter exchange (DLX)**. Subsequent deliveries may carry metadata/headers about the dead-letter history, commonly observed via **x-death**.

| Information | Purpose | What not to infer |
| --- | --- | --- |
| **x-death** | Records dead-letter history grouped by reason/queue | Not always present, not the sole retry-counting mechanism |
| **receivedExchange/receivedRoutingKey** | Shows where the current delivery came from | Not necessarily the original exchange/routing key after DLX |
| **eventId/messageId** | Tracing and deduplication | RabbitMQ does not automatically guarantee publisher-assigned IDs |
| **correlationId** | Links processing flows across services | Does not by itself indicate transaction success |
| **redelivered** | Detects broker redelivery signals | Does not cover duplicate publishes by the producer |

**Do not assume incrementing a retryCount header alone gives you bounded retries.** A header only stores data; you need a component that **reads, updates, and enforces** the retry policy, backoff, max attempts, error channel, and monitoring. For unrecoverable errors (invalid JSON, unsupported schema), quarantine the message rather than retrying forever.

### Observing messages in production

When logging or tracing:

- Record **eventId, eventType, schemaVersion, correlationId**, queue name, and routing key where appropriate.
- Record processing duration, ACK/NACK outcome, retry count, DLQ routing, and business transaction status.
- Do not log the full body if it contains customer details, tokens, account numbers, or sensitive content.
- Do not trust data in headers/body as authenticated simply because it came from RabbitMQ; enforce publisher permissions, vhosts, TLS, and payload validation.

**MessageProperties can be mutated in Java memory**, but logging or editing the received object does not alter the message stored on the broker. To emit a new version of a message, republish it with the desired body/properties and a proper idempotency strategy.

## 11. Common Pitfalls

| Symptom | Common cause | How to fix |
| --- | --- | --- |
| Listener receives **byte[]** instead of String | Content type incompatible with SimpleMessageConverter | Align contentType/encoding and converter; or receive raw Message and parse |
| **MessageConversionException** | Body does not match format/schema or converter mismatch | Validate JSON, configure converter, handle errors with bounded retries |
| **@Header("eventType")** is missing | Producer did not send the custom header | Standardize the contract or mark the header as optional |
| Cannot get routing key via **getHeader("routingKey")** | Routing key is a publish parameter / delivery envelope field | Use **getReceivedRoutingKey()** on the received message |
| Broken JSON when orderId contains quotes | Manual JSON string concatenation | Use a JSON serializer and validate |
| messageId is always null | Producer did not set it | Generate a stable **eventId** and assign **messageId** if needed |
| Using deliveryTag as deduplication key | DeliveryTag is only valid within one channel | Use eventId and idempotency storage |
| Message is persistent yet still lost | Missing durable queue/topology/publisher confirms or failure exceeds durability policy | Use durable queues, confirms, returns, retry/outbox |
| NACK does not route message to DLQ | Queue lacks matching DLX/binding configuration | Check dead-letter topology and reject/requeue semantics |
| Event processed twice after a crash | ACK did not reach broker or producer republished | Idempotent consumer, outbox, and eventId checks |

### Short diagnostic checklist

1. Determine whether you are working with a **raw AMQP Message** or a **converted Spring Messaging Message**.
2. Inspect the **body bytes**, **contentType**, **contentEncoding**, and active **MessageConverter**.
3. Check which **messageId, correlationId, and headers** fields the producer actually set.
4. On the consumer, inspect **receivedRoutingKey, consumerQueue, and deliveryTag** rather than inferring them from custom headers.
5. Classify errors into **publish/routing**, **conversion**, **business logic**, **ACK/NACK**, or **retry/DLX** to handle them at the right layer.

## 12. Hands-on Exercises

### Exercise 1 — Create and read a Message

Create a JSON string for an **OrderCreated** event, convert it to UTF-8 byte[], build MessageProperties with **application/json**, messageId, correlationId, and two custom headers. Create **new Message(body, props)** and print **getBody().length**, **getContentType()**, and **getHeaders()**. Explain why Message is not **Message&lt;OrderCreated&gt;**.

### Exercise 2 — Compare send and convertAndSend

Publish the same content in two ways: **RabbitTemplate.send** with a manually created Message and **RabbitTemplate.convertAndSend(String)**. Have a consumer receive the raw Message and compare **contentType**, headers, messageId, and body. Use a MessagePostProcessor to attach a custom header for convertAndSend.

### Exercise 3 — Publish metadata vs. receive metadata

Publish to the topic exchange **orders.events** with routing key **order.created**, bound to queue **orders.events.audit**. Inside the listener, print **receivedExchange**, **receivedRoutingKey**, **consumerQueue**, and **deliveryTag**. Why should these fields not be attached by the producer as custom headers?

### Exercise 4 — Verify decoding behavior

Send the same JSON string first with contentType **text/plain**, then with **application/json**, using SimpleMessageConverter. Observe **receiveAndConvert** or a listener with the corresponding converter. Redesign both sides to use a JSON converter and receive a DTO following a stable schema.

### Exercise 5 — Crash before ACK

Design a consumer that writes eventId into a **processed_events** table with a unique constraint in the same transaction as the audit write. Simulate a successful database commit followed by a process crash before ACK. Let the message be redelivered and demonstrate that no duplicate audit record is created.

### Exercise 6 — Handle an invalid schema version

Publish an event with **schemaVersion=999** while the consumer only understands 1 and 2. Design a controlled rejection mechanism, log eventId/correlationId, record the error, and route the message to a DLQ if configured. Explain why infinite retries do not solve an incompatible payload.

### Self-Assessment Questions

1. How many core components does a Spring AMQP **Message** have? What is the data type of the body?
2. How do **contentType** and **contentEncoding** differ? Do they automatically turn the body into a DTO?
3. What is the difference between **messageId**, **correlationId**, and **deliveryTag**?
4. How does **getReceivedRoutingKey()** differ from a custom header named **routingKey**?
5. When should you use **send**, **convertAndSend**, and **MessagePostProcessor**?
6. Why is setting deliveryMode **PERSISTENT** not enough for end-to-end reliability?
7. Does **redelivered=false** prove an event has never been processed?
8. If an event must be replayed months later, where should eventType and schemaVersion be stored so the contract remains clear?

## 13. Official References

- [Spring AMQP API — Message](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/core/Message.html): constructor, body, and MessageProperties.
- [Spring AMQP API — MessageProperties](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/core/MessageProperties.html): content type, headers, delivery metadata, messageId, and correlationId.
- [Spring AMQP — Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html): SimpleMessageConverter, JSON converters, outbound/inbound conversion, and security notes.
- [Spring AMQP — Annotated Endpoint Method Signature](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable-signature.html): @RabbitListener receiving raw Message, MessageProperties, Channel, @Header, and payload.
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/confirms.html): limitations of send and publish confirmation mechanisms.
- [RabbitMQ — AMQP 0.9.1 Concepts](https://www.rabbitmq.com/tutorials/amqp-concepts): message, exchange, queue, binding, routing key, and delivery.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): per-channel ACK/NACK and publisher confirms.

---

**Key takeaway:** **org.springframework.amqp.core.Message = byte[] body + MessageProperties**. The body carries data; properties carry contentType, encoding, headers, identifiers, and delivery metadata. **RabbitTemplate.send** sends a pre-built Message, **convertAndSend** uses a MessageConverter, and **@RabbitListener** can receive either a raw Message or a converted payload. **DeliveryTag belongs to a channel**, while **eventId/messageId** supports business tracking; setting headers or deliveryMode alone **does not replace** publisher confirms, ACK/NACK, retry, dead-lettering, and idempotency.
