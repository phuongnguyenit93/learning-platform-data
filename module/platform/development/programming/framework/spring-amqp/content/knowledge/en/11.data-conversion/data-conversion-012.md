# JSON Interoperability with Non-Spring Producers or Consumers

When a **Spring AMQP** application exchanges messages with systems written in Node.js, Python, Go, or any non-Spring platform, both sides **do not share Java classes, Jackson annotations, or Spring-specific headers**. They only see an AMQP message composed of a **byte body**, **message properties**, and **headers**, forwarded by RabbitMQ through exchanges, bindings, and queues.

Therefore, for safe JSON exchange, what matters is not merely "whether a JSON converter is enabled," but that **both sides agree on the same data contract (wire contract)**: UTF-8, content type, JSON structure, data types, schema version, event identifiers, error reporting, and processing acknowledgements.

This lesson belongs to the **Data Conversion** chapter of the **SPRING_AMQP** module. We will pair `RabbitTemplate` and `@RabbitListener` with a **non-Spring Node.js** producer and consumer to practice both directions. The closing sections connect this to publisher confirms, acknowledgements, retries, dead-lettering, transactions, and observability to build reliable asynchronous flows.

## 1. Objectives

After this lesson, you will be able to:

1. Distinguish the **JSON body**, **AMQP properties**, **headers**, and **routing keys**.
2. Design a JSON contract independent of programming languages and Java type headers.
3. Configure a JSON `MessageConverter` on `RabbitTemplate` and `@RabbitListener`.
4. Exchange data from a **Node.js producer → Spring AMQP consumer** without Node.js needing to send `__TypeId__`.
5. Exchange data from a **Spring AMQP producer → Node.js consumer** without Node.js needing to understand Java classes.
6. Troubleshoot common issues: wrong `content_type`, UTF-8 mismatches, double encoding, renamed fields, large integers, incompatible versions, unroutable messages, and poison messages.
7. Explain the boundaries of publisher confirms, consumer acks, retries/DLQ, and idempotency when operating cross-language systems.

## 2. What Actually Travels on the Wire?

At the AMQP 0-9-1 layer, RabbitMQ transports **message body bytes** alongside **message properties**. Some metadata is set by the producer; the broker also attaches delivery-specific metadata for each delivery to a consumer.

~~~mermaid
flowchart LR
    N["Node.js producer<br/>amqplib"] -->|"UTF-8 JSON body<br/>content_type=application/json"| X["Direct exchange<br/>interop.events"]
    X -->|"routing key order.created"| S["Queue<br/>interop.orders.spring"]
    X -->|"routing key order.created"| J["Queue<br/>interop.orders.node"]
    S --> L["@RabbitListener<br/>Spring AMQP"]
    J --> C["Node.js consumer<br/>JSON.parse"]
    SP["Spring producer<br/>RabbitTemplate"] -->|"UTF-8 JSON body"| X
~~~

| Message Part | Example | Who Uses It? |
|---|---|---|
| **Body** | `{"eventId":"evt-1001","orderId":"ORD-1001"}` as UTF-8 bytes | Each side's JSON parser/serializer |
| **`content_type`** (AMQP property) | `application/json` | Declares payload format; JSON converters can inspect it |
| **`content_encoding`** (AMQP property) | `utf-8` | Hints how to decode bytes into text |
| **`message_id`** (AMQP property) | `evt-1001` | Tracing and contract-level deduplication support |
| **Headers** (AMQP field table) | `event-type=order.created`, `schema-version=1` | Supplemental metadata, filtering, or routing with headers exchanges |
| **Exchange + routing key** | `interop.events` + `order.created` | RabbitMQ evaluates bindings to deliver messages to queues |
| **Delivery metadata** | delivery tag, redelivered, consumer tag | Used by the consumer to settle/observe a delivery; not inside the JSON body |

`content_type` **does not make JSON automatically valid**: a producer can declare `application/json` while sending unparseable bytes. Conversely, a valid JSON payload lacking the expected content type may not be recognized by a converter depending on library settings.

Cross-language interoperability means producer and consumer agree on **the bytes on the wire**. Never send Java objects serialized via `ObjectOutputStream` expecting Node.js to decode them, and never make a Java class name a mandatory part of an external contract.

## 3. Design the JSON Contract Before Writing the Converter

Example `OrderCreated` event using a clear JSON object:

~~~json
{
  "schemaVersion": 1,
  "eventId": "evt-1001",
  "orderId": "ORD-1001",
  "occurredAt": "2026-11-26T08:00:00Z",
  "amountMinorUnits": "125000",
  "currency": "VND"
}
~~~

### Rules for a Cross-Language Contract

| Rule | Rationale | Example |
|---|---|---|
| UTF-8, top-level JSON object | Easy for every platform to decode uniformly | Body is UTF-8 bytes of `{"eventId":"..."}` |
| Stable, case-sensitive field names | JSON keys are case-sensitive | `orderId` is not automatically equivalent to `order_id` |
| Explicit integer `schemaVersion` | Enables controlled contract upgrades | `1`, not ambiguous `"1"` |
| Stable `eventId` across retries | Enables consumer duplicate detection | `evt-1001` preserved across publish retries |
| ISO 8601 timestamps with timezone | Prevents timezone/format drift | `2026-11-26T08:00:00Z` |
| Agreed representation for money and big integers | JavaScript `Number` loses precision on huge integers | `amountMinorUnits` as a decimal string; validate before math |
| Deliberately compatible new fields | Older consumers may not know new fields | Add optional fields with clear defaults/ignore-unknown policy |
| Never assume Java class names are the schema | Node.js/Python has no knowledge of JVM packages | Contract is JSON + version, not `com.example.OrderCreated` |

**Why is `amountMinorUnits` a string?** If an event carries integers exceeding JavaScript `Number`'s safe precision (2^53 − 1), parsing large JSON numbers into `Number` silently drops digits. Use JSON numbers only when both sides guarantee values stay within safe bounds, or standardize on decimal strings parsed into `BigDecimal`/`BigInt` when needed.

Messages traveling through RabbitMQ are typically **events**, not synchronous RPC calls. Never assume that because a client finished publishing, a business operation has completed; maintain separate business state, tracing, and acknowledgements.

### Distinguishing JSON Fields from AMQP Headers

~~~text
AMQP message
├─ body: UTF-8 JSON {"schemaVersion":1, "eventId":"evt-1001", ...}
├─ properties
│  ├─ content_type: "application/json"
│  ├─ content_encoding: "utf-8"
│  ├─ message_id: "evt-1001"
│  └─ delivery_mode: persistent
└─ headers
   ├─ event-type: "order.created"
   └─ schema-version: 1
~~~

Body and headers may repeat certain metadata for different purposes. If `schemaVersion` is stored in both places, **define the source of truth explicitly and check consistency** rather than blindly trusting one side. In this example, the consumer treats `schemaVersion` inside the **body** as the contract version.

## 4. Setting Up RabbitMQ and the Spring Application

### 4.1. Broker and Connection Details

In a lab environment, you can run RabbitMQ with Management:

~~~bash
docker run -d --name rabbitmq-interop-lab -p 127.0.0.1:5672:5672 -p 127.0.0.1:15672:15672 -e RABBITMQ_DEFAULT_USER=lab -e RABBITMQ_DEFAULT_PASS=lab123456 rabbitmq:4-management
~~~

RabbitMQ serves AMQP on port **5672**; Management is typically accessible at **http://localhost:15672**. The `lab/lab123456` credentials are strictly for local learning. If RabbitMQ is already running on those ports, reuse the existing broker or remap ports instead of starting two containers on the same port. In production deployments, use secrets, TLS, least-privilege vhost permissions, and keep Management private.

### 4.2. Dependencies and Converter Version

The Java examples below target **Spring Boot 3.x / Spring AMQP 3.x**, Java 17+, and **Jackson 2**:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-json</artifactId>
    </dependency>
</dependencies>
~~~

On the **Spring AMQP 3.x** line, the converter shown is `Jackson2JsonMessageConverter`. Newer Spring AMQP lines using Jackson 3 provide **`JacksonJsonMessageConverter`** with matching mappers and imports. **Do not mix Jackson 2 and Jackson 3 APIs across version branches**; choose the converter matching your project's actual framework version before copying configuration.

`src/main/resources/application.yml`:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: lab
    password: lab123456
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
~~~

`default-requeue-rejected: false` in the lab prevents listener errors from **requeuing infinitely** under default rejection handling. The topology below declares a dead-letter exchange (DLX) for the queues. In production, design bounded retries with backoff and classify transient vs. data errors before applying a blanket policy.

## 5. Shared Topology for Multi-Platform Producers and Consumers

We use **DirectExchange** `interop.events` and routing key `order.created`. Two queues bind with this key:

- `interop.orders.spring` consumed by the Spring consumer.
- `interop.orders.node` consumed by the Node.js consumer.

Because these are **two distinct queues**, every publish matching the binding delivers a copy to each queue. If both consumers read from **one** queue, they share work instead of each receiving every message.

Add `interop.dlx` and `interop.invalid` to isolate rejected, non-requeued messages:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class InteropTopology {

    @Bean
    DirectExchange interopEventsExchange() {
        return new DirectExchange("interop.events", true, false);
    }

    @Bean
    DirectExchange interopDlx() {
        return new DirectExchange("interop.dlx", true, false);
    }

    @Bean
    Queue springQueue() {
        return QueueBuilder.durable("interop.orders.spring")
                .deadLetterExchange("interop.dlx")
                .deadLetterRoutingKey("invalid")
                .build();
    }

    @Bean
    Queue nodeQueue() {
        return QueueBuilder.durable("interop.orders.node")
                .deadLetterExchange("interop.dlx")
                .deadLetterRoutingKey("invalid")
                .build();
    }

    @Bean
    Queue invalidQueue() {
        return QueueBuilder.durable("interop.invalid").build();
    }

    @Bean
    Binding springBinding(
            @Qualifier("springQueue") Queue queue,
            @Qualifier("interopEventsExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with("order.created");
    }

    @Bean
    Binding nodeBinding(
            @Qualifier("nodeQueue") Queue queue,
            @Qualifier("interopEventsExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with("order.created");
    }

    @Bean
    Binding invalidBinding(
            @Qualifier("invalidQueue") Queue queue,
            @Qualifier("interopDlx") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with("invalid");
    }
}
~~~

Spring AMQP can declare exchanges, queues, and bindings via `RabbitAdmin` when the application connects. **Start the Spring application first** so the topology exists before running the Node.js scripts. Once a queue is created, do not redeclare it with differing arguments (especially DLX), as RabbitMQ will raise **inequivalent arg** errors and close the channel.

## 6. Node.js Producer → Spring AMQP Consumer

### 6.1. Spring Deserialization from JSON into a Concrete DTO

When `@RabbitListener` accepts a parameter with a concrete type, Spring AMQP's Jackson converter can use that type as the **inferred target type**. Thus, **a non-Spring producer does not need to know Java class names or send `__TypeId__`** just for the listener to receive a concrete record.

Declare the converter for Spring Boot 3.x / Spring AMQP 3.x:

~~~java
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class InteropJsonConfig {

    @Bean
    MessageConverter amqpJsonMessageConverter() {
        return new Jackson2JsonMessageConverter();
    }
}
~~~

In standard Spring Boot auto-configured apps, the AMQP `MessageConverter` bean applies to `RabbitTemplate` and the listener container factory. If you manually define a custom `RabbitTemplate` or `SimpleRabbitListenerContainerFactory`, **attach the converter explicitly to the bean actually in use**; merely having a converter bean in the context is not enough if a custom factory ignores it.

Define the DTO:

~~~java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public record OrderCreated(
        int schemaVersion,
        String eventId,
        String orderId,
        String occurredAt,
        String amountMinorUnits,
        String currency) {
}
~~~

`@JsonIgnoreProperties(ignoreUnknown = true)` lets older consumers **ignore additional fields** emitted by newer producers when allowed by the contract. It **does not replace validation**: missing required fields can still bind as `null` or primitive defaults (such as `int` becoming 0) unless explicitly checked.

Consumer:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class SpringOrderConsumer {
    private static final Logger log =
            LoggerFactory.getLogger(SpringOrderConsumer.class);

    @RabbitListener(queues = "interop.orders.spring")
    public void handle(OrderCreated event) {
        if (event.schemaVersion() != 1
                || event.eventId() == null || event.eventId().isBlank()
                || event.orderId() == null || event.orderId().isBlank()) {
            throw new IllegalArgumentException("Unsupported/invalid event");
        }

        // In production: validate remaining fields and
        // process idempotently by event.eventId() before ACK.
        log.info("Spring received eventId={}, orderId={}, currency={}",
                event.eventId(), event.orderId(), event.currency());
    }
}
~~~

With `acknowledge-mode: auto` on the **Spring AMQP listener container**, messages are typically ACKed **after the listener returns cleanly**. When the listener throws an exception, reject/requeue/dead-letter behavior depends on configuration; do not confuse this with AMQP's `noAck=true`.

### 6.2. Node.js Sending JSON Without Spring Type Headers

Put this code in `node-producer.cjs` in a Node.js test project and install `amqplib` via `npm install amqplib`. Run `node node-producer.cjs` after the Spring app declares the topology.

~~~javascript
const amqp = require("amqplib");
const { randomUUID } = require("node:crypto");

async function main() {
  const connection =
      await amqp.connect("amqp://lab:lab123456@localhost:5672");
  const channel = await connection.createConfirmChannel();
  let returned = false;

  channel.on("return", (msg) => {
    returned = true;
    console.error("Unroutable:", msg.fields.routingKey);
  });

  try {
    const event = {
      schemaVersion: 1,
      eventId: randomUUID(),
      orderId: "ORD-NODE-1001",
      occurredAt: new Date().toISOString(),
      amountMinorUnits: "125000",
      currency: "VND"
    };

    const body = Buffer.from(JSON.stringify(event), "utf8");

    const writable = channel.publish(
      "interop.events",
      "order.created",
      body,
      {
        contentType: "application/json",
        contentEncoding: "utf-8",
        deliveryMode: 2,
        messageId: event.eventId,
        headers: {
          "event-type": "order.created",
          "schema-version": event.schemaVersion
        },
        mandatory: true
      }
    );

    if (!writable) {
      console.warn("Publish buffer full: handle backpressure under high load");
    }

    await channel.waitForConfirms();
    if (returned) {
      throw new Error("Broker returned an unroutable message");
    }
    console.log("Broker confirmed publication:", event.eventId);
  } finally {
    await channel.close();
    await connection.close();
  }
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
~~~

Notes:

- `Buffer.from(JSON.stringify(event), "utf8")` produces **real JSON bytes**, not Java object serialization.
- `contentType`, `contentEncoding`, and `messageId` in `amqplib` map to AMQP properties. **Never put `contentType` inside `headers` expecting the JSON converter to read it.**
- `deliveryMode: 2` requests persistent messages; true durability still requires durable queues, publisher confirms, and proper broker settings.
- `createConfirmChannel()` + `waitForConfirms()` confirms broker ACK/NACK at publication level. The `mandatory` flag and `return` event detect messages with no matching queue. In a single-message script, a boolean `returned` suffices; concurrent publishers must **correlate returns/confirms per message**.
- `writable=false` from `channel.publish()` indicates **socket/buffer backpressure**, not a broker NACK. In production, wait for `drain` and throttle publishing rather than merely logging a warning.

When `@RabbitListener` accepts `OrderCreated` per contract, the Spring log displays `ORD-NODE-1001`. Node.js sent no `__TypeId__`, yet the listener deserialized cleanly thanks to **the inferred concrete parameter type** and configured converter.

## 7. Spring AMQP Producer → Node.js Consumer

### 7.1. Standard Approach: `RabbitTemplate.convertAndSend`

With a JSON converter configured, Spring can serialize the DTO:

~~~java
rabbitTemplate.convertAndSend(
        "interop.events", "order.created", orderCreated);
~~~

The wire body is JSON. Some Spring AMQP converters also add headers like **`__TypeId__`** (and container type headers) to support **Spring-to-Spring** type mapping. A Node.js consumer **does not need** and **should not depend on** those Java class names: it only reads the JSON body, content type, and contract.

If the receiver is non-Spring or you want **exact control over bytes/properties** without framework-specific headers, publish a **raw AMQP `Message`** as shown below.

### 7.2. Producer Building Raw JSON Without Java Type Headers

Spring Boot 3.x and Jackson 2:

~~~java
import java.nio.charset.StandardCharsets;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class PortableOrderPublisher {
    private final RabbitTemplate rabbitTemplate;
    private final ObjectMapper objectMapper;

    public PortableOrderPublisher(RabbitTemplate rabbitTemplate,
                                  ObjectMapper objectMapper) {
        this.rabbitTemplate = rabbitTemplate;
        this.objectMapper = objectMapper;
    }

    public void send(OrderCreated event) throws JsonProcessingException {
        byte[] body = objectMapper.writeValueAsBytes(event);

        MessageProperties properties = new MessageProperties();
        properties.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        properties.setContentEncoding(StandardCharsets.UTF_8.name());
        properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        properties.setMessageId(event.eventId());
        properties.setHeader("event-type", "order.created");
        properties.setHeader("schema-version", event.schemaVersion());

        rabbitTemplate.send(
                "interop.events",
                "order.created",
                new Message(body, properties));
    }
}
~~~

`send(exchange, routingKey, Message)` sends the exact bytes and message properties you provide, rather than asking a converter to choose a payload type. `ObjectMapper.writeValueAsBytes` avoids manual JSON string concatenation and double encoding. When receivers only want JSON, this makes **a contract independent of Java type headers** explicit.

To test, invoke `PortableOrderPublisher.send(...)` from an application task or endpoint. Sample event creation:

~~~java
OrderCreated event = new OrderCreated(
        1,
        java.util.UUID.randomUUID().toString(),
        "ORD-SPRING-1001",
        java.time.Instant.now().toString(),
        "125000",
        "VND");

portableOrderPublisher.send(event);
~~~

This snippet illustrates calling from **a bean/component with `PortableOrderPublisher` injected**, not standalone file-level code. If executed at startup, remember that restarting the app emits a fresh event.

### 7.3. Node.js Consumer Using `JSON.parse`

Save as `node-consumer.cjs`, install `amqplib`, and run `node node-consumer.cjs`. Because the topology declares two queues, Node.js consumes only **`interop.orders.node`**, while Spring continues consuming its own queue.

~~~javascript
const amqp = require("amqplib");

async function main() {
  const connection =
      await amqp.connect("amqp://lab:lab123456@localhost:5672");
  const channel = await connection.createChannel();
  await channel.prefetch(5);

  await channel.consume(
    "interop.orders.node",
    async (message) => {
      if (message === null) return;

      try {
        if (message.properties.contentType !== "application/json") {
          throw new Error("Unexpected content type");
        }

        const event = JSON.parse(message.content.toString("utf8"));

        if (event.schemaVersion !== 1 ||
            typeof event.eventId !== "string" ||
            typeof event.orderId !== "string" ||
            typeof event.amountMinorUnits !== "string") {
          throw new Error("Invalid event schema");
        }

        console.log("Node consumer:", event.eventId, event.orderId);

        // Production: persist business outcome and mark eventId as processed
        // durably, per your idempotency strategy, before ACK.
        channel.ack(message);
      } catch (error) {
        console.error("Invalid or failed message:", error);
        // Do not requeue: in the lab topology, message routes to interop.invalid.
        channel.nack(message, false, false);
      }
    },
    { noAck: false }
  );

  console.log("Waiting on interop.orders.node");
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
~~~

Node.js does not need to know that `OrderCreated` is a Java record, nor parse `__TypeId__`. It simply decodes UTF-8, checks `contentType`, and parses JSON per contract. On malformed data, the example calls `nack(requeue=false)`; with the DLX/binding from section 5, the message routes to `interop.invalid` for inspection. In production, **separate permanent data errors from transient errors** instead of sending every transient network/DB error straight to a DLQ on first failure.

One message published to `interop.events` reaches **both queues** because both bindings match. That differs from two competing consumers reading **the same queue**.

## 8. Bidirectional Testing and Observation

Recommended test sequence:

1. Start RabbitMQ, then start the Spring Boot app with `InteropTopology`, converter, and listener.
2. Open **RabbitMQ Management → Exchanges**, verify `interop.events` is `direct` with two bindings under routing key `order.created`.
3. Check **Queues and Streams** for `interop.orders.spring`, `interop.orders.node`, and `interop.invalid`. While the Node consumer is stopped, `interop.orders.node` holds matching messages in **Ready**.
4. Run `node-producer.cjs`. The Spring listener should receive JSON with Node's event ID; a copy also enters Node's queue.
5. Start `node-consumer.cjs` to process queued messages on Node's queue.
6. From the Spring app, call `PortableOrderPublisher.send(...)`. Verify Node and Spring logs show the same `eventId`, processed on **two separate queues**.
7. Intentionally send malformed JSON or an unsupported `schemaVersion`. Inspect error logs and `interop.invalid`. When inspecting payloads via **Get messages** in the UI, note that its ACK/requeue modes alter message state.

| Direction | Producer | Consumer | Expected Outcome |
|---|---|---|---|
| Node → Spring | `JSON.stringify` + `Buffer` + AMQP properties | `@RabbitListener(OrderCreated)` | Spring deserializes DTO without requiring `__TypeId__` from Node |
| Spring → Node | `ObjectMapper.writeValueAsBytes` + `RabbitTemplate.send` | `JSON.parse` on buffer | Node reads object per JSON contract without knowing Java classes |
| Spring → Node (converter) | `RabbitTemplate.convertAndSend` | `JSON.parse` | Node reads body, ignoring Spring-specific type headers if present |
| Malformed JSON message | Any producer | Consumer / error handler | Rejected per policy, optionally dead-lettered; never hot-requeued infinitely |
| Wrong routing key | Any producer | No matching queue | Message may be unroutable; requires publisher returns/metrics to detect |

**Limitation of Management snapshots:** `Ready=0` does not prove a message succeeded in business processing; it might be `Unacked`, already ACKed, dead-lettered to a DLQ, or routed elsewhere. Use `eventId` and producer/consumer logs to trace individual events.

## 9. Common Interoperability Pitfalls

| Symptom | Typical Cause | Resolution |
|---|---|---|
| Spring listener fails to convert body to DTO | JSON converter not configured; active factory ignores it; mismatched content type | Verify `MessageConverter` on `RabbitTemplate` and listener container factory; check AMQP properties |
| Node receives a JSON string instead of an object | `JSON.stringify` was called twice | Stringify exactly once; use `Buffer.from(JSON.stringify(object), "utf8")` |
| Parse failure or garbled characters | Non-UTF-8 encoding, altered bytes, or invalid JSON | Enforce UTF-8 on both sides; inspect raw body bytes/`content_encoding` |
| Java DTO receives `null` or defaults | Field name mismatch, missing fields, or mismatched types | Lock schema and validate required fields; do not rely solely on constructors |
| New field breaks old consumer | Consumer is strict about unknown properties | Define backward compatibility rules; ignore unknown fields when safe |
| Monetary amount or ID digits change in Node | JSON number exceeds safe integer range | Use decimal strings or numbers within safe bounds and proper numeric types |
| Node does not understand `__TypeId__` | It is Spring type metadata, not a universal JSON contract | Ignore Spring type headers in Node; rely on body + `schemaVersion` |
| Java fails to deserialize without `__TypeId__` | Listener lacks an inferred concrete type or type mapper overrides it | Use a concrete DTO listener parameter; if polymorphic, use controlled mapping |
| Spring startup throws `PRECONDITION_FAILED inequivalent arg` | Two clients declared the same queue with differing arguments | Assign topology ownership to one place; align durable, DLX, TTL, and policies |
| Publish succeeds yet consumer receives nothing | Wrong exchange, routing key, binding, vhost, or consumer not running | Check bindings, Ready/Unacked, consumer count; enable `mandatory`/returns |
| Poison message keeps redelivering | Validation/JSON conversion error with unbounded requeue | Classify errors; apply bounded retries, backoff, and DLQ |

### Do Not Use Java Type Headers as an External Contract

`Jackson2JsonMessageConverter` and Spring's type mapping mechanisms can emit headers like **`__TypeId__`**, **`__ContentTypeId__`**, and **`__KeyTypeId__`** to convey Java type details for Spring-to-Spring messaging. A non-Spring publisher **does not have to emit those headers** when the consumer has an inferable target type.

When consuming external messages, **never blindly trust class names supplied in sender headers** and never open `trustedPackages` wide just to "quick-fix" a conversion error. If polymorphism is genuinely needed, build a **controlled registry mapping allowed event types** to vetted DTOs, validate schemas/versions, and constrain instantiable types.

## 10. Versioning and Contract Testing

A durable schema cannot rely only on deserializing cleanly today. Establish controlled evolution rules:

| Change | Potential Impact | Strategy |
|---|---|---|
| Add optional field | Strict old consumer may reject unknown field | Allow ignoring unknown fields where appropriate; define clear defaults |
| Rename `orderId` to `id` | Old consumer misses required field | Keep old name or support dual fields/versioned migration path |
| Change `amountMinorUnits` from string to number | Precision loss or type errors on both sides | Avoid changing types within the same version; migrate deliberately with tests |
| Change semantics of an enum/string | Consumer misbehaves despite valid JSON parse | Version the contract and validate unknown values |
| Add required field | Old producer cannot supply it | Provide controlled defaults or release a new version |
| Change nested structure | Deserialization may fail | Introduce a new contract version; consumers support both during rollout |

Write **contract tests** verifying real JSON bytes rather than testing only Java objects through the same mapper:

1. Fixtures produced by the **Node producer** must deserialize in the **Spring listener** with all required fields populated.
2. Fixtures produced by the **Spring producer** must `JSON.parse` cleanly in the **Node consumer** without requiring Java-specific headers.
3. Test missing `eventId`, wrong `schemaVersion` types, malformed timestamps, added fields, Unicode strings, and huge numbers.
4. Verify invalid JSON payloads follow a clean error path without infinite requeuing.
5. Verify wrong routing keys are caught via publisher returns or monitoring, rather than treated as successes simply because send returned.

When upgrading producers before consumers or vice versa, follow **expand → migrate → contract**: add new compatible fields first, roll out consumers/producers gradually, and remove deprecated fields only after verifying no side relies on them. Carrying `schemaVersion` inside the payload lets every platform identify versions without Spring coupling.

## 11. Reliability and Security When Processing External JSON

### 11.1. Successful Publish Is Not Successful Consumption

~~~mermaid
sequenceDiagram
    autonumber
    participant P as Producer
    participant B as RabbitMQ broker
    participant C as Consumer
    P->>B: Publish JSON event
    B-->>P: Publisher confirm ACK/NACK
    Note over P,B: Publisher ACK does not mean consumer processed it
    B->>C: Deliver message
    C->>C: Validate, idempotency, business commit
    C-->>B: Consumer ACK or NACK
~~~

Distinguish clearly:

- **Publisher confirm:** the broker acknowledges publication at the publish protocol level; does not prove the listener finished business processing.
- **Publisher return:** with `mandatory`/returns enabled, the producer learns a message lacked a destination queue; the broker can still ACK an unroutable publication.
- **Consumer acknowledgement:** the consumer confirms delivery receipt/handling per mode; does not automatically turn a DB update and RabbitMQ into a single atomic transaction.
- **Business outcome:** state persisted and verified in the consumer's system. That is the only signal confirming an order was actually processed.

### 11.2. Preventing Lost and Duplicate Events

When a Node or Spring producer times out waiting for a publisher confirm, the message **may already have entered the queue even though the producer missed the ACK**. Retrying can create duplicates. Consumers on both sides should enforce **idempotency** keyed by `eventId`: record and check processed events in durable storage using unique constraints or proper business transactions. `redelivered=false` never proves an event is brand new.

When DB writes and message publishing must stay consistent, Spring services can use a **transactional outbox**: persist the business entity and outbox event in one DB transaction, then let a publisher send and update status upon confirm/return. That differs from enabling standalone AMQP transactions.

### 11.3. External Partner JSON Is Untrusted Input

- Enforce sensible limits on message size and nesting depth; huge or deeply nested JSON can exhaust memory and CPU.
- Validate schemas, required fields, ID lengths/formats, monetary values, timestamps, and enum states **before** producing side effects.
- Never deserialize arbitrary Java classes from sender-controlled type headers.
- Never dump full sensitive payloads into logs; log `eventId`, `schemaVersion`, queue, error category, and correlation ID instead.
- Scope least-privilege publish/consume permissions per RabbitMQ vhost/exchange/queue; use TLS and proper secrets in real environments.
- Separate **poison messages** (malformed JSON/schema, normally do not requeue) from transient infrastructure failures (bounded retries with backoff).

A DLQ is a channel for **controlled investigation and replay**, not an infinite dumping ground for failed messages. If a Node.js or Spring consumer rejects a message without requeuing on a queue lacking a DLX, the message may be discarded. Verify DLX and policies during integration testing.

## 12. Hands-On Exercises

**Exercise A — Node without Spring type headers.** Run `node-producer.cjs` and inspect `SpringOrderConsumer` logs. Confirm `eventId` and `schemaVersion` arrive intact. Explain why `@RabbitListener(OrderCreated)` deserializes cleanly without `__TypeId__`.

**Exercise B — Spring emitting pure JSON.** Use `PortableOrderPublisher.send(...)`, have `node-consumer.cjs` receive it and print `eventId`. Inspect `content_type` and `message_id` in Management; confirm Node needs no Java classes.

**Exercise C — Changing data types.** Have Node send `amountMinorUnits` as a JSON number larger than 2^53 − 1 instead of a string. Compare precision-loss risks and propose a contract preserving accuracy between Java and JavaScript.

**Exercise D — Poison message.** Send a non-JSON string labeled `contentType=application/json`. Observe error handling in the converter/consumer and `interop.invalid`. Avoid infinite requeuing. Record failure reasons and a controlled recovery plan.

**Exercise E — Wrong routing key.** Publish valid JSON to `interop.events` with `order.unknown` while `mandatory`/returns are enabled. Compare publisher confirm status with queue depth; explain why "published" is insufficient to verify "arrived in the right queue."

## 13. Self-Check Questions

**Question 1.** Must a Node.js producer send `__TypeId__=com.example.OrderCreated` so a Spring listener receives the `OrderCreated` record?

**Answer:** Not necessarily. With a proper JSON converter and a concrete listener parameter type, Spring infers the target type from the method signature. Java class-name headers should not be a mandatory cross-language contract.

**Question 2.** A body contains valid JSON while `content_type=text/plain`. Should you assume Spring will always parse it into a DTO?

**Answer:** No. Behavior depends on the converter, configuration, and version. Producers should set `application/json` accurately and consumers should verify the active decoding path.

**Question 3.** How do both a Spring consumer and a Node.js consumer receive the same message from one exchange?

**Answer:** Create **two separate queues** bound appropriately to the same exchange. Two consumers on a single queue share work rather than each receiving a copy.

**Question 4.** Does a broker `confirm ACK` prove the Node consumer committed to its database?

**Answer:** No. It confirms publication between producer and broker; consumer ACKs and business outcomes are independent milestones.

**Question 5.** If `JSON.parse` fails, should you `nack(requeue=true)` forever until it parses?

**Answer:** No. Permanently malformed JSON does not heal across retries. Reject without requeue to route into an appropriate DLQ, log the cause, and run a safe fix/replay workflow.

**Question 6.** Why shouldn't `eventId` change when a producer retries the same event?

**Answer:** Keeping a stable ID allows consumers to recognize the same event and enforce idempotency; changing IDs per retry can execute the same business action multiple times.

## 14. Takeaways

- **A wire JSON contract** comprises a UTF-8 body, `content_type=application/json`, field names/types, `schemaVersion`, `eventId`, and error conventions; **it does not depend on Java class names**.
- **Node.js/Python → Spring AMQP:** use a JSON converter and `@RabbitListener` with a concrete DTO; when the target type can be inferred, non-Spring producers need not emit `__TypeId__`.
- **Spring AMQP → Node.js/Python:** use `RabbitTemplate.convertAndSend` with a JSON converter or send raw `Message`s with standard content type, encoding, and JSON bytes; non-Spring consumers decode per contract.
- **Data interoperability alone does not guarantee delivery.** Systems still require proper exchanges/bindings, publisher confirms/returns, consumer acks, retries/DLQ, idempotency, transactions/outbox, security, and monitoring.
