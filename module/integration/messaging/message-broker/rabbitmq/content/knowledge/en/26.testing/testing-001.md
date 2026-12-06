# Separating Unit Tests, Contract Tests, and Real-Broker Integration Tests

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **unit tests**, **contract tests**, and **integration tests with a real RabbitMQ broker** based on the questions each testing layer can answer.
2. Design a test matrix for exchanges, queues, bindings, routing, publisher confirms, mandatory returns, consumer ACK/NACK, retry, DLX/DLQ, and idempotency.
3. Write Java/JUnit/Mockito unit tests without starting a Spring context and without depending on a broker.
4. Verify **message contracts**: JSON/schema, `eventId`, `contentType`, headers, routing keys, and compatibility when producer/consumer are upgraded to different versions.
5. Start a real RabbitMQ instance in Testcontainers and verify a send/receive path using `RabbitTemplate`, including the `RETURN + publisher ACK` case.
6. Reduce flaky tests by isolating resources, using bounded timeouts, avoiding `Thread.sleep`, not sharing queues with competing consumers, and separating single-node tests from cluster failover tests.

This lesson belongs to the **Testing** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. Asynchronous messaging systems with RabbitMQ use exchanges, queues, bindings, routing, producer confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, and Spring AMQP/Java Client. To protect these behaviors, **no single type of test is sufficient to prove everything**.

## 1. Why Must Testing Be Layered?

Suppose the Orders service sends `OrderCreated` through the `orders.events.x` exchange with routing key `order.created`; the Inventory service reads from `inventory.orders.q`, persists state to the database, and ACKs.

~~~mermaid
flowchart LR
    D["Order domain<br/>event & validation"] --> P["Spring RabbitTemplate"]
    P --> E{"orders.events.x"}
    E -->|order.created| Q[("inventory.orders.q")]
    Q --> C["Inventory @RabbitListener"]
    C --> DB[("Database")]
    E -.->|no binding| R["mandatory RETURN"]
    C -.->|reject without requeue| DLX{"DLX"} --> DLQ[("DLQ")]
~~~

A unit test can verify that the service calls `RabbitTemplate.convertAndSend("orders.events.x", "order.created", event)`. However, if the queue does not exist or the binding is wrong, the unit test still **passes**. Conversely, a test with a real RabbitMQ broker can prove that routing works, but it does not automatically prove that the JSON produced by the producer is compatible with **all consumer versions**.

### The Three Testing Layers

| Layer | Subject under test | Real broker? | Relative speed | Cannot conclude |
| --- | --- | --- | --- | --- |
| **Unit** | Validation, DTO mapping, routing key decisions, error classification, idempotency logic, mock publisher calls | No | Fastest | Whether the broker has the right exchange/binding, whether the message entered the queue, real confirm/ACK |
| **Contract** | Wire payload, schema, content type/encoding, headers, type mapping, destination, backward/forward compatibility | Usually no; may need an adapter/test harness | Fast to medium | Whether RabbitMQ actually routes or persists durably |
| **Broker integration** | AMQP protocol, topology declaration, routing, confirms/returns, ACK/NACK, redelivery, DLX/DLQ, queue type | **Yes** | Slower due to broker startup and I/O | Full cluster fault tolerance or end-to-end system with database if the test runs only a single node |

You should organize into **many cheap unit tests**, a mandatory set of contract tests for every schema change, and a **representative number of integration tests covering both success and failure paths**. Layering does not mean contract and integration tests are mutually exclusive: a single test can check both, as long as you know what it is proving.

~~~mermaid
flowchart TB
    U["MANY UNIT TESTS<br/>logic + mocks, milliseconds"]
    C["CONTRACT TESTS<br/>schema/headers/compatibility"]
    I["BROKER INTEGRATION<br/>routing, confirms, ACK, DLQ"]
    F["CLUSTER / FAILURE TESTS<br/>quorum, reconnect, disk/network faults"]
    U --> C --> I --> F
~~~

The **cluster/failure** tier is usually a more expensive branch of integration/system tests; there is no need to run every node-killing scenario on every commit.

## 2. Build a Test Matrix Before Writing Code

Do not just take production code and ask "is there a test for this method?". With messaging, you must test **the responsibility boundaries** between publisher, broker, and consumer.

| Behavior/question | Unit | Contract | Real broker |
| --- | --- | --- | --- |
| Reject `OrderCreated` if `orderId` is missing? | **Primary** | Can check invalid payload samples | Can verify DLQ after reject |
| Does event have `eventId`, `schemaVersion`, and valid JSON format? | Yes | **Primary** | Additional raw message observation |
| Does producer call the right exchange/routing key? | **Primary** | **Primary** when destination is part of the contract | **Primary** to verify actual binding |
| Does topic pattern `order.*`/direct key route to the right queue? | Cannot confirm broker behavior | Only describes the contract | **Primary** |
| Does `mandatory=true` with an unbound key return `NO_ROUTE`? | Only tests flag/callback handler | Cannot accurately simulate broker | **Primary** |
| Publisher ACK after persistent publish to durable/quorum queue? | Tests result-handling logic | No | **Primary** |
| Consumer AUTO ACK after completion? | Tests handler, no ACK frame | No | **Primary** |
| Does manual `basicNack(requeue=false)` go to DLQ? | Can verify mock Channel call | No | **Primary** |
| Does DB effect occur only once on duplicate delivery? | **Primary** for idempotent logic | Event ID required | DB + broker integration test |
| Do retries stop after N attempts and dead-letter? | Tests policy and classifier | No | **Primary** with broker + listener |
| Does quorum queue stay operational when one node fails? | No | No | **Requires multi-node cluster**, cannot conclude from single-node RabbitMQContainer |
| Does reconnect after broker restart cause duplicate processing? | Tests state machine | No | Appropriate failure injection test |

**Tip for choosing tests:** if the assertion must contain "RabbitMQ actually did…", use a real broker; if it only contains "Java code computes/selects/calls…", start with a unit test; if it contains "do producer A and consumer B understand the same event?", use a contract test.

## 3. Sample Event Convention

Consistent example:

~~~json
{
  "eventId": "evt-1001",
  "orderId": "ORD-42",
  "schemaVersion": 1
}
~~~

Illustrative contract:

| Attribute | Value / rule |
| --- | --- |
| Exchange | `orders.events.x` |
| Routing key | `order.created` |
| Payload | JSON object, UTF-8 |
| `eventId` | Non-empty string, business-unique; kept stable across retries |
| `orderId` | Non-empty string |
| `schemaVersion` | Positive integer, consumer accepts version 1 |
| `contentType` | `application/json` |
| Optional headers | `eventType=OrderCreated`, `traceId` |
| Consumer handling | Idempotent DB write before ACK |

Do not tie the wire schema to internal Java class names as a public contract: `__TypeId__` type headers or Jackson trusted packages are **serialization configuration**, not a replacement for a versioned event contract.

### Why Must `eventId` Exist?

When the broker receives a publish but the confirm is lost, the producer may resend the same event. When the consumer has committed to the DB but the consumer ACK is lost, the broker may redeliver. A **stable** `eventId` allows consumer logic to detect duplicates. Do not generate a new event ID on each retry of the same event.

## 4. Unit Tests: No Spring Context, No Broker

The goal of unit tests is to verify logic **that can be decoupled from AMQP**, such as validation, routing decisions, and publisher behavior when mocked.

### 4.1. Domain Record and Routing Logic

~~~java
package com.example.orders;

public record OrderCreated(
    String eventId,
    String orderId,
    int schemaVersion
) {}
~~~

~~~java
package com.example.orders;

import java.util.Objects;

public final class OrderRouting {
    public static final String EXCHANGE = "orders.events.x";
    public static final String CREATED_KEY = "order.created";

    private OrderRouting() {}

    public static String routingKey(OrderCreated event) {
        Objects.requireNonNull(event, "event");
        if (event.eventId() == null || event.eventId().isBlank()
                || event.orderId() == null || event.orderId().isBlank()) {
            throw new IllegalArgumentException(
                "eventId/orderId must not be blank");
        }
        if (event.schemaVersion() != 1) {
            throw new IllegalArgumentException(
                "Unsupported schema version");
        }
        return CREATED_KEY;
    }
}
~~~

### 4.2. Publisher Receiving `RabbitTemplate` via Constructor

~~~java
package com.example.orders;

import org.springframework.amqp.rabbit.core.RabbitTemplate;

public class OrderPublisher {
    private final RabbitTemplate template;

    public OrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publish(OrderCreated event) {
        template.convertAndSend(
            OrderRouting.EXCHANGE,
            OrderRouting.routingKey(event),
            event
        );
    }
}
~~~

### 4.3. JUnit 5 + Mockito

~~~java
package com.example.orders;

import org.junit.jupiter.api.Test;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class OrderPublisherTest {

    private final RabbitTemplate template = mock(RabbitTemplate.class);
    private final OrderPublisher publisher = new OrderPublisher(template);

    @Test
    void publishesValidEventToExpectedDestination() {
        OrderCreated event = new OrderCreated("evt-1", "ORD-42", 1);

        publisher.publish(event);

        verify(template).convertAndSend(
            "orders.events.x", "order.created", event);
        verifyNoMoreInteractions(template);
    }

    @Test
    void rejectsInvalidPayloadBeforePublishing() {
        OrderCreated invalid = new OrderCreated("evt-2", "", 1);

        assertThrows(IllegalArgumentException.class,
            () -> publisher.publish(invalid));
        verifyNoInteractions(template);
    }

    @Test
    void rejectsUnknownSchemaVersion() {
        assertThrows(IllegalArgumentException.class, () ->
            OrderRouting.routingKey(
                new OrderCreated("evt-3", "ORD-42", 99)));
    }
}
~~~

**Value of the test:** proves validation and destination passed to the Spring API are correct. It does **not** prove `RabbitTemplate` serializes the record into JSON, that the exchange exists, that the queue has a binding, or that the broker received the message. `verify(...)` only records **mock invocations**.

### Which Components Should Be Mocked?

- Mock `RabbitTemplate`/`AmqpTemplate` in application service unit tests, but do not mock the domain validator and retry classifier if that is the logic under test.
- Mock the database port/gateway to test handlers ensuring "an already-processed `eventId` does not cause duplicate writes". For example, the first `markIfNew(id)` returns `true` and the second returns `false`; verify `applyBusinessChange(...)` is called only once.
- Use a mock `Channel` to verify that a MANUAL handler calls `basicAck(tag, false)` or `basicReject(tag, false)`; do **not** claim the broker requeued or dead-lettered the message.
- Avoid unit tests that depend on `Thread.sleep` or reflection into `RabbitTemplate` internals when behavior can be tested via clear interfaces.

## 5. Contract Tests: Both Services Must Understand the Same Message

A **contract test** is not a unit test of a single record. It describes the **producer ↔ consumer** boundary and should be used to prevent changes where a new producer sends data that an old consumer cannot read.

A complete contract may include:

1. **Destination:** exchange, routing key, and which queues/bindings the event relates to.
2. **Payload:** required fields, types, allowed enums/values, date-time formats, currency units, and `null` value rules.
3. **Metadata:** content type, content encoding, `messageId`, `eventType`, `schemaVersion`, correlation ID.
4. **Compatibility:** can an N-1 reader read producer N messages? Can producer N-1 still be read by consumer N?
5. **Failure behavior:** what does the consumer do with an unsupported version or invalid payload? Do not retry the same data infinitely.

### 5.1. Example Testing JSON Wire Payload Without a Broker

On the Spring Boot/Jackson 2 branch (for example Boot 3.x), use `com.fasterxml.jackson.databind.ObjectMapper`. With Boot 4.x/Jackson 3, change the imports/mapper accordingly; the JSON contract **does not change**.

~~~java
package com.example.orders;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class OrderCreatedContractTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void producerPayloadMatchesContract() throws Exception {
        OrderCreated event =
            new OrderCreated("evt-1001", "ORD-42", 1);

        byte[] json = mapper.writeValueAsBytes(event);
        JsonNode wire = mapper.readTree(json);

        assertTrue(wire.isObject());
        assertEquals("evt-1001", wire.path("eventId").asText());
        assertEquals("ORD-42", wire.path("orderId").asText());
        assertEquals(1, wire.path("schemaVersion").asInt());
        assertTrue(wire.path("schemaVersion").isIntegralNumber());
        assertEquals(3, wire.size()); // Example v1 contract
    }

    @Test
    void consumerCanReadGoldenV1Payload() throws Exception {
        // This fixture should be managed as a shared contract.
        String golden = """
          {"eventId":"evt-1001","orderId":"ORD-42","schemaVersion":1}
          """;

        OrderCreated event =
            mapper.readValue(golden, OrderCreated.class);

        assertEquals("evt-1001", event.eventId());
        assertEquals("ORD-42", event.orderId());
        assertEquals(1, event.schemaVersion());
    }
}
~~~

This is a **minimal contract test** for the payload. Asserting `wire.size()==3` represents a **closed** v1 contract in the example; if the system allows adding optional fields, replace this assertion with JSON Schema or explicit compatibility rules rather than hardcoding the field count. Producer and consumer tests should not accidentally share the same buggy serializer and both pass: use **a mutually agreed golden sample/JSON Schema**, or separate producer contract verification and consumer verification.

### 5.2. Schema Compatibility During Rolling Deployment

| Change | Risk | Contract test |
| --- | --- | --- |
| Add an **optional** field, consumer ignores unknown fields | Usually compatible if both sides allow it | Producer N creates sample, consumer N-1 reads without error |
| Remove required `orderId` | **Breaking** for old consumer | Consumer N-1 must fail contract |
| Change `orderId` from string to number | **Breaking** unless conversion rules exist | JSON Schema type check and consumer parser |
| Change `schemaVersion` without updating consumer | Consumer may misprocess | Test version routing/classification |
| Change content type from JSON to binary | Consumer converter does not understand | Check `contentType` and raw payload |
| Change routing key `order.created` → `orders.new` | Old binding does not receive | Destination contract + broker integration |
| Use Java class name in `__TypeId__` of another consumer | Creates coupling to internal package and trusted packages | Test type mapping per producer/consumer version |

**Do not use a single JVM containing identical Java classes on both sides as proof of version compatibility.** In a microservice architecture, test producer vNext against the **released consumer** (or contract/stubs from the released version).

### 5.3. Tools and Automation Levels

- JSON Schema/Avro/Protobuf: validate types/required fields, and compatibility checks can be added in CI.
- Golden messages: store `OrderCreated v1/v2` samples actually emitted by the producer; the consumer reads those samples.
- Spring Cloud Contract: defines messaging contracts, generates producer verification and consumer stubs if the stack integrates appropriately; **by default it does not** test RabbitMQ routing using only the DSL.
- Pact message contracts or equivalent frameworks: help verify message exchange contracts when appropriate.

**The job of contract tests** is to govern the format between services, not to replace broker tests or measure throughput.

## 6. Broker Integration Tests: Using a Real RabbitMQ Broker in Testcontainers

Only tests with a real broker can verify what RabbitMQ itself decides:

- Exchange type, queue declaration, binding, and routing.
- `mandatory`/`basic.return` when there is no destination queue; publisher confirm ACK/NACK.
- Consumer ACK, NACK, requeue, DLX, and `x-death`.
- Arguments such as `x-queue-type`, DLX, TTL, limits, and `PRECONDITION_FAILED` when redeclared incompatibly.

**Testcontainers** starts a dedicated RabbitMQ container for the test suite, without requiring developers to have a fixed RabbitMQ instance on `localhost:5672`. However, CI needs a compatible container runtime (Docker or a runtime supported by Testcontainers).

### 6.1. Dependencies — Choose a Consistent Testcontainers Line

Example for **Spring Boot 4.2** with RabbitMQ **AMQP 0-9-1**, JDK 17+, and **Testcontainers 2.0.x**:

~~~xml
<!-- Main dependency for applications on Boot 4.2 -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
</dependency>

<!-- Unit/integration test infrastructure -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-rabbitmq</artifactId>
    <version>2.0.5</version>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-junit-jupiter</artifactId>
    <version>2.0.5</version>
    <scope>test</scope>
</dependency>
~~~

**Version differences that must remain consistent:**

| Stack | RabbitMQ starter | Testcontainers RabbitMQ module | `RabbitMQContainer` import |
| --- | --- | --- | --- |
| Boot 3.x / AMQP 0-9-1 | `spring-boot-starter-amqp` | 1.21.x line uses `org.testcontainers:rabbitmq` | `org.testcontainers.containers.RabbitMQContainer` |
| Boot 4.2 / AMQP 0-9-1 | `spring-boot-starter-rabbitmq` | 2.0.x line uses `org.testcontainers:testcontainers-rabbitmq` | `org.testcontainers.rabbitmq.RabbitMQContainer` |

In Testcontainers 1.x, the JUnit extension is `org.testcontainers:junit-jupiter`; in the 2.x line, use `org.testcontainers:testcontainers-junit-jupiter`. Do not mix 1.x and 2.x modules just because class names look similar. Use the Testcontainers BOM or pin versions in sync with one another and with Boot.

### 6.2. Complete Test: Routing and RETURN + ACK

Create `src/test/java/com/example/orders/RabbitRoutingIT.java`. This example **only has a publisher and test code polling messages via `receive`**; it intentionally has no `@RabbitListener` on the queue to avoid a consumer competing for messages before the test reads them.

~~~java
package com.example.orders;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.rabbitmq.RabbitMQContainer;
import org.testcontainers.utility.DockerImageName;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
@SpringBootTest(
    classes = RabbitRoutingIT.TestApp.class,
    properties = {
        "spring.rabbitmq.publisher-confirm-type=correlated",
        "spring.rabbitmq.publisher-returns=true",
        "spring.rabbitmq.template.mandatory=true"
    }
)
class RabbitRoutingIT {
    static final String EXCHANGE = "test.orders.x";
    static final String QUEUE = "test.orders.q";

    @Container
    static final RabbitMQContainer RABBIT =
        new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:4.1-management")
        );

    @DynamicPropertySource
    static void rabbitProperties(DynamicPropertyRegistry properties) {
        properties.add("spring.rabbitmq.host", RABBIT::getHost);
        properties.add("spring.rabbitmq.port", RABBIT::getAmqpPort);
        properties.add(
            "spring.rabbitmq.username", RABBIT::getAdminUsername);
        properties.add(
            "spring.rabbitmq.password", RABBIT::getAdminPassword);
    }

    @Autowired RabbitTemplate rabbitTemplate;
    @Autowired RabbitAdmin rabbitAdmin;

    @BeforeEach
    void clearQueue() {
        // No other consumer competes for the queue in this test.
        rabbitAdmin.purgeQueue(QUEUE, false);
    }

    @Test
    void matchingRoutingKeyDeliversMessage() {
        rabbitTemplate.convertAndSend(
            EXCHANGE, "order.created", "ORD-42"
        );

        Message message = rabbitTemplate.receive(QUEUE, 5_000);

        assertNotNull(message);
        assertEquals(
            "ORD-42",
            new String(message.getBody(), StandardCharsets.UTF_8)
        );
    }

    @Test
    void missingBindingReturnsMessageEvenWithPublisherAck()
            throws Exception {
        CorrelationData correlation = new CorrelationData("evt-missing");

        rabbitTemplate.convertAndSend(
            EXCHANGE, "not.bound", "ORD-404", correlation
        );

        CorrelationData.Confirm confirm =
            correlation.getFuture().get(10, TimeUnit.SECONDS);

        assertTrue(confirm.isAck(),
            "Publisher ACK only proves the broker processed the publish");
        assertNotNull(correlation.getReturn(),
            "mandatory=true must RETURN when no queue is bound");
        assertEquals(312, correlation.getReturn().getReplyCode());

        // No message is delivered to the test queue via the not.bound key.
        assertNull(rabbitTemplate.receive(QUEUE, 300));
    }

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @Import(Topology.class)
    static class TestApp {}

    @Configuration(proxyBeanMethods = false)
    static class Topology {
        @Bean
        Declarables testingTopology() {
            DirectExchange exchange =
                new DirectExchange(EXCHANGE, true, false);
            Queue queue = QueueBuilder.durable(QUEUE).build();
            return new Declarables(
                exchange,
                queue,
                BindingBuilder.bind(queue).to(exchange)
                    .with("order.created")
            );
        }
    }
}
~~~

**The test proves two independent facts:** a matching key delivers the body to the real queue; an unbound key with `mandatory=true` triggers `RETURN 312 NO_ROUTE` **even though the publisher receives an ACK**. This is broker behavior; Mockito cannot prove it.

**Configuration explanation:**

- `@Container` uses a real RabbitMQ instance with a dynamically mapped port; do not hardcode `localhost:5672` in tests.
- `@DynamicPropertySource` supplies host, port, and credentials to Spring Boot. It is appropriate when not using `@ServiceConnection`; do **not** configure both in parallel for a single connection without understanding precedence.
- `@EnableAutoConfiguration` and the `Declarables` bean let Spring Boot auto-create `RabbitTemplate`, `RabbitAdmin`, and declare topology once connected.
- `@BeforeEach` purges the queue **with `noWait=false`** to reduce test isolation problems; purge only in a test vhost/container, never on production queues.
- `receive(QUEUE, timeout)` is bounded-timeout polling without needing `Thread.sleep`. Because there is no other consumer, it retrieves the exact message published in this test.
- `CorrelationData.getFuture()` waits for the broker publisher confirm and `getReturn()` observes unroutable messages. Spring AMQP guarantees the return property is set before the confirm future completes when both confirms and returns are enabled.
- `rabbitmq:4.1-management` is an example tag; you should **pin a tag or image digest** verified in CI, and add dedicated tests for the production broker version.

**Note:** The example code uses Spring Boot 4.2, Spring AMQP 4.x, and Testcontainers 2.x. If you are using Boot 3.5, change the RabbitMQ starter and Testcontainers version/module/imports according to the table above; do not copy all dependencies/imports directly across branches.

### 6.3. A Shorter Connection Way: `@ServiceConnection`

If a Spring Boot project already has the `spring-boot-testcontainers` test dependency, you can attach `@ServiceConnection` to `RabbitMQContainer`:

~~~java
@Container
@ServiceConnection
static final RabbitMQContainer rabbit =
    new RabbitMQContainer(
        DockerImageName.parse("rabbitmq:4.1-management")
    );
~~~

Boot then creates RabbitMQ connection details from the container, and `@DynamicPropertySource` in the example above can be omitted. This requires the `spring-boot-testcontainers` dependency (test scope) and importing `org.springframework.boot.testcontainers.service.connection.ServiceConnection`. **This is a variant**; do not add it to the same class already using `@DynamicPropertySource` without a specific reason.

With Spring Boot test context caching, the JUnit extension may stop the container when the test class finishes while the context is still reused. If multiple test classes share a context/container, consider managing the container as a Spring bean or using `@ImportTestcontainers` so lifecycles align. Do not treat enabling global reusable containers as the default solution for CI isolation.

## 7. Testing Consumer ACK, Retry, and DLQ on a Real Broker

The routing test above **does not** prove consumer ACK/NACK yet. To test the receiving path, you need a separate suite with a `@RabbitListener` and separate queues:

~~~text
test.orders.input.q
    ├── valid event
    │     └── listener persists result → AUTO ACK
    └── invalid schema event
          └── listener throws AmqpRejectAndDontRequeueException
                └── broker reject(requeue=false)
                      └── test.orders.dlx → test.orders.dlq
~~~

### 7.1. Dedicated Topology for Failure Tests

~~~java
@Bean
Declarables failureTopology() {
    DirectExchange source =
        new DirectExchange("test.orders.input.x", true, false);
    DirectExchange dlx =
        new DirectExchange("test.orders.dlx", true, false);
    Queue input = QueueBuilder.durable("test.orders.input.q")
        .deadLetterExchange("test.orders.dlx")
        .deadLetterRoutingKey("order.invalid")
        .build();
    Queue dlq = QueueBuilder.durable("test.orders.dlq").build();

    return new Declarables(
        source, dlx, input, dlq,
        BindingBuilder.bind(input).to(source).with("order.created"),
        BindingBuilder.bind(dlq).to(dlx).with("order.invalid")
    );
}
~~~

The snippet above is a bean method inside `@Configuration` with imports omitted to focus on topology. When testing failures, place it in a separate test app/context; do not put the listener in the `RabbitRoutingIT` suite because it will compete with `receive` for messages.

### 7.2. Listener Under Test

~~~java
@RabbitListener(
    queues = "test.orders.input.q",
    ackMode = "AUTO"
)
public void onOrderCreated(String body) {
    if (body.startsWith("invalid:")) {
        throw new AmqpRejectAndDontRequeueException(
            "Permanent validation error"
        );
    }
    orderService.recordIfNew(body); // idempotent operation
    // Return only after business handling has completed.
}
~~~

`orderService.recordIfNew` is a hypothetical business interface for illustration; mock/DB tests for it belong to the unit or system integration layer. With `AUTO`, the container ACKs after the method succeeds. If a permanent error is thrown as `AmqpRejectAndDontRequeueException`, the container typically rejects without requeue and the broker routes to the DLQ if topology is configured properly.

### 7.3. Assertions to Perform

| Case | Publish | Broker/consumer assertion |
| --- | --- | --- |
| Valid | `"ORD-42"` | Business handler called once; queue holds no unacked messages once settled |
| Poison message | `"invalid:missing-id"` | Message routed to `test.orders.dlq`; `x-death.reason=rejected`; no infinite requeue |
| Transient error | Dependency throws on initial attempts | Retries up to limit, eventually ACKs if recovered; if exhausted, rejects/parks per policy |
| ACK lost after DB commit | Force-close connection in test environment | Redelivery may occur; business effect not duplicated thanks to `eventId` |
| Invalid manual ACK | Use wrong tag or double ACK in a safe suite | Channel fails with `unknown delivery tag`; this is a separate negative test, not mixed into the happy-path suite |

**Synchronizing asynchronous tests:** use `CountDownLatch` or Awaitility with a timeout. Do not replace it with `Thread.sleep(2000)` and hope the callback always finishes. Use a timeout large enough for container startup/CI, yet bounded so failing tests do not hang.

Example of a unit/integration assertion verifying a callback was invoked:

~~~java
CountDownLatch handled = new CountDownLatch(1);
// Test double / spy of the business service calls countDown() when invoked.
assertTrue(handled.await(10, TimeUnit.SECONDS));
~~~

For DLQ, tests can use `rabbitTemplate.receive(DLQ, timeout)` **when no consumer reads from the DLQ**. Inspect raw `x-death` headers after reading; avoid polling twice and accidentally acknowledging/deleting the message on the first read. If using Spring AMQP's `RabbitListenerTestHarness`, note that the listener must have an `id` to support spy/advice; do not use `Thread.sleep` or spy on a `final` method.

## 8. Independent Contract Tests for Publisher and Consumer

In a multi-microservice team, two independent flows are needed:

**Producer-side verification:** call the method that emits `OrderCreated` and verify the message has body, headers, and destination matching the published contract. You can use a test adapter/contract verifier without a broker, as long as it captures the actual message from the producer's serializer.

**Consumer-side verification:** feed a **golden message from the released producer** into the consumer's converter/handler, checking mapping and behavior with old/unsupported `schemaVersion` values. You can use a message stub or a RabbitMQ test broker to go through the real listener.

~~~mermaid
flowchart LR
    CONTRACT["Contract v1<br/>schema + headers + destination"]
    P["Producer candidate"] -->|wire message| PV["Producer contract verification"]
    PV --> CONTRACT
    CONTRACT --> CV["Consumer contract verification"]
    CV --> CS["Consumer released/candidate"]
    PV --> IT["Broker integration<br/>routing + ACK"]
    CV --> IT
~~~

### Distinction from Testing Two Services Running Together

Running producer vNext alongside consumer vNext and passing is **not enough** for rolling deployments. During deployment, the new producer may send while the old consumer is still running, and queues may still hold messages from the old version. At minimum, a **cross-version compatibility matrix** is required:

| Producer | Consumer | Test needed? | Why |
| --- | --- | --- | --- |
| v1 | v1 | Yes | Baseline |
| v2 | v2 | Yes | New functionality |
| v2 | v1 | **Yes** | Rolling deploy: producer upgraded first |
| v1 | v2 | **Yes** | Queue backlog contains old messages |

For major incompatible changes, bump the schema/event type version or routing destination in a planned manner rather than trying to make the old consumer understand the new payload.

## 9. Testing Quorum Queues, Retries, and Failover Requires Another Environment

A single-node `RabbitMQContainer` is a real broker, but it is **not a RabbitMQ cluster**. It is enough to test:

- Routing, `basic.consume`, confirm/return, ACK/NACK, and dead-lettering on a single node.
- Exchange/queue/binding declaration errors.
- Some quorum queue semantics if the queue is validly created on the test node.

It does **not** prove:

- Leader election when a node is lost.
- Quorum remaining intact when a replica is lost.
- Replication across a multi-node cluster having completed properly.
- Network partitions, loss of quorum, publisher/consumer failover, or recovery when another node is elected.

To verify these behaviors, you need a **multi-node Testcontainers cluster or a dedicated test broker environment**, with Erlang cookie/distribution, hostnames, stream/quorum policies, persistent storage, and fault injection tools configured like production. Node-killing scenarios should run in **nightly/staging** jobs, not in every unit-test PR.

### Watch Out for Two-Layer Retries

RabbitMQ and Spring can retry simultaneously:

1. Retries **inside the Spring listener** (same delivery, multiple business handler invocations).
2. `requeue=true` NACK from the consumer causing the broker to **redeliver**.
3. DLQ/TTL/re-publishing back to the source queue.
4. Publisher resending because the confirm outcome was unclear.

If a test only counts how many times the handler logs "failed" without distinguishing these four layers, conclusions about `maxAttempts` or quorum delivery limits can be wrong. You must log/measure **eventId**, message ID, `redelivered`, `x-delivery-count`/`x-death` as applicable, and the number of business effect executions.

**Do not use fake manual ACKs in unit tests as evidence of broker delivery counts.** That requires real protocol interaction and, for cluster delivery limits/failover, a multi-node environment.

## 10. Organizing Test Suites and CI to Avoid Flaky Tests

A suggested structure:

~~~text
src/test/java/com/example/orders/
├── unit/
│   ├── OrderRoutingTest.java
│   ├── OrderPublisherTest.java
│   └── IdempotentOrderHandlerTest.java
├── contract/
│   ├── OrderCreatedContractTest.java
│   └── JsonCompatibilityTest.java
└── integration/
    ├── RabbitRoutingIT.java
    ├── RabbitConfirmReturnIT.java
    ├── RabbitListenerAckIT.java
    └── RabbitDeadLetterIT.java
~~~

Here the filenames are **a suggested structure for a practice project**; no extra files are required in this lesson.

### CI Strategy

| Phase | Tests | When to run | Pass criteria |
| --- | --- | --- | --- |
| Fast PR | Unit + contract | Every commit/PR | No validation/schema/routing mapping errors |
| Broker PR | 1-node Testcontainers | Every PR if CI has container runtime, or pre-merge gate | Routing/confirm/ACK/DLX actually correct |
| Nightly / release | Full integration + cluster/fault injection | Nightly, before release | Quorum/recovery, idempotency, and loss window match SLO |
| Staging | E2E producer + broker + consumer + DB | Before production | Business effects, compatibility, and observability |

### Seven Rules for Stable Tests

1. **Pin the broker image/version** (ideally by digest if CI is strict). Do not use `latest` arbitrarily because semantics may change after updates.
2. **Independent resources:** each suite gets its own exchange/queue prefix or vhost, preventing parallel tests from purging/consuming the same queue.
3. **Do not run competing consumers** when a test wants to `receive` a specific message. If a listener is needed, use a different queue and verify the handler callback rather than polling and listening on the same queue.
4. **No fixed sleeps:** use `CountDownLatch`, Awaitility, or bounded `receive(queue, timeout)`. Log timeouts and broker state on failure.
5. **Assert only what is guaranteed:** do not expect confirms to always arrive in order, and do not expect an ACKed publish to already be finished on the consumer.
6. **Keep container lifecycle aligned with Spring context caching**; avoid reusing a context pointing to a stopped container. Do not enable reusable containers to mask resource isolation bugs.
7. **Do not test broker restarts/kills on queues shared** with teammates or production. Fault injection belongs strictly in an intentional environment with cleanup.

### Managing Test Data

- Generate a unique `eventId` per test; do not share IDs across parallel tests.
- Purge queues between tests **only when certain no other consumers or producers exist**; purging a production queue is a data-loss operation.
- In retry and DLQ tests, avoid using "get message" in the Management UI, which removes the message before assertions run.
- When testing `PRECONDITION_FAILED` due to redeclaring with different attributes, create a dedicated channel/connection so you do not break sessions used by other tests.
- Record broker version, Spring AMQP/Java client version, and container logs on test failures to trace changes.

## 11. Assertions That a Green Test Does Not Prove

| Green test | **Does not** prove |
| --- | --- |
| `verify(rabbitTemplate).convertAndSend(...)` passes | Exchange exists, binding is correct, broker received message |
| JSON Schema contract passes | Message was routed to queue or consumer ACKed |
| `rabbitTemplate.receive(...)` returns expected body | Publisher confirm was enabled, business consumer committed database |
| Publisher `confirm.isAck()` | Message was not returned or a consumer processed it |
| No `redelivered=true` observed in one test run | Duplicates cannot happen on connection loss |
| Message has `x-death.reason=rejected` | Replay/DLQ workflow is durable across all failures |
| Single-node RabbitMQContainer works | Quorum can survive node/partition faults |
| New consumer reads new events fine | Old consumer can still read events sent by new producer |

This is why you must state **the proposition to be proved** before choosing the test level.

## 12. Hands-on Exercises by Level

### Lab A — Unit (No Broker)

1. Create `OrderCreated`, `OrderRouting`, and `OrderPublisher` as in section 4.
2. Write tests for valid input, blank `orderId`, blank `eventId`, and unsupported `schemaVersion`.
3. Mock `RabbitTemplate` and verify exact exchange/routing key/object.
4. Add an idempotency service with a fake repository; send the same `eventId` twice and confirm only one business effect occurs.

**Pass:** no Docker needed; tests run fast with no network dependency.

### Lab B — Contract (No Broker)

1. Pin a `OrderCreated v1` JSON sample and list required fields, types, content type, and destination.
2. Verify the producer generates a body satisfying the contract.
3. Verify the current consumer decodes **a golden message from the previous version**.
4. Add an optional `sourceSystem` field in version 2; test whether consumer v1 can read it. If not, choose an upgrade/message versioning strategy.
5. Change `orderId` to a number as an intentional breaking change; the test must fail.

**Pass:** the contract between two services is verified independently, not merely by sharing DTO classes in the same repo.

### Lab C — Real Broker

1. Start `RabbitRoutingIT` with Testcontainers and verify a message with a matching key reaches the queue.
2. Send an unbound key with `mandatory=true`; verify **`RETURN 312 NO_ROUTE` and publisher ACK** coexist.
3. Using a separate suite, create DLX/DLQ. Have the listener reject an invalid message without requeue and verify `x-death.reason=rejected`.
4. Simulate the listener succeeding in processing while its ACK is lost; verify idempotency for `eventId`.
5. Create a quorum queue in a suitable test environment and verify the queue type, but **do not claim failover is tested** if only a single node is present.

**Pass:** assertions rely on a real broker, use timeouts, and do not consume messages in one test via two competing consumers.

### Lab D — Cluster / Staging

1. Provision a cluster of at least three nodes **dedicated to testing**; create a quorum queue with the appropriate replica count.
2. Send persistent messages with publisher confirms and process them with manual consumer ACKs.
3. Fail one follower and verify the cluster still operates while quorum holds.
4. Test leader failover, recovery, duplicate delivery, metrics, and DLQ according to the actual broker version.
5. Repeat when quorum is lost to understand the limits, then restore the node following the runbook.

**Pass:** conclusions are based on real node roles/quorum, broker logs, and end-to-end data; not based solely on a single Testcontainers container.

## 13. References

- [Spring AMQP — Testing Support](https://docs.spring.io/spring-amqp/reference/testing.html): `@RabbitListenerTest`, `RabbitListenerTestHarness`, `@RabbitAvailable`, and test support.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData.getFuture()`, `getReturn()`, confirms, and returns.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@ServiceConnection`, `@DynamicPropertySource`, context caching, and container lifecycle.
- [Testcontainers Java — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/): RabbitMQ module/versions and starting the broker.
- [Testcontainers — JUnit 5 Quickstart](https://java.testcontainers.org/quickstart/junit_5_quickstart/): `@Testcontainers`, `@Container`, dependencies.
- [Spring Framework — DynamicPropertySource](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/dynamic-property-sources.html): loading dynamic container connection details into the Spring context.
- [Spring Cloud Contract — Messaging](https://docs.spring.io/spring-cloud-contract/reference/project-features-messaging.html): messaging contracts, producer verification, consumer stubs.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): distinct guarantees of consumer ACK and publisher confirm.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): connection loss, republishing, and duplicates.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers) and [Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): mandatory returns and dead-letter reliability.

> **Takeaway:** **Unit tests** prove application logic and calls; **contract tests** prove producer and consumer understand the same wire message; **broker integration tests** prove RabbitMQ actually routes, confirms, ACKs/NACKs, and dead-letters. When you need to prove quorum/failover, you must extend tests to a **multi-node cluster**. A green test is only as valuable as the behavior it actually observes.
