# Testing Topology, Converters, and Polyglot Producers/Consumers

## 1. Why Testing "Called `convertAndSend`" Is Not Enough

In applications using **Spring AMQP** and **RabbitMQ**, a producer can publish successfully from Java's perspective while the consumer still fails to receive the right data:

- The exchange exists, yet the **binding** uses the wrong routing key; the message never reaches the target queue.
- `RabbitTemplate` sends a Java object with one converter, while a Python consumer expects UTF-8 JSON; the body or `contentType` violates the contract.
- Both Java producer and consumer rely on the `__TypeId__` header carrying a Java class name so internal tests pass, yet Node.js/Python services cannot understand that class name.
- The consumer parses the payload but ACKs before the database commits; when a crash happens, the message is gone.
- An event is redelivered, and a polyglot service processes it **twice** because both sides do not share an idempotency contract.

This lesson, **"Testing Topology, Converters, and Polyglot Producers/Consumers"**, belongs to the **Testing** chapter of the `SPRING_AMQP` module. We verify exchanges, queues, and bindings on a real broker; test `MessageConverter`; design a **Java-independent wire contract**; and then test both **Java → Python** and **Python → Java** directions with verifiable payloads, metadata, and business outcomes.

After this lesson, you should be able to write a test plan proving:

1. **Right routing:** events with valid routing keys reach the intended queue; invalid routing keys are detected rather than silently dropped.
2. **Right decoding:** the exact same JSON body and metadata are interpreted identically across languages.
3. **Right handling:** errors, ACKs, retries, DLQs, duplicates, and schema versions produce consistent outcomes.
4. **Drift detection:** changing an exchange type, queue argument, converter, or DTO fails tests before deployment.

## 2. Test Layering

```mermaid
flowchart TB
    U["Unit tests<br/>DTO, schema, serializer, validator"] --> I["Spring AMQP component tests<br/>listener invocation, converter config"]
    I --> B["Broker integration tests<br/>exchange, queue, binding, confirms, ACK"]
    B --> P["Polyglot contract tests<br/>Java ↔ Python/Node.js"]
    P --> F["Failure & recovery tests<br/>redelivery, retry, DLQ, reconnect"]
```

| Layer | Environment | What to Test | Cannot Prove |
| --- | --- | --- | --- |
| Unit | JVM, no broker | JSON schema, Jackson mapping, validation, idempotency logic | Real broker routing, publish confirms, redelivery |
| `TestRabbitTemplate` or mocks | Spring context, no real broker | Listener methods, conversion/dispatch in simulation | Bindings, exchange types, queue durability, network failures |
| Broker integration | RabbitMQ Testcontainers/test broker | Declarations, routing, publisher confirms, ACK/reject, DLX | That Python/Node services understand the contract unless run |
| Polyglot contract | Real RabbitMQ + two cross-language clients | Bytes, charset, properties, JSON schema, bidirectional delivery | Crash reliability without fault injection |
| Fault injection | Test broker and DB | Lost confirms, duplicates, retry/DLQ, commit/ACK window, reconnect | Correctness across unmodeled scenarios |

`spring-rabbit-test` tools such as `@RabbitListenerTest`, `RabbitListenerTestHarness`, `@SpringRabbitTest`, and `TestRabbitTemplate` are valuable for component tests. **Never use `TestRabbitTemplate` results to claim RabbitMQ bindings are correct**: that template dispatches directly to listeners in the test context by queue name without executing exchange routing on a real broker.

## 3. Sample Topology and Invariants to Test

Consider an `OrderCreated` event from an ordering application:

```mermaid
flowchart LR
    J["Java / Python producer"] -->|"orders.created"| X["orders.events.x<br/>direct, durable"]
    X -->|"orders.created"| Q["orders.created.q<br/>durable"]
    Q --> L["Java / Python consumer"]
    Q -->|"reject requeue=false"| DLX["orders.dead.x"]
    DLX -->|"orders.failed"| DLQ["orders.dead.q"]
```

A correct topology must prove **multiple invariants simultaneously**:

| Invariant | Verification | Failure Symptom |
| --- | --- | --- |
| `orders.events.x` is a durable direct exchange | Declare on test broker, inspect type/durability | Mismatch triggers channel error `PRECONDITION_FAILED` |
| `orders.created.q` exists and is durable | Passive declare or `AmqpAdmin.getQueueProperties` | `404 NOT_FOUND` if queue is missing |
| Binding has routing key `orders.created` | Publish event with unique ID, read from target queue | Event never appears in queue even though queue exists |
| Wrong key is not treated as routed | `mandatory=true` + returns, reconcile by ID | Publish may get confirm ACK yet never reach a queue |
| Dead-letter goes to right target | Reject without requeue, verify event in `orders.dead.q` | Event disappears or enters wrong retry loop |
| Queue arguments not changed unexpectedly | Compare expected vs. actual and test redeclaration | `PRECONDITION_FAILED` when DLX/TTL/queue type differs |
| Consumer uses the right virtual host | Check `ConnectionFactory`, auth, vhost | Client sees topology of a different vhost |

### 3.1. Declaring with Spring AMQP

Java 17+, Spring Boot 3.x/Spring AMQP 3.x example. Fixed names are used for the lab; when CI runs suites in parallel, namespace names per suite or use isolated broker containers.

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderContractTopology {

    @Bean
    public Declarables orderContractDeclarables() {
        DirectExchange events =
                new DirectExchange("orders.events.x", true, false);
        DirectExchange dead =
                new DirectExchange("orders.dead.x", true, false);

        Queue work = QueueBuilder.durable("orders.created.q")
                .deadLetterExchange("orders.dead.x")
                .deadLetterRoutingKey("orders.failed")
                .build();
        Queue deadQueue =
                QueueBuilder.durable("orders.dead.q").build();

        return new Declarables(
                events, dead, work, deadQueue,
                BindingBuilder.bind(work)
                        .to(events).with("orders.created"),
                BindingBuilder.bind(deadQueue)
                        .to(dead).with("orders.failed")
        );
    }
}
```

For production, you may prefer **RabbitMQ policies** for applicable settings (TTL/DLX) to reduce the risk of modifying immutable queue arguments. In tests, topology definitions must match how production provisions them. Never delete a live queue holding data just because a test detected a mismatch.

### 3.2. Broker Can Confirm a Publish Even When the Message Never Reaches a Queue

In AMQP 0-9-1, `basic.publish` to an **existing exchange** with **no matching binding** can be silently dropped by the broker if `mandatory=false`. Publisher confirm ACK only confirms the broker processed the publish; it **does not prove the message was routed into a queue**. When events must not be lost, enable `mandatory=true`, publisher returns, and correlate via `CorrelationData`.

For a **nonexistent exchange**, the broker closes the channel with a protocol exception. Therefore, topology tests must distinguish **unroutable** from **missing exchange**, rather than merely checking whether any exception occurred.

## 4. Using Testcontainers to Test Topology on Real RabbitMQ

Suggested dependencies for Spring Boot 3.x:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-testcontainers")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:rabbitmq")
    testImplementation("org.springframework.amqp:spring-rabbit-test")
}
```

The Spring Boot BOM or dependency management must keep versions aligned. CI needs an authorized Docker runtime with enough resources to pull and run the RabbitMQ image. This test **does not** rely on a developer-local broker happening to run on `localhost:5672`.

The snippets below use **Testcontainers Java 1.x** (artifact `org.testcontainers:rabbitmq`, package `org.testcontainers.containers.RabbitMQContainer`) common with Spring Boot 3.x. On **Testcontainers 2.x**, check `org.testcontainers:testcontainers-rabbitmq` and import `org.testcontainers.rabbitmq.RabbitMQContainer` per version docs; do not mechanically mix 2.x dependencies with 1.x imports.

### 4.1. Creating the Broker Container and Binding Configuration

```java
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.AmqpAdmin;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.ReturnedMessage;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

@SpringBootTest(properties = {
        "spring.rabbitmq.publisher-returns=true",
        "spring.rabbitmq.template.mandatory=true"
})
@Testcontainers
class OrderTopologyIT {
    private static final String X = "it.order.events.x";
    private static final String Q = "it.order.created.q";

    @Container
    static final RabbitMQContainer rabbit = new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:4-management"));

    @DynamicPropertySource
    static void rabbitProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", rabbit::getHost);
        registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
        registry.add("spring.rabbitmq.username", rabbit::getAdminUsername);
        registry.add("spring.rabbitmq.password", rabbit::getAdminPassword);
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class Topology {
        @Bean
        Declarables integrationTopology() {
            DirectExchange exchange =
                    new DirectExchange(X, true, false);
            Queue queue = QueueBuilder.durable(Q).build();
            return new Declarables(
                    exchange,
                    queue,
                    BindingBuilder.bind(queue).to(exchange)
                            .with("order.created"));
        }
    }

    @Autowired
    AmqpAdmin admin;

    @Autowired
    RabbitTemplate template;

    @Test
    void declarationAndBindingReallyWork() {
        // In the test app only this IT topology is used;
        // no other @RabbitListener consumes the same queue.
        assertNotNull(admin.getQueueProperties(Q));

        // Real broker connection: verify binding indirectly.
        String id = UUID.randomUUID().toString();
        MessageProperties props = new MessageProperties();
        props.setContentType("application/json");
        props.setContentEncoding("UTF-8");
        props.setMessageId(id);
        String json = """
                {"eventId":"%s","schemaVersion":1,"orderId":"ORD-42"}
                """.formatted(id);

        template.send(X, "order.created",
                new Message(
                        json.getBytes(StandardCharsets.UTF_8), props));

        Message received = template.receive(Q, 10_000);
        assertNotNull(received, "Binding must route event to queue");
        assertEquals(id, received.getMessageProperties().getMessageId());
        assertEquals(json,
                new String(received.getBody(), StandardCharsets.UTF_8));
    }

    @Test
    void unroutableMessageMustBeReturned() throws Exception {
        // Do not run another test concurrently using the same RabbitTemplate callback.
        CompletableFuture<ReturnedMessage> signal =
                new CompletableFuture<>();
        template.setReturnsCallback(signal::complete);

        template.convertAndSend(
                X, "routing.key.not.bound", "unroutable-fixture");

        ReturnedMessage returned = signal.get(10, TimeUnit.SECONDS);
        assertEquals("routing.key.not.bound", returned.getRoutingKey());
    }
}
```

This is a **mostly self-contained integration test template**, assuming execution inside a Spring Boot app with AMQP auto-configuration. The nested `@TestConfiguration` declares the test exchange, queue, and binding. The second test verifies **returned messages** via enabled publisher returns and `mandatory=true`; it does not replace publisher confirms. Isolate suites so they never consume `Q` concurrently; otherwise `receive()` and `@RabbitListener` will **compete** for messages, making tests erratic. Callbacks on a shared template must also not be mutated concurrently by multiple tests.

**Key distinction:** `RabbitTemplate.receive(...)` is a standalone **polling consumer**; it does not test `@RabbitListener` methods or business transactions. The test above verifies topology + wire bytes/properties; listeners need a separate test to verify outcomes after ACK/DB commit.

### 4.2. When Must You Inspect *Individual* Topology Attributes?

`AmqpAdmin.getQueueProperties(...)` is useful for checking queue existence and basic metadata, **not sufficient for comparing every binding or argument**. When DLX, TTL, quorum/classic queues, or critical policies matter, you can:

- Query the RabbitMQ Management HTTP API on the **test container/vhost** to inspect exchange types, queue arguments, bindings, and applied policies.
- Use RabbitMQ Java Client `queueDeclarePassive(...)`/`exchangeDeclarePassive(...)` to confirm existence, remembering **passive declare does not check all arguments**.
- Route live test messages and inspect their destination to prove behavior, including dead-lettering.
- Test a deliberate **mismatched-attribute redeclare** on an isolated test broker/queue to confirm the broker rejects with `PRECONDITION_FAILED`, without breaking the channel used by subsequent tests.

Never use the management API with production credentials in CI. Having CI declare queues and **delete the entire test vhost** afterward gives cleaner isolation between runs than running purge commands on shared queues.

## 5. MessageConverter: Testing Only Java Round-Trips Is Not Enough

Spring AMQP uses `MessageConverter` to map between application objects and `Message` (body + metadata). `RabbitTemplate` and `@RabbitListener` can easily end up with **different converters** if configured inconsistently.

### 5.1. Five Layers of the Contract to Verify

| Layer | Example | Common Bugs |
| --- | --- | --- |
| Body bytes | UTF-8 JSON with Vietnamese diacritics | Producer uses Java serialization or wrong charset |
| Content metadata | `contentType=application/json`, `contentEncoding=UTF-8` | Consumer ignores body or picks wrong converter |
| Business schema | `eventId`, `schemaVersion`, `orderId`, `occurredAt` | Renamed field or new enum value breaks old consumers |
| AMQP properties | `messageId`, `correlationId`, `deliveryMode=PERSISTENT` | Missing ID, timestamp/expiration in different units |
| Optional headers | `traceparent`, `x-business-correlation-id` | Stripped headers or incompatible value types |

A **language-independent** contract should specify the body via JSON Schema/Avro/Protobuf (depending on your stack) and define required message properties without relying on Java class names.

### 5.2. Golden Fixture Example

```json
{
  "eventId": "evt-2026-0001",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "orderId": "ORD-42",
  "customerLabel": "Khách hàng thử nghiệm",
  "totalMinorUnits": 150000,
  "currency": "VND",
  "occurredAt": "2026-11-26T03:00:00Z"
}
```

Agreed **contract rules**:

1. `eventId` identifies the **logical event**; retries of the same event keep the exact same ID.
2. `schemaVersion` is an integer; never treat `1`, `"1"`, and `1.0` as implicitly equivalent unless validation allows it.
3. Monetary amounts use **minor-unit integers** or explicitly specified decimal strings; avoid `double` floating point when currency precision matters.
4. Timestamps use **UTC ISO-8601**; do not rely on default `LocalDateTime` or Python `datetime` formatting.
5. `customerLabel` exercises Unicode handling, without real customer data in public fixtures.
6. New fields must define forward/backward compatibility rules: ignore unknown fields, default when absent, or fail explicitly per version.

### 5.3. Testing Spring's JSON Converter

In Spring AMQP **3.x**, the standard JSON converter is `Jackson2JsonMessageConverter`; Spring AMQP **4.x** switches to `JacksonJsonMessageConverter` backed by Jackson 3. Do not copy converter classes across major versions without checking APIs and dependencies.

Unit test example for Spring AMQP 3.x:

```java
import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;

class OrderJsonConverterTest {
    record OrderCreatedV1(
            String eventId,
            String orderId,
            int schemaVersion) {}

    private final Jackson2JsonMessageConverter converter =
            new Jackson2JsonMessageConverter();
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void javaObjectBecomesPortableJsonBody() throws Exception {
        OrderCreatedV1 event =
                new OrderCreatedV1("evt-001", "ORD-42", 1);

        Message message =
                converter.toMessage(event, new MessageProperties());

        assertEquals("application/json",
                message.getMessageProperties().getContentType());
        JsonNode json = mapper.readTree(message.getBody());
        assertEquals("evt-001", json.get("eventId").asText());
        assertEquals("ORD-42", json.get("orderId").asText());
        assertEquals(1, json.get("schemaVersion").asInt());
    }

    @Test
    void pythonStyleJsonDoesNotNeedJavaClassHeader()
            throws Exception {
        byte[] body = """
                {"eventId":"evt-002","orderId":"ORD-43",
                 "schemaVersion":1}
                """.getBytes(StandardCharsets.UTF_8);
        MessageProperties props = new MessageProperties();
        props.setContentType("application/json");
        props.setContentEncoding("UTF-8");
        Message incoming = new Message(body, props);

        // Without __TypeId__: the converter may return a Map by default.
        Object result = converter.fromMessage(incoming);
        assertInstanceOf(java.util.Map.class, result);
        var values = (java.util.Map<?, ?>) result;
        assertEquals("evt-002", values.get("eventId"));
        assertEquals(1, values.get("schemaVersion"));
    }
}
```

In this unit test we verify **body and metadata**, without requiring every cross-language message to carry `__TypeId__`. When `@RabbitListener` declares a **concrete** DTO parameter, Spring's JSON converter can infer the target type from the method parameter even without Java type headers. If you use an interface/abstract target, class-level `@RabbitListener`, or complex generics, type inference rules differ.

**Security warning:** `__TypeId__`, `__ContentTypeId__`, and `__KeyTypeId__` generated by Java converters are implementation-specific metadata. Never let external messages dictate deserialization into arbitrary classes via `trustedPackages("*")`; prefer explicit DTOs/schemas and strict allowlisted packages/classes.

### 5.4. Configuring the Converter on Both Template and Listener

Spring Boot 3.x example:

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class JsonMessagingConfiguration {

    @Bean
    public Jackson2JsonMessageConverter orderJsonConverter() {
        return new Jackson2JsonMessageConverter();
    }

    @Bean("jsonRabbitTemplate")
    public RabbitTemplate jsonRabbitTemplate(
            ConnectionFactory cf,
            Jackson2JsonMessageConverter converter) {
        RabbitTemplate template = new RabbitTemplate(cf);
        template.setMessageConverter(converter);
        return template;
    }

    @Bean("jsonListenerFactory")
    public SimpleRabbitListenerContainerFactory jsonListenerFactory(
            ConnectionFactory cf,
            Jackson2JsonMessageConverter converter) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(cf);
        factory.setMessageConverter(converter);
        return factory;
    }
}
```

With `@RabbitListener(queues = "...", containerFactory = "jsonListenerFactory")` taking a concrete DTO, Spring can deserialize JSON sent from Python (without Java class headers). Still, test the exact method signature used in production, because changing a parameter from a DTO to `Object` or an interface changes how the converter resolves types.

## 6. Polyglot Compatibility Testing: Agreeing on the Wire Contract

The starting choice is **AMQP 0-9-1 on both sides**: Spring AMQP in Java and Pika in Python. Do not mix **AMQP 1.0** and 0-9-1 without dedicated compatibility testing for protocol translation.

### 6.1. Contract for `OrderCreated` (AMQP 0-9-1)

| Field | Java (`MessageProperties`) | Python (`pika.BasicProperties`) |
| --- | --- | --- |
| Body | `byte[]` containing UTF-8 JSON | `bytes` from `json.dumps(...).encode("utf-8")` |
| Content type | `setContentType("application/json")` | `content_type="application/json"` |
| Charset | `setContentEncoding("UTF-8")` | `content_encoding="utf-8"` |
| Message ID | `setMessageId(eventId)` | `message_id=event_id` |
| Correlation ID | `setCorrelationId(workflowId)` | `correlation_id=workflow_id` |
| Persistence | `MessageDeliveryMode.PERSISTENT` | `delivery_mode=2` |
| Schema version | Inside JSON body | Inside JSON body |
| Custom header | `setHeader("x-business-correlation-id", ...)` | `headers={"x-business-correlation-id": ...}` |

`content_type` is Pika's property name; `contentType` is Spring's API. Data types in JSON/headers must be standardized: integers use proper JSON numbers; IDs use strings; timestamps use UTC strings. **Never** embed Java class names in the body or force Python to emit `__TypeId__`.

### 6.2. Python Producer Sending to Java Consumer

Python 3 example script using `pika` and a test RabbitMQ environment:

```python
import json
import os
import pika

# Never hardcode production passwords in code.
url = os.environ.get(
    "AMQP_URL", "amqp://guest:guest@localhost:5672/%2F")
connection = pika.BlockingConnection(pika.URLParameters(url))
channel = connection.channel()

# Declare topology matching the Java side.
channel.exchange_declare(
    exchange="orders.events.x", exchange_type="direct", durable=True)
channel.queue_declare(queue="orders.created.q", durable=True,
    arguments={
        "x-dead-letter-exchange": "orders.dead.x",
        "x-dead-letter-routing-key": "orders.failed"
    })
channel.queue_bind(
    queue="orders.created.q",
    exchange="orders.events.x",
    routing_key="orders.created")

event = {
    "eventId": "evt-python-001",
    "eventType": "OrderCreated",
    "schemaVersion": 1,
    "orderId": "ORD-42",
    "customerLabel": "Đơn hàng thử nghiệm",
    "totalMinorUnits": 150000,
    "currency": "VND",
    "occurredAt": "2026-11-26T03:00:00Z"
}
body = json.dumps(
    event, ensure_ascii=False, separators=(",", ":")
).encode("utf-8")

properties = pika.BasicProperties(
    content_type="application/json",
    content_encoding="utf-8",
    delivery_mode=2,
    message_id=event["eventId"],
    correlation_id="checkout-req-123",
    headers={"x-business-correlation-id": "checkout-req-123"}
)

# Publisher confirms + mandatory to avoid silently dropping unroutable events.
channel.confirm_delivery()
try:
    channel.basic_publish(
        exchange="orders.events.x",
        routing_key="orders.created",
        body=body,
        properties=properties,
        mandatory=True
    )
finally:
    connection.close()
```

**Execution requirements:** exchange `orders.dead.x` must already be provisioned if declaring a work queue with DLX and expecting dead-lettering to work; queue/exchange names and DLX arguments must be **identical** to the Java config. With a dedicated test broker, provision topology via a single tool before both clients connect. The Python snippet above illustrates matching declarations; never modify a live queue that has differing arguments.

Pika's `channel.confirm_delivery()` switches the channel into publisher confirms mode. With `mandatory=True`, an unroutable publish raises `pika.exceptions.UnroutableError`. **Publish outcomes on connection loss or timeout can be indeterminate**; retrying the same logical event must preserve `eventId`.

### 6.3. Java Consumer Receiving JSON from Python

An illustrative listener reading **raw body bytes** so it has zero dependence on sender Java type headers:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PythonCompatibleListener {
    private final ObjectMapper mapper;
    private final OrderProcessingService service;

    public PythonCompatibleListener(
            ObjectMapper mapper, OrderProcessingService service) {
        this.mapper = mapper;
        this.service = service;
    }

    @RabbitListener(queues = "orders.created.q")
    public void handle(Message incoming) throws Exception {
        if (!"application/json".equalsIgnoreCase(
                incoming.getMessageProperties().getContentType())) {
            throw new IllegalArgumentException("Expected JSON");
        }

        String json = new String(
                incoming.getBody(), StandardCharsets.UTF_8);
        JsonNode event = mapper.readTree(json);
        if (!event.hasNonNull("eventId")
                || event.path("schemaVersion").asInt(-1) != 1
                || !event.hasNonNull("orderId")) {
            throw new IllegalArgumentException("Invalid event contract");
        }

        String eventId = event.get("eventId").asText();
        String propertyId =
                incoming.getMessageProperties().getMessageId();
        if (propertyId == null || !eventId.equals(propertyId)) {
            throw new IllegalArgumentException("messageId mismatch");
        }

        // Below must commit inbox + side effect in one DB transaction.
        service.applyOnce(eventId, event);
        // AUTO ACK only after the method returns cleanly.
    }
}

interface OrderProcessingService {
    void applyOnce(String eventId, JsonNode event);
}
```

This snippet illustrates the wire-protocol boundary. In production, validate the **full** JSON Schema, cap body sizes, validate enum/timestamp values, and classify validation errors as permanent failures to avoid hot requeue loops. Here `ObjectMapper` is Jackson 2 per Spring Boot 3.x; when upgrading Spring Boot/Jackson major versions, update dependencies/APIs accordingly.

If using `@RabbitListener(OrderCreatedV1 event)` with `Jackson2JsonMessageConverter`, the framework can infer the DTO type from the method signature. That is more ergonomic, yet still must be tested with **real messages emitted by Python**, not solely a Java producer using the same converter.

### 6.4. Java Producer Sending to Python Consumer

Java explicitly constructs UTF-8 JSON bytes and AMQP properties so Python never needs to know Java class names:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public class CrossLanguagePublisher {
    private final RabbitTemplate template;

    public CrossLanguagePublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publish(String json, String eventId) {
        MessageProperties props = new MessageProperties();
        props.setContentType("application/json");
        props.setContentEncoding("UTF-8");
        props.setMessageId(eventId);
        props.setCorrelationId("checkout-req-123");
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

        template.send(
                "orders.events.x",
                "orders.created",
                new Message(
                        json.getBytes(StandardCharsets.UTF_8), props));
    }
}
```

Here `.send(...)` does not wait for confirms. When building a reliable producer test, attach `CorrelationData`, enable `publisher-confirm-type=correlated`, `publisher-returns=true`, `template.mandatory=true`, await confirms, and check for returned messages. A publisher confirm **does not** mean the Python consumer has committed its work.

Python consumer receiving a message and ACKing **after the illustrative processing step**:

```python
import json
import os
import pika

url = os.environ.get(
    "AMQP_URL", "amqp://guest:guest@localhost:5672/%2F")
connection = pika.BlockingConnection(pika.URLParameters(url))
channel = connection.channel()
channel.basic_qos(prefetch_count=1)

def on_order_created(ch, method, properties, body):
    try:
        if properties.content_type != "application/json":
            raise ValueError("Unexpected content type")

        event = json.loads(body.decode("utf-8"))
        if (event.get("schemaVersion") != 1
                or not isinstance(event.get("eventId"), str)
                or event.get("eventId") != properties.message_id):
            raise ValueError("Invalid event contract")

        # DEMO: in a real application, commit DB/inbox before ACK.
        print("Received:", event["eventId"], event["orderId"])
        ch.basic_ack(delivery_tag=method.delivery_tag)
    except (ValueError, UnicodeDecodeError, KeyError) as exc:
        print("Invalid payload:", exc)
        # Relies on the queue having a proper DLX; do not requeue infinitely.
        ch.basic_reject(
            delivery_tag=method.delivery_tag, requeue=False)
    except Exception:
        # Transient error: requires backoff retries/DLQ per policy.
        ch.basic_nack(
            delivery_tag=method.delivery_tag, requeue=True)

channel.basic_consume(
    queue="orders.created.q",
    on_message_callback=on_order_created,
    auto_ack=False
)
try:
    channel.start_consuming()
finally:
    connection.close()
```

**Run only one consumer on the work queue when verifying full message delivery**: if Java and Python subscribe to `orders.created.q` at the same time, they act as **competing consumers** and split deliveries between them rather than each language receiving every message. Bidirectional tests on the same queue must run **sequentially**, or declare two separate queues bound to receive copies.

## 7. Cross-Language Contract Test Matrix

Do not stop at a `"hello"` message or an overly trivial DTO. Include fixtures covering valid data and edge cases:

| Code | Producer → Consumer | Test Data | Expectation |
| --- | --- | --- | --- |
| CL-01 | Java → Java | Standard JSON schema v1 | Baseline parses cleanly |
| CL-02 | **Python → Java** | Vietnamese Unicode, `message_id`, `correlation_id` | Java receives exact bytes and business IDs |
| CL-03 | **Java → Python** | Same fixture event | Python reads fields, integers, timestamps |
| CL-04 | Node.js → Java | JSON from `amqplib`, explicit `contentType` | Java needs no `__TypeId__` |
| CL-05 | Java → Node.js | UTF-8 bytes, headers, and persistent flag | Node does not depend on Java serializer |
| CL-06 | Python → Java | Missing `schemaVersion`, wrong `eventId` type | Validation fails intentionally; reject/DLQ |
| CL-07 | Java → Python | New unknown field | Forward-compatible behavior per contract |
| CL-08 | Python → Java | Decimal/large integer, zero, null | No precision loss or wrong null defaults |
| CL-09 | Both languages | Same `eventId` resent | Side effect commits once via inbox |
| CL-10 | Both languages | Wrong `contentType`, binary protobuf sent to JSON queue | Converter error caught; never ACKed as success |
| CL-11 | Both languages | Publish to unbound key | Return/negative outcome; never falsely marked successful |
| CL-12 | Both languages | Producer/consumer restarts and disconnects | Redelivery + idempotency work properly |
| CL-13 | Both languages | Correlation ID for request/reply | Replies match accurately, bounded timeouts |
| CL-14 | Both languages | Large message near broker limits | System rejects/bounds cleanly without crashing consumer |

**Node.js:** When using `amqplib`, publish the body with `Buffer.from(JSON.stringify(event), "utf8")` and properties `contentType`, `contentEncoding`, `messageId`, `correlationId`, and `persistent`; consumers receive `msg.content` as a `Buffer` and parse via `JSON.parse(msg.content.toString("utf8"))`. Node.js tests should also await publisher confirms with `ConfirmChannel` and ACK only after processing.

### Compare Business Output Instead of Byte-for-Byte Equality

JSON objects do not guarantee **identical key order** across Java/Python/Node. A Python producer might serialize `"eventId"` before `"orderId"` while Java orders keys differently. Schema tests should parse JSON and compare semantic structure:

```text
eventId            == "evt-2026-0001"
schemaVersion      == 1
totalMinorUnits    == 150000 (integer)
currency           == "VND"
occurredAt         parses to the same UTC instant
customerLabel      preserves Unicode
```

If a system computes digital signatures over **raw bytes** instead of semantic JSON values, define a dedicated **canonical JSON serialization**; byte-for-byte tests are mandatory in that case. That is a stricter requirement than typical schema compatibility testing.

## 8. Testing Listeners: Observing the Right Moment of Processing and Confirmation

`@RabbitListenerTest` and `RabbitListenerTestHarness` in `spring-rabbit-test` can spy/capture listener invocations; some tests use latches/awaits to avoid fixed sleeps. Yet **checking that the method was invoked is not enough**:

- Did the method return before the database committed? That can cause premature ACK.
- Was there a payload conversion exception before the method was invoked? The harness may not observe a successful invocation.
- Does an exception trigger requeue, DLQ, or retry? That must be tested against a real broker.
- If the listener committed and the ACK was lost, is the handler idempotent?

Isolate business handlers from listeners so they can be tested independently. PostgreSQL example:

```sql
CREATE TABLE processed_events (
    event_id VARCHAR(128) PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Pseudo-code inside **one database transaction**:

```text
BEGIN
  inserted = INSERT INTO processed_events(event_id)
                 VALUES (:eventId)
                 ON CONFLICT DO NOTHING
  IF inserted:
      validate orderVersion
      apply business effect
COMMIT
ACK delivery
```

Under two concurrent consumers or redeliveries, the unique constraint must block duplicates at the database layer. Never rely solely on `if (!repository.exists(eventId)) insert`, because two threads/processes can both observe the event missing. `messageId` must be kept stable by the producer across retries of the same logical event; otherwise, the consumer must deduplicate by payload `eventId`.

## 9. Failure Tests: How to Prove Zero Data Loss?

```mermaid
sequenceDiagram
    participant P as Java/Python Publisher
    participant R as RabbitMQ
    participant C as Consumer
    participant DB as Database
    P->>R: Publish(eventId=E1)
    R-->>P: Confirm may be lost
    R->>C: Deliver E1
    C->>DB: BEGIN + insert inbox(E1) + side effect
    DB-->>C: COMMIT
    Note over C,R: Consumer dies before ACK
    R->>C: Redeliver E1
    C->>DB: inbox(E1) already exists; skip side effect
    C-->>R: ACK E1
```

| Fault Injection | What Must Be Proven | What Must Not Be Inferred |
| --- | --- | --- |
| Exchange does not exist | Publish fails visibly; channel recovers/closes properly | "No exception" means it routed |
| Missing binding, `mandatory=false` | Broker may discard message; test catches misconfiguration | Publisher confirm ACK means queue received it |
| Missing binding, `mandatory=true` | Returned message captured by callback; outbox not marked published | `basic.return` is a consumer reject |
| Consumer fails UTF-8/JSON parsing | Reject/DLQ per policy; zero side effects | Infinite retry fixes schema bugs |
| Transient database error | Never ACK as success; retry with backoff | Fast requeue is always safe |
| DB commit succeeds, ACK never reaches broker | Broker may redeliver; inbox blocks duplicate work | `redelivered=true` proves DB committed |
| Broker received publish, confirm lost | Retry with same `eventId`; tolerate duplicates via dedup | Timeout means broker definitely never got the message |
| Wrong DLX or DLQ binding | Dedicated DLQ routing test fails visibly | Declaring `x-dead-letter-exchange` alone is enough |
| Two polyglot consumers on same queue | No transaction/dedup errors while competing | Every consumer receives every message |
| Broker restart | Durable queues & persistent messages recover; producer handles uncertainty | Durable queues guarantee zero loss in every failure mode |

### Why Must Tests Have Bounded Wait Deadlines?

An asynchronous system cannot call `Thread.sleep(100)` and conclude no message arrived. Use `CountDownLatch`, `Awaitility`, or realistic receive timeouts with upper bounds so CI never hangs. **The completion condition** should be committed/observable business state or a matching ACK/confirm, not "the callback started executing".

Illustrative AssertJ/Awaitility snippet:

```java
import static org.awaitility.Awaitility.await;
import java.time.Duration;

await().atMost(Duration.ofSeconds(15))
        .untilAsserted(() ->
            assertEquals(1, orderRepository.countByEventId(eventId)));
```

This assumes `orderRepository` provides that method and `awaitility` is in test dependencies; do not use it to claim RabbitMQ recorded an ACK unless the test verifies broker state separately.

## 10. CI Pipeline: Unit → Broker → Polyglot → Fault Injection

### 10.1. Stage One: Unit and Schema Contracts

Run on every pull request:

- JSON parsing, schema validation, converter configuration, unknown/missing fields, Unicode, monetary amounts, and timestamps.
- Unit tests for listener/service logic, idempotency, and business state transitions.
- Fixture comparisons via semantic JSON equality, independent of key ordering.
- Document supported DTO/schema versions clearly; avoid unguarded changes to required fields.

### 10.2. Stage Two: RabbitMQ Testcontainers

Run on AMQP module changes or every pull request:

- Provision topology on a clean broker.
- Test valid/invalid routes, DLX, converters, properties, publisher confirms/returns, and consumer acknowledgements.
- Isolate namespaces/containers per suite; clean up after tests.
- Keep broker version **aligned with production**, alongside a pipeline testing upcoming RabbitMQ upgrades.

### 10.3. Stage Three: Polyglot Interoperability

Example test job sequence:

```text
start RabbitMQ container
provision canonical topology
publish fixture with Python
receive/assert with Java
reset queue or use another queue
publish fixture with Java
receive/assert with Python
run Node.js too when Node consumer/producer exists
assert contract + metadata + idempotency + outcome
```

Both clients must connect to **the same broker/vhost** with separated queue fixtures to avoid races. Never run two tests simultaneously reading from the same competing-consumer queue unless testing competing consumers explicitly.

### 10.4. Stage Four: Fault Injection and Nightly Runs

Tests inducing crashes, network partitions, TTL/DLX delays, slow consumers, or broker restarts take longer. Place them in scheduled/nightly pipelines **with strict time limits and explicit failure criteria**; never dismiss failures as "flaky, just retry CI" without investigating.

Across all stages, collect logs tagged with `eventId`, `correlationId`, queue, exchange, routing key, and converter errors. Never write full message bodies containing real customer data, credentials, or PII into CI artifacts.

## 11. Common Testing Mistakes

1. **"Mocked `RabbitTemplate` unit tests pass, so topology is right."** Mocks test neither broker, queues, nor bindings.
2. **"Java producer and consumer using Jackson converter pass, so Python can read it."** Java-to-Java can rely on type headers; test with real Python fixtures.
3. **"Every message automatically has `messageId`."** False: the producer must assign it or define a durable `eventId` in the payload.
4. **"`CorrelationData.id` is `MessageProperties.correlationId`."** False: one correlates publisher confirms, the other belongs to the message/application contract.
5. **"`contentType=application/json` guarantees a valid body."** Metadata can lie; parse and validate the actual body.
6. **"Exchange and queue exist, so routing works."** Missing or wrong bindings still make messages unroutable.
7. **"Publisher confirm ACK proves the consumer committed."** False: those are two independent processes.
8. **"Just enable `auto_ack=True` in Python for simplicity."** Auto-ACK can discard messages before the handler commits side effects.
9. **"Increasing `Thread.sleep` long enough eliminates flakiness."** Use conditional awaits/latches/timeouts and queue isolation; sleeps are guesswork.
10. **"Java, Python, and Node consuming one queue will all get the same messages."** They become competing consumers; fan out copies via separate queues.
11. **"Setting `trustedPackages("*")` makes converters polyglot."** That is neither a portability fix nor safe, and it expands deserialization risk.
12. **"Tests only need happy-path payloads."** Charset bugs, version drift, missing headers, duplicates, DLQs, and lost ACKs cause real incidents.

## 12. Self-Check Questions

1. Why can `TestRabbitTemplate` not prove that a binding between a direct exchange and a queue is declared properly?
2. List three checks to perform when both exchange and queue exist yet `@RabbitListener` receives no messages.
3. What does `Jackson2JsonMessageConverter` use `__TypeId__` for? Why should Java class names not form the contract between Java and Python?
4. What is the difference between testing `toMessage/fromMessage` in the JVM and testing Python sending JSON to a Java listener?
5. When changing `totalMinorUnits` from an integer to a decimal string, which test cases must be updated and rerun?
6. Why are `messageId`, `correlationId`, and publisher `CorrelationData.id` not interchangeable?
7. How do you distinguish an **unroutable** publish from publishing to a nonexistent exchange?
8. If Java and Python both subscribe to `orders.created.q`, which one receives a message? How should you adjust the test topology to compare both consumers' outputs?
9. Which test proves a second shipment is not created when a consumer crashes after a DB commit and before ACK?
10. When should you use `@RabbitListenerTest`, and when is RabbitMQ Testcontainers mandatory?
11. Propose a set of golden messages covering Unicode, timezones, monetary amounts, unknown fields, missing schema versions, and malformed headers.
12. Design a CI pipeline running bidirectional Java ↔ Python tests, including queue cleanup and a `mandatory=true` failure branch.

**Takeaway:** To ensure a Spring AMQP system works across languages, test from **real topology → body/metadata → business outcome**. Converter unit tests verify Java logic but cannot replace RabbitMQ Testcontainers; Java ↔ Python/Node contract tests must rely on a **language-independent schema**, never `__TypeId__`. For critical messages, add publisher confirms/returns, post-commit ACKs, retries/DLQ, and idempotency checks to test both successful delivery and failure windows.

### Official References

- [Spring AMQP — Testing Support](https://docs.spring.io/spring-amqp/reference/testing.html): `spring-rabbit-test`, `@RabbitListenerTest`, `TestRabbitTemplate`, `@RabbitAvailable`.
- [Spring AMQP — Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html): JSON converters, content type, `__TypeId__`, type inference, and trusted packages.
- [Spring AMQP 3.2 — Message Converters](https://docs.spring.io/spring-amqp/reference/3.2/amqp/message-converters.html): `Jackson2JsonMessageConverter` for Spring AMQP 3.x projects.
- [Spring AMQP — Listener Argument Conversion](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/conversion.html): type inference from `@RabbitListener` signatures.
- [Testcontainers — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/): running an isolated broker in integration tests.
- [RabbitMQ — Publishers and Unroutable Messages](https://www.rabbitmq.com/docs/publishers): publisher confirms, mandatory, returns, and routing failures.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK, reject, redelivery, and publisher confirms.
- [Pika — Python RabbitMQ Client](https://pika.readthedocs.io/en/stable/): `BasicProperties`, `basic_publish`, consumer ACKs, and publisher confirms.
