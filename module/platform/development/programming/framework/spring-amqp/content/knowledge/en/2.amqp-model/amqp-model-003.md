# Message Body, Properties, and Application Headers in AMQP

In a system using RabbitMQ, a "message" is not merely a JSON string or Java object that a producer wants to send. At the AMQP 0-9-1 protocol level, a message consists of a **body** (actual payload data), **properties** (standard message metadata), and **headers** (an extensible metadata table). When publishing, the producer also provides an **exchange** and a **routing key** so the broker can decide where to route it. Understanding the boundaries between these parts helps a Spring AMQP application transmit data clearly, handle messages compatibly across services, and run reliable asynchronous flows.

This lesson belongs to the **AMQP Model** chapter of the **SPRING_AMQP** track: learning to integrate RabbitMQ with Spring AMQP using RabbitTemplate, @RabbitListener, exchanges, queues, and bindings; thereby laying the groundwork for routing, delivery confirmation, retry, dead-lettering, transactions, and observability.

## 1. Objectives and Big Picture

After this lesson, you will be able to:

- Explain the roles of the body, standard properties, and application headers, and distinguish them from exchange and routing key.
- Choose the right place to store business payloads, identifiers, content info, tracing data, and metadata used for routing.
- Create, send, receive, and inspect each component using Spring AMQP's Message, MessageProperties, RabbitTemplate, and @RabbitListener APIs.
- Recognize the limits of metadata: properties do not automatically guarantee delivery, ordering, uniqueness, or schema compatibility.

The diagram below shows how the producer attaches the body and metadata to the message, while the exchange uses routing information to deliver the message to a queue:

~~~mermaid
flowchart LR
    P["Producer<br/>RabbitTemplate"] -->|"publish(exchange, routing key, message)"| X["Exchange"]
    X -->|"matching binding"| Q["Queue"]
    Q --> C["Consumer<br/>@RabbitListener"]
    M["Message<br/>body: byte[]<br/>properties: standard metadata<br/>headers: key/value"] -.-> P
~~~

**Common point of confusion:** exchange and routing key belong to the publish command (the routing envelope), not application headers. When consuming, Spring AMQP can populate fields like receivedExchange and receivedRoutingKey in MessageProperties so the receiver knows the message's route; this is received metadata and does not make them application headers at publish time.

## 2. Three Information Layers in a Message

| Component | Answers the question | Typical contents | Who uses it? |
|---|---|---|---|
| **Message body** | "What happened or needs to be processed?" | JSON, text, binary bytes, Avro/Protobuf | Consumer or message converter |
| **Standard properties** | "How should this message be interpreted, correlated, and delivered?" | contentType, contentEncoding, messageId, correlationId, deliveryMode, expiration, replyTo | Producer, consumer, Spring AMQP, and certain RabbitMQ features |
| **Application headers** | "What extended labels accompany this message?" | tenant-id, event-version, trace-id, source-system | Application logic; headers exchange if that exchange type is used |
| **Publish envelope** | "Where must the broker send this message?" | exchange, routing key, mandatory flag | RabbitMQ during publishing and routing |

For example, an order service publishes an event:

~~~yaml
publish:
  exchange: orders.events         # Publish command parameter
  routingKey: order.created       # Publish command parameter
message:
  body: '{"event":"OrderCreated","orderId":"O-1001","total":250000}'
  properties:
    contentType: application/json
    contentEncoding: UTF-8
    deliveryMode: PERSISTENT
    messageId: 7c8d2af4-59c6-496a-8939-e506d8a4864b
    correlationId: request-42
    headers:
      tenant-id: shop-vn
      event-version: 1
      trace-id: trace-abc
~~~

This is an **illustrative representation for readability**, not a wire format or a required RabbitMQ YAML structure. On the wire, the body is bytes; standard properties and headers are encoded according to AMQP. The headers field is part of the basic properties set at the protocol level, but it is separated when explaining because it holds application-defined key/value extensions.

## 3. Message Body: Real Data, but the Broker Does Not Understand Its Schema

The body is a byte array. RabbitMQ normally does not parse JSON, XML, or objects inside the body when routing through direct/topic/fanout exchanges. Converting objects to bytes and vice versa is the responsibility of the producer, consumer, or MessageConverter.

Common formats:

- **JSON:** easy to inspect, popular in polyglot integration systems; requires agreement on schema, data types, and encoding.
- **Text:** useful for simple messages but hard to evolve structurally.
- **Protobuf/Avro or custom bytes:** can be compact and support dedicated schemas, but the consumer must know how to decode them.

Example JSON body:

~~~json
{
  "event": "OrderCreated",
  "orderId": "O-1001",
  "customerId": "C-27",
  "total": 250000,
  "currency": "VND"
}
~~~

The message carries the bytes of the JSON above, not directly a Java object usable in any runtime. If the producer uses UTF-8, the consumer must also decode accordingly. Do not assume the body is always UTF-8 just because the RabbitMQ management UI displays it like text.

**contentType** and **contentEncoding** describe how to interpret the body, but setting these two properties does not automatically convert an object to JSON. For instance, declaring contentType as application/json when the actual body is a Java serialized object will break the consumer and violate the data contract.

### What Should the Body Contain?

The body should contain the business data needed for the consumer to perform an action: order ID, event type, amount, status, or a reference path to large data. For an event, prefer a self-contained payload with a clear schema. Do not transfer secrets, unnecessary personal information, or bloated object graphs merely because sending a message is convenient.

If a field determines the **business meaning** of the event or is required for processing and persistence, it usually belongs in the body. If a field primarily serves cross-service metadata, observability, or general policy, headers/properties may be more appropriate. This is a design convention, not a hard AMQP restriction.

## 4. Standard Properties: Standardized Metadata

AMQP 0-9-1 defines a set of basic properties. In Spring AMQP, you work with them through the **org.springframework.amqp.core.MessageProperties** class.

| Property | Meaning | Usage and notes |
|---|---|---|
| **contentType** | Body content type | Typically application/json, text/plain, application/octet-stream; useful for converters |
| **contentEncoding** | Content encoding | E.g., UTF-8 for text/JSON; both sides must agree on the convention |
| **deliveryMode** | Message delivery mode | NON_PERSISTENT or PERSISTENT; only one factor in durability |
| **messageId** | Producer-assigned identifier | Useful for logging, tracing, and application-level deduplication; the broker does not automatically enforce uniqueness |
| **correlationId** | Key linking a message to a workflow/request | Commonly used for request/reply or steps in the same business transaction |
| **replyTo** | Where to send responses in request/reply | Can be a queue or reply address used by RPC; does not guarantee a reply will arrive |
| **timestamp** | Timestamp provided by the publisher | Should not be treated as when the broker received or processed the message |
| **type** | Message classification label | Can assist consumer dispatch logic, though direct/topic exchanges do not route on this field automatically |
| **appId** | Publishing application identifier | Useful for observability and reconciliation |
| **priority** | Message priority | Effective only when the queue supports priorities, e.g., with x-max-priority |
| **expiration** | Per-message TTL | Numeric string in milliseconds, e.g., "60000"; distinct from a request timeout |
| **userId** | Publisher identity | RabbitMQ can validate userId against the connection account; do not set arbitrarily |
| **headers** | Extensible key/value table | Holds application headers and possibly headers added by the framework/broker |

Some rarely used properties like clusterId exist for historical compatibility. Do not build new business contracts on top of them.

### 4.1. contentType Is Not a Message Converter

With Spring AMQP:

- **RabbitTemplate.send(...)** sends a Message object that already contains body bytes and MessageProperties.
- **RabbitTemplate.convertAndSend(...)** converts an object to a Message via the configured MessageConverter, then sends it.
- **@RabbitListener** can receive a raw Message or a converted parameter depending on listener/converter configuration and the method parameter type.

When using the default SimpleMessageConverter, behavior for String, byte[], and Serializable differs from configuring a JSON converter. Therefore, do not assume that calling convertAndSend on a POJO produces JSON. A system using JSON must configure the corresponding converter or serialize explicitly.

### 4.2. deliveryMode Does Not Mean "Successfully Delivered"

PERSISTENT asks the broker to store the message using an appropriate durable mechanism, but it does not replace other conditions. To design for survival across broker failures, you must also consider queue type and durability, topology, publisher confirms, replication, and operational policies.

Additionally:

- **Publisher confirm** confirms the broker's acceptance/handling of a publish under the confirm mechanism; it does not prove the consumer ran its business logic.
- **Consumer acknowledgement** relates to the consumer confirming that a delivery was processed; it is independent of messageId and deliveryMode.
- **MessageId** does not provide exactly-once delivery; consumers should still implement idempotent processing whenever redelivery is possible.

### 4.3. expiration and priority Have Conditions

The expiration property is expressed as a string in milliseconds, such as "30000" for a 30-second TTL. A queue can also specify TTL via x-message-ttl; if both apply, the smaller limit determines the effective lifetime. Whether an expired message is discarded or dead-lettered also depends on queue state and dead-letter policy.

Priority is only effective if the queue is configured to support priorities. Setting priority=9 does not force an ordinary queue to reorder messages, nor does it guarantee completion order when multiple consumers exist.

## 5. Application Headers: Extended Metadata and Contract Conventions

Headers are a **key/value** table at the message level. Unlike the body, headers are typically small pieces of data used by the consumer to decide processing policy or by the broker to route via a headers exchange. The headers field accepts types supported by the AMQP field table, such as strings, booleans, numeric types, bytes, timestamps, arrays, and nested tables; do not assume a value can be an arbitrary Java object.

Example convention for an event system:

| Header | Example | Meaning |
|---|---|---|
| **tenant-id** | shop-vn | Application data/tenant partition |
| **event-version** | 1 | Event schema version agreed upon by services |
| **trace-id** | trace-abc | Correlates logs/traces across components |
| **source-system** | checkout-service | Publishing origin for diagnostics |
| **region** | vn | Used as a processing criterion or for headers exchange routing |

Use consistent header names, document the type and semantics of each key, and plan for missing headers. For example, if event-version is a Number, do not assume upon receipt that it is definitely the String "1"; depending on the producer/converter, the runtime type may vary among numeric types.

### 5.1. Which Headers Does a Headers Exchange Actually Read?

A **direct exchange** matches the routing key against the binding key; a **topic exchange** matches routing key patterns; a **fanout exchange** broadcasts to all bound queues. These exchanges do not automatically treat a custom header named event-type or tenant-id as a routing key.

In contrast, a **headers exchange** matches header fields against binding arguments. For example:

~~~text
Message headers:
  region = "vn"
  channel = "mobile"

Binding of queue A to headers exchange:
  x-match = "all"
  region = "vn"
  channel = "mobile"

=> Message matches queue A's binding.
~~~

In this example, x-match is a **binding argument** specifying how to match (all/any), not an application header that the publisher must attach to the message. Choosing which exchange to use is a topology design decision; headers do not replace routing keys for direct/topic exchanges.

### 5.2. Distinguishing Application Headers from System Headers

RabbitMQ may add headers such as **x-death** when a message is dead-lettered; Spring AMQP or a JSON converter may also use dedicated metadata headers to describe object types. These are not necessarily part of the business contract you own.

Avoid naming collisions with reserved broker/framework headers; do not spoof x-death to record retry counts. A custom header like retry-attempt is just application-managed data and does not make the broker retry automatically. When relying on dead-letter metadata, understand the actual mechanism and data the broker provides.

## 6. Hands-On: Sending and Receiving Messages with Body, Properties, and Headers

The following example uses **Spring Boot + spring-boot-starter-amqp**, a running RabbitMQ instance, and Jackson ObjectMapper on the classpath. We want to publish an OrderCreated event, keep a clear JSON body, attach tracing metadata, and receive it via a listener. The code focuses on metadata; a real application also needs connection settings, error handling, and business logic.

### 6.1. Declaring Exchange, Queue, and Binding

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderRabbitConfiguration {

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange("orders.events", true, false);
    }

    @Bean
    Queue ordersCreatedQueue() {
        return QueueBuilder.durable("orders.created.q").build();
    }

    @Bean
    Binding ordersCreatedBinding(Queue ordersCreatedQueue,
                                 DirectExchange ordersExchange) {
        return BindingBuilder.bind(ordersCreatedQueue)
                .to(ordersExchange)
                .with("order.created");
    }
}
~~~

The exchange and queue are declared durable, and the direct binding uses the routing key order.created. These belong to the topology; they are not stored inside each message's body or application headers.

### 6.2. Publisher Using RabbitTemplate.send(...)

Here we explicitly serialize JSON and build MessageProperties to see exactly what goes into the body and what goes into metadata.

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;
    private final ObjectMapper objectMapper;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate,
                               ObjectMapper objectMapper) {
        this.rabbitTemplate = rabbitTemplate;
        this.objectMapper = objectMapper;
    }

    public void publishOrderCreated(String orderId, String tenantId)
            throws JsonProcessingException {
        Map<String, Object> event = Map.of(
                "event", "OrderCreated",
                "orderId", orderId
        );
        byte[] body = objectMapper.writeValueAsBytes(event);

        MessageProperties properties = new MessageProperties();
        properties.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        properties.setContentEncoding(StandardCharsets.UTF_8.name());
        properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        properties.setMessageId(UUID.randomUUID().toString());
        properties.setCorrelationId(orderId);
        properties.setHeader("tenant-id", tenantId);
        properties.setHeader("event-version", 1);
        properties.setHeader("source-system", "checkout-service");

        Message message = new Message(body, properties);
        rabbitTemplate.send("orders.events", "order.created", message);
    }
}
~~~

Read the code in three groups:

1. **Body:** the body variable holds the JSON bytes produced by ObjectMapper.
2. **Properties and headers:** messageId, correlationId, contentType, deliveryMode, and custom headers live in MessageProperties.
3. **Routing:** "orders.events" and "order.created" are arguments passed to RabbitTemplate.send; the broker uses them to locate the queue.

This is a one-way message send. A return from send is not confirmation that the consumer's business logic ran. To detect rejected publishes, unroutable messages, or delivery errors, separately configure publisher confirms/returns and corresponding handlers.

### 6.3. Consumer Receiving a Raw Message with @RabbitListener

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.io.IOException;

@Component
public class OrderCreatedListener {
    private final ObjectMapper objectMapper;

    public OrderCreatedListener(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    @RabbitListener(queues = "orders.created.q")
    public void onMessage(Message message) throws IOException {
        MessageProperties props = message.getMessageProperties();

        if (!MessageProperties.CONTENT_TYPE_JSON.equals(props.getContentType())) {
            throw new IllegalArgumentException("Unexpected content type");
        }

        Object tenantHeader = props.getHeaders().get("tenant-id");
        if (!(tenantHeader instanceof String)
                || ((String) tenantHeader).isBlank()) {
            throw new IllegalArgumentException("Missing tenant-id");
        }

        Object versionHeader = props.getHeaders().get("event-version");
        if (!(versionHeader instanceof Number)
                || ((Number) versionHeader).intValue() != 1) {
            throw new IllegalArgumentException("Unsupported event-version");
        }

        JsonNode payload = objectMapper.readTree(message.getBody());
        String orderId = payload.path("orderId").asText();
        if (orderId.isBlank()) {
            throw new IllegalArgumentException("Missing orderId");
        }

        // Replace with business logic capable of handling duplicates safely.
        System.out.printf("orderId=%s, tenant=%s, messageId=%s%n",
                orderId, tenantHeader, props.getMessageId());
    }
}
~~~

With a raw Message, the consumer checks contentType, headers, and body schema itself. In an application using typed listeners, Spring AMQP can convert the message into a String/POJO if the converter and configuration match. Receiving a POJO is convenient, though it does not eliminate the need for schema validation and version management.

**Note on the example:** to clearly show metadata boundaries, the listener reads the body directly with ObjectMapper. Any exception in the listener must be connected to an appropriate retry, requeue, and dead-letter policy. Continuously requeuing a message with an invalid schema can trap the system in an endless loop without progress.

### 6.4. When to Use convertAndSend(...)?

If a consistent JSON converter is configured between publisher and listener, you can send an object and add headers via a MessagePostProcessor:

~~~java
rabbitTemplate.convertAndSend(
        "orders.events",
        "order.created",
        orderCreatedEvent,
        message -> {
            message.getMessageProperties().setHeader("event-version", 1);
            message.getMessageProperties().setHeader("tenant-id", tenantId);
            return message;
        }
);
~~~

In this snippet, orderCreatedEvent and tenantId are data already present in the application. The generated body depends on the MessageConverter configured on RabbitTemplate. Inspect the actual bytes, contentType, and type headers emitted by the converter, especially when producer and consumer use different framework versions or languages.

## 7. Metadata Commonly Misunderstood When Receiving Messages

Spring AMQP's MessageProperties includes additional information populated on the **consumer side**, such as:

| Received metadata | Correct interpretation |
|---|---|
| **receivedExchange** | The exchange RabbitMQ reported for the received delivery |
| **receivedRoutingKey** | The routing key of the received delivery |
| **consumerQueue** | The queue from which the listener is consuming the message |
| **deliveryTag** | Channel-scoped delivery identifier used for ack/nack on that channel |
| **redelivered** | Flag from the broker indicating the message may have been delivered previously; not an exact processing attempt count |

Do not use deliveryTag as a business event ID because it is tied to a channel/delivery and is not stable across redeliveries. Do not use redelivered=false to conclude with certainty that "no consumer has ever seen this message," and do not treat redelivered=true as a retry counter. For business uniqueness, define an explicit idempotency key—usually an event ID in the body or a producer-generated messageId with a stability guarantee.

### MessageId or correlationId?

- **messageId** answers "which specific message/event is this?". A generated event should keep a stable ID if intentionally replayed.
- **correlationId** answers "which request/interaction flow does this message belong to?". One request may involve multiple messages sharing the same correlationId.
- **trace-id header** answers "which distributed operations belong to the same observability trace?". It may equal or differ from correlationId depending on tracing design.

For example, order O-1001 has three events: OrderCreated, PaymentAuthorized, and ShipmentScheduled. The three events have **different messageIds** but can share correlationId=O-1001; a trace-id can link processing steps across services. Do not conflate these three concepts.

## 8. Designing an Evolvable Message Contract

A message contract needs to describe both the body and metadata; do not just share a Java class between producer and consumer. A minimal contract for OrderCreated might include:

~~~yaml
eventName: OrderCreated
schemaVersion: 1
contentType: application/json
contentEncoding: UTF-8
routing:
  exchange: orders.events
  routingKey: order.created
requiredHeaders:
  tenant-id: string
  event-version: integer
body:
  event: string
  orderId: string
optionalProperties:
  messageId: unique-event-id
  correlationId: workflow-id
~~~

This is an illustrative internal contract template, not a Spring Boot configuration file. Clearly define required fields, fallback semantics when missing, schema version, and how consumers ignore unrecognized fields.

Key principles:

1. **Version contracts explicitly.** If event-version changes from 1 to 2, consumers must know whether it is compatible or requires different handling. Never silently change field semantics.
2. **Avoid tight coupling to Java types.** Some converters emit framework type headers; cross-language systems should prefer agreed-upon schemas and wire types.
3. **Keep metadata small.** The message body or an appropriate data store is where large payloads belong; oversized headers increase bandwidth, memory, and processing complexity.
4. **Never trust producer metadata unconditionally.** tenant-id, role, region, and identity fields must be validated against connection permissions and business context. A header by itself does not provide authentication or authorization.
5. **Standardize tracing.** Log appropriate IDs, govern how trace context is propagated, and avoid logging entire bodies and headers when they contain sensitive data.

## 9. Connections to Routing, Retry, Dead-Lettering, and Reliability

| Scenario | Relevant metadata | What metadata does **not** do automatically |
|---|---|---|
| Send OrderCreated to the right queue | exchange + routing key + binding; sometimes headers exchange | Does not automatically create bindings or queues |
| Send JSON between two microservices | body + contentType + contentEncoding + schema version | Does not automatically validate JSON |
| Track a workflow | messageId, correlationId, trace-id | Does not guarantee no duplicate messages |
| Persist messages across restarts | deliveryMode and durable queue/topology along with broker mechanisms | Does not replace publisher confirms |
| Expire a message | expiration or queue TTL | Not a business processing timeout |
| Route failed messages to DLQ | DLX/DLQ policy/arguments, ack/nack/reject, dead-letter metadata | A custom retry-attempt header does not make the broker retry |
| Send a request and receive a reply | replyTo + correlationId and RPC/reply consumer | Does not guarantee the response is processed successfully |

In a reliable asynchronous processing flow, metadata is only an **input** to the system's strategy. For example, when a listener encounters a payload error:

~~~mermaid
flowchart TD
    A["Receive delivery"] --> B{"Body / headers valid?"}
    B -->|Yes| C["Execute idempotent business logic"]
    C --> D["Ack per listener config"]
    B -->|No| E["Apply error policy"]
    E --> F["Reject/nack, retry, or DLQ<br/>per actual configuration"]
~~~

Whether an exception leads to retry, requeue, or dead-letter depends on the listener container, error handler, and broker configuration. There is no rule that "throwing an exception always sends to DLQ." When designing retries, distinguish transient errors (e.g., an unavailable downstream service) from permanent errors (e.g., an invalid schema).

## 10. Hands-On Exercises and Self-Check

**Exercise A — Classify fields.** Given orderId=O-1001, routingKey=order.created, tenant-id=shop-vn, contentType=application/json, and messageId=evt-001, identify which field belongs to the body, standard properties, application headers, and publish envelope. Expected result: orderId in body; contentType and messageId in properties; tenant-id in headers; routingKey in envelope.

**Exercise B — Test the consumer.** Use the publisher from section 6 to send an event and inspect the output in the listener. Next, change contentType to text/plain while keeping the JSON body. The sample listener will reject it before parsing, demonstrating that a converter or consumer needs an accurate content contract. Restore contentType after testing.

**Exercise C — Test schema versioning.** Change event-version from 1 to 2. The sample consumer will reject it because it only accepts version 1. Propose a way to support both versions without breaking payload semantics.

**Exercise D — Verify routing.** Keep the body/properties/headers unchanged, but change the routing key from order.created to order.updated. With a topology that only has the order.created binding, the message no longer matches the existing binding. Look into publisher returns/mandatory to detect unroutable messages instead of inferring success from a send call that does not throw.

**Exercise E — Analyze redelivery.** Suppose the consumer wrote data to the database but crashed before acking, so the broker may redeliver the message. Identify which field to use for idempotency checks and explain why deliveryTag must not be used as a business identifier.

## 11. Key Takeaways for Spring AMQP Implementation

- **The body holds business data bytes.** Agree on schema and encoding; contentType does not perform serialization.
- **Properties are standard metadata.** Use messageId, correlationId, deliveryMode, expiration, and replyTo for their intended purposes and understand each field's limits.
- **Application headers are extensible key/value pairs.** Use them for context, versioning, tracing, or headers exchange criteria; govern names, types, and compatibility.
- **Exchange and routing key drive routing.** They are passed to the publish command; direct/topic exchanges do not automatically route on arbitrary headers.
- **RabbitTemplate.send sends a Message that already has bytes; convertAndSend uses a MessageConverter.** @RabbitListener can receive a Message or a converted type.
- **Metadata does not replace reliability mechanisms.** Publisher confirms, consumer acks, retries, DLQs, durable topology, and idempotency must be designed explicitly.

Once you know whether a field belongs to the body, properties, headers, or publish envelope, you will read messages in the RabbitMQ Management UI much more easily, debug routing issues faster, and write Spring AMQP consumers that are less tightly coupled to producer details.
