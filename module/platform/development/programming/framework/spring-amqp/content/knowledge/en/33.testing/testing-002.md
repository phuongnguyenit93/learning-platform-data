# Mocking RabbitTemplate and Testing Business Routing Rules

## 1. Why Test Routing Before Running RabbitMQ?

In the **SPRING_AMQP** module, producers typically use `RabbitTemplate` to send events via an **exchange** and **routing key**; RabbitMQ uses **bindings** to route messages to queues, and `@RabbitListener` handles asynchronous processing on the consumer side. The system also needs publisher confirms, consumer ACKs, retries, dead-lettering, transactions, and observability to withstand real-world failures.

However, even when the broker connection is completely healthy, business behavior can still be wrong because the producer chooses the **wrong exchange**, mistypes a **routing key**, or emits more/fewer messages than specified.

For example, an Order service has the following policy:

- `CREATED` events are sent to exchange `orders.events` with key `order.vn.created` or `order.sg.created` depending on the region.
- `CANCELLED` events use exchange `orders.events` and the corresponding key `order.vn.cancelled`.
- `PAID` events use exchange `billing.events` with key `payment.vn.paid`.
- Specifically, paid orders with a value **of 10,000,000 VND or more** must send **one additional message** to exchange `risk.events`, key `risk.vn.review`, after the primary payment message.
- The payload must preserve `eventId`, `orderId`, and data; every publish must attach `messageId`, business key, and schema version.

These are **business routing rules**. We need to prove these decisions with fast, deterministic tests **without needing a broker**. Mockito lets us create a fake (mock) `RabbitTemplate`, call the real service, and inspect **how it requested the publish**.

**Boundary to understand from the start:** a mock verifies *Java calls to RabbitTemplate*; it **does not verify** that the exchange or binding actually exists, that RabbitMQ received the message, that a queue received a delivery, or that `@RabbitListener` committed to the database. Those belong to integration/end-to-end test layers.

### Learning Objectives

After this lesson, you will know how to:

1. Separate the `exchange + routingKey` decision into a **pure function** that can be tested with a data table.
2. Use **JUnit 5 + Mockito** to mock `RabbitTemplate`, invoke the real producer, and assert the exact exchange, key, payload, call count, and order.
3. Use `ArgumentCaptor<MessagePostProcessor>` to inspect headers, `messageId`, and delivery mode; understand why a mock does not automatically run the postprocessor.
4. Test **no-publish** cases (validation failures), `AmqpException` failures, multi-destination publishing, and the risk of partial success.
5. Avoid test bugs caused by `convertAndSend` overloads, `any()` matchers, brittle implementation-detail tests, or attempting to mock all of RabbitMQ.
6. Choose accurately between **unit tests**, `TestRabbitTemplate`, `@RabbitListenerTest`, and integration tests with a real broker.
7. Build a test matrix that adequately covers routing policies, boundary values, message metadata, and critical failure paths.

## 2. Testing Boundaries: What Exactly Are We Testing?

```mermaid
flowchart LR
    A["Business event"]
    B["OrderRoutingPolicy<br/>selects destinations"]
    C["OrderEventPublisher<br/>RabbitTemplate"]
    D["RabbitMQ exchange + binding"]
    E["Queue"]
    F["@RabbitListener"]
    G["Database"]
    A --> B --> C --> D --> E --> F --> G
    T1["Unit test: policy"]
    T2["Mockito: verify publish calls"]
    T3["Integration: real broker"]
    T1 -.-> B
    T2 -.-> C
    T3 -.-> D
    T3 -.-> E
    T3 -.-> F
```

| Test Type | Runs Broker? | Can Assert | **Cannot** Assert |
|---|---|---|---|
| `OrderRoutingPolicy` unit test | No | Event → exchange/key mapping; boundary conditions | That `RabbitTemplate` was actually called |
| Publisher unit test with mock `RabbitTemplate` | No | Call count, arguments, header logic inside callback, exception paths | Network, real converter, actual bindings, confirms/returns |
| Real converter test, no broker | No | DTO → bytes/content type/headers per configured converter | Broker acceptance or successful routing |
| `TestRabbitTemplate` in Spring Rabbit Test | No | Direct listener invocation by **queue name** inside Spring context | Real exchange/binding routing; publisher confirms/returns |
| `@RabbitListenerTest`/harness | Depends on context setup | Tracks listener invocations and outcomes; can use broker or test setup | Automatically proving exchange business routing |
| Integration test via real RabbitMQ | Yes | Exchange/binding/queue, real serialization, consumption, some confirms/DLQ/retries | Proving full SLAs or exactly-once without testing failure windows |

**Do not let a green Mockito unit test create the illusion that the topology has been verified.** If the policy uses exchange `billing.events` while infrastructure only declares `billing.event`, the unit test can pass because both production code and expected value are wrong together. An integration test verifying the topology contract against a real broker is required.

## 3. Reference Tools and Versions

Examples use **Java 17+, Spring Boot 3.4+/Spring AMQP 3.x, JUnit Jupiter 5, and Mockito 5**. Core APIs `RabbitTemplate.convertAndSend(...)` and `MessagePostProcessor` are stable across Spring AMQP releases. For Spring Boot 4.x/Spring AMQP 4.x, use the compatible BOM and APIs rather than mixing versions manually.

In Maven, `spring-boot-starter-amqp` is used for application code and `spring-boot-starter-test` for unit tests:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

`spring-boot-starter-test` typically provides JUnit Jupiter, Mockito, and AssertJ managed by Boot's BOM. When testing only pure functions and mocks, you **do not need** a RabbitMQ container, Docker, a connection factory, or `@SpringBootTest`.

If you want brokerless listener tests with `TestRabbitTemplate` or `RabbitListenerTestHarness`, also include `spring-rabbit-test`; these are introduced in section 12.

### 3.1. Class Structure for the Examples

The code snippets below assume the same `com.example.orders` package and are organized into separate Java files by class name:

```text
src/main/java/com/example/orders/
  Region.java
  OrderStage.java
  OrderEvent.java
  Route.java
  OrderRoutingPolicy.java
  OrderEventPublisher.java

src/test/java/com/example/orders/
  OrderRoutingPolicyTest.java
  OrderEventPublisherTest.java
```

In production, `Route` and `OrderRoutingPolicy` can live in the domain/application layer; `OrderEventPublisher` is an adapter at the messaging boundary. Do not write Spring configuration or invoke a broker in pure unit tests.

## 4. Designing Routing Rules as a Pure Function

### 4.1. Event Model

```java
public enum Region {
    VN, SG
}
```

```java
public enum OrderStage {
    CREATED, PAID, CANCELLED
}
```

```java
import java.math.BigDecimal;

public record OrderEvent(
        String eventId,
        String orderId,
        Region region,
        OrderStage stage,
        BigDecimal amount
) {}
```

`OrderEvent` is an immutable Java record. In this example `amount` is standardized in **VND**, the same unit as the risk check threshold. Never compare amounts in different currencies (USD, SGD, VND) directly against the same threshold without explicit conversion and clear rules.

### 4.2. Routing Result

```java
public record Route(String exchange, String routingKey) {}
```

One event may lead to **one or more** destinations; use `List<Route>` instead of a single `String routingKey` to test intentional fan-out cases.

### 4.3. Business Policy

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Locale;

public final class OrderRoutingPolicy {

    static final BigDecimal RISK_THRESHOLD =
            new BigDecimal("10000000");

    public List<Route> routes(OrderEvent event) {
        validate(event);

        String region = event.region().name()
                .toLowerCase(Locale.ROOT);

        return switch (event.stage()) {
            case CREATED -> List.of(
                    new Route("orders.events",
                            "order." + region + ".created")
            );
            case CANCELLED -> List.of(
                    new Route("orders.events",
                            "order." + region + ".cancelled")
            );
            case PAID -> {
                Route payment = new Route(
                        "billing.events",
                        "payment." + region + ".paid");

                if (event.amount().compareTo(RISK_THRESHOLD) >= 0) {
                    yield List.of(
                            payment,
                            new Route("risk.events",
                                    "risk." + region + ".review")
                    );
                }

                yield List.of(payment);
            }
        };
    }

    private static void validate(OrderEvent event) {
        if (event == null
                || event.eventId() == null
                || event.eventId().isBlank()
                || event.orderId() == null
                || event.orderId().isBlank()
                || event.region() == null
                || event.stage() == null
                || event.amount() == null
                || event.amount().signum() < 0) {
            throw new IllegalArgumentException("Invalid order event");
        }

        if (event.stage() == OrderStage.PAID
                && event.amount().signum() == 0) {
            throw new IllegalArgumentException(
                    "PAID event must have positive amount");
        }
    }
}
```

Intended invariants:

- `CREATED` and `CANCELLED` always go to `orders.events`.
- `PAID` always goes to `billing.events`.
- `PAID` with `amount >= 10,000,000` sends **two messages**: billing first, risk second.
- Regions `VN` and `SG` form a routing key segment, lowercased with `Locale.ROOT` for deterministic output.
- Events missing ID, region, stage, or with negative amount are rejected **before publishing**.
- A `PAID` event must have a positive amount.

This is a pure function: it reads no environment variables, calls no broker, touches no database, and depends on neither time nor randomness. Therefore, small tests run fast and pinpoint bugs directly to the policy.

**Distinction:** the `List<Route>` represents **the publishes the application intends to perform**; it does not mean RabbitMQ guarantees all destinations receive messages as an atomic transaction.

## 5. Unit Testing Routing Rules Directly

A pure policy should be tested directly before testing interactions with `RabbitTemplate`.

### 5.1. Case Table

| Event | Region | Amount | Exchange → routing key | Destinations |
|---|---|---:|---|---:|
| CREATED | VN | 500,000 | `orders.events → order.vn.created` | 1 |
| CREATED | SG | 500,000 | `orders.events → order.sg.created` | 1 |
| CANCELLED | VN | 0 | `orders.events → order.vn.cancelled` | 1 |
| PAID | VN | 9,999,999 | `billing.events → payment.vn.paid` | 1 |
| PAID | VN | 10,000,000 | `billing.events → payment.vn.paid` and `risk.events → risk.vn.review` | 2 |
| PAID | SG | 10,000,001 | `billing.events → payment.sg.paid` and `risk.events → risk.sg.review` | 2 |
| PAID | VN | 0 | Validation error | 0 |

Values `9,999,999`, `10,000,000`, and `10,000,001` are the most critical **boundary values**: they verify the `>=` condition rather than `>` or `<=`.

### 5.2. Parameterized Test with JUnit 5

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import java.util.List;
import java.util.stream.Stream;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class OrderRoutingPolicyTest {

    private final OrderRoutingPolicy policy =
            new OrderRoutingPolicy();

    static Stream<Arguments> routingCases() {
        return Stream.of(
            Arguments.of(
                new OrderEvent("E1", "O1", Region.VN,
                        OrderStage.CREATED, new BigDecimal("500000")),
                List.of(new Route("orders.events",
                        "order.vn.created"))
            ),
            Arguments.of(
                new OrderEvent("E2", "O2", Region.SG,
                        OrderStage.CREATED, new BigDecimal("500000")),
                List.of(new Route("orders.events",
                        "order.sg.created"))
            ),
            Arguments.of(
                new OrderEvent("E3", "O3", Region.VN,
                        OrderStage.CANCELLED, BigDecimal.ZERO),
                List.of(new Route("orders.events",
                        "order.vn.cancelled"))
            ),
            Arguments.of(
                new OrderEvent("E4", "O4", Region.VN,
                        OrderStage.PAID,
                        new BigDecimal("9999999")),
                List.of(new Route("billing.events",
                        "payment.vn.paid"))
            ),
            Arguments.of(
                new OrderEvent("E5", "O5", Region.VN,
                        OrderStage.PAID,
                        new BigDecimal("10000000")),
                List.of(
                    new Route("billing.events",
                            "payment.vn.paid"),
                    new Route("risk.events",
                            "risk.vn.review")
                )
            ),
            Arguments.of(
                new OrderEvent("E6", "O6", Region.SG,
                        OrderStage.PAID,
                        new BigDecimal("10000001")),
                List.of(
                    new Route("billing.events",
                            "payment.sg.paid"),
                    new Route("risk.events",
                            "risk.sg.review")
                )
            )
        );
    }

    @ParameterizedTest
    @MethodSource("routingCases")
    void selectsExpectedDestinations(
            OrderEvent event, List<Route> expected) {

        assertEquals(expected, policy.routes(event));
    }
}
```

`record Route` implements `equals()`/`hashCode()` over its components, so `assertEquals(expected, actual)` compares both contents and **element order** in the `List`. This is useful because the example requires billing to be sent before risk.

If the risk route does not require a strict ordering, specify that contract explicitly and use an order-independent assertion; avoid making tests brittle over an implementation order that has no business meaning.

### 5.3. Testing Invalid Data

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class OrderRoutingValidationTest {
    private final OrderRoutingPolicy policy =
            new OrderRoutingPolicy();

    @Test
    void rejectsPaidEventWithZeroAmount() {
        OrderEvent invalid = new OrderEvent(
                "E1", "O1", Region.VN, OrderStage.PAID,
                BigDecimal.ZERO);

        assertThrows(IllegalArgumentException.class,
                () -> policy.routes(invalid));
    }

    @Test
    void rejectsMissingRoutingDimension() {
        OrderEvent invalid = new OrderEvent(
                "E2", "O2", null, OrderStage.CREATED,
                BigDecimal.ONE);

        assertThrows(IllegalArgumentException.class,
                () -> policy.routes(invalid));
    }

    @Test
    void rejectsNullEvent() {
        assertThrows(IllegalArgumentException.class,
                () -> policy.routes(null));
    }
}
```

These tests verify the policy. No `RabbitTemplate` is involved; no Spring context, Docker, or network is needed.

## 6. Real Adapter: OrderEventPublisher Using RabbitTemplate

Once the policy determines the destinations, the publisher sends the payload and attaches metadata. Separating this class from the policy makes interaction tests crystal clear.

```java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public final class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;
    private final OrderRoutingPolicy routingPolicy;

    public OrderEventPublisher(
            RabbitTemplate rabbitTemplate,
            OrderRoutingPolicy routingPolicy) {
        this.rabbitTemplate = rabbitTemplate;
        this.routingPolicy = routingPolicy;
    }

    public void publish(OrderEvent event) {
        // Compute all routes and validate before sending anything.
        for (Route route : routingPolicy.routes(event)) {
            rabbitTemplate.convertAndSend(
                    route.exchange(),
                    route.routingKey(),
                    event,
                    message -> {
                        message.getMessageProperties()
                                .setMessageId(event.eventId());
                        message.getMessageProperties().setHeader(
                                "x-business-key",
                                "order:" + event.orderId());
                        message.getMessageProperties().setHeader(
                                "x-schema-version", "1");
                        message.getMessageProperties().setDeliveryMode(
                                MessageDeliveryMode.PERSISTENT);
                        return message;
                    }
            );
        }
    }
}
```

In Spring, this class can be a `@Service` with constructor-injected `RabbitTemplate` and policy beans. To keep the unit test example simple, it is a plain Java class; runtime behavior does not depend on the annotation.

**Remember the `convertAndSend` overloads**:

```java
// 3 arguments: without MessagePostProcessor
rabbitTemplate.convertAndSend(exchange, routingKey, event);

// 4 arguments: with MessagePostProcessor
rabbitTemplate.convertAndSend(
        exchange, routingKey, event, messagePostProcessor);

// 5 arguments: MessagePostProcessor + CorrelationData for confirms
rabbitTemplate.convertAndSend(
        exchange, routingKey, event,
        messagePostProcessor, correlationData);
```

Mockito distinguishes overloads by Java signature. A test calling `verify(template).convertAndSend(exchange, key, payload)` will **not match** code calling the 4-argument overload; that is a common test mistake.

## 7. Mocking RabbitTemplate with MockitoExtension

### 7.1. Testing Without Booting a Spring Context

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.same;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.amqp.core.MessagePostProcessor;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

@ExtendWith(MockitoExtension.class)
class OrderEventPublisherTest {

    @Mock
    private RabbitTemplate rabbitTemplate;

    private OrderEventPublisher publisher;

    @BeforeEach
    void setUp() {
        publisher = new OrderEventPublisher(
                rabbitTemplate, new OrderRoutingPolicy());
    }

    @Test
    void sendsCreatedEventToOrdersExchange() {
        OrderEvent event = new OrderEvent(
                "E1001", "O1001", Region.VN, OrderStage.CREATED,
                new BigDecimal("500000"));

        publisher.publish(event);

        verify(rabbitTemplate).convertAndSend(
                eq("orders.events"),
                eq("order.vn.created"),
                same(event),
                any(MessagePostProcessor.class));

        verifyNoMoreInteractions(rabbitTemplate);
    }

    @Test
    void sendsPaidEventToBillingOnlyBelowThreshold() {
        OrderEvent event = new OrderEvent(
                "E1002", "O1002", Region.VN, OrderStage.PAID,
                new BigDecimal("9999999"));

        publisher.publish(event);

        verify(rabbitTemplate).convertAndSend(
                eq("billing.events"),
                eq("payment.vn.paid"),
                same(event),
                any(MessagePostProcessor.class));

        verifyNoMoreInteractions(rabbitTemplate);
    }

    @Test
    void sendsHighValuePaidEventToBillingThenRisk() {
        OrderEvent event = new OrderEvent(
                "E1003", "O1003", Region.SG, OrderStage.PAID,
                new BigDecimal("10000000"));

        publisher.publish(event);

        InOrder order = inOrder(rabbitTemplate);
        order.verify(rabbitTemplate).convertAndSend(
                eq("billing.events"),
                eq("payment.sg.paid"),
                same(event),
                any(MessagePostProcessor.class));
        order.verify(rabbitTemplate).convertAndSend(
                eq("risk.events"),
                eq("risk.sg.review"),
                same(event),
                any(MessagePostProcessor.class));
        order.verifyNoMoreInteractions();
    }

    @Test
    void doesNotPublishInvalidEvent() {
        OrderEvent invalid = new OrderEvent(
                "", "O1004", Region.VN, OrderStage.PAID,
                new BigDecimal("500000"));

        assertThrows(IllegalArgumentException.class,
                () -> publisher.publish(invalid));

        verifyNoInteractions(rabbitTemplate);
    }
}
```

This is a **test of the real producer with a fake RabbitTemplate**:

- `@Mock` creates a mock without opening any TCP connection.
- `@ExtendWith(MockitoExtension.class)` manages Mockito for JUnit 5.
- `@BeforeEach` constructs the real service; `@InjectMocks` is unnecessary when dependencies can be passed explicitly via constructor.
- `verify(...)` asserts the exact exchange, routing key, payload object, and overload called.
- `verifyNoMoreInteractions(...)` catches unwanted extra sends, such as routing to `risk.events` when the amount is below the threshold.
- `InOrder` verifies the two publish calls **happened in order**; it **does not prove** the broker confirmed the messages in order or that all destinations succeeded together.

### 7.2. Understanding Matchers Properly

| Matcher | Meaning | When to use |
|---|---|---|
| `eq("orders.events")` | Value equals the expected string | Exchange/routing key contract |
| `same(event)` | Exact same object instance | Publisher forwards the record as-is without transformation |
| `argThat(e -> ...)` | Checks object properties against a predicate | Producer builds a different payload object |
| `any(MessagePostProcessor.class)` | Non-null callback of type MPP | 4-argument overload |
| `isNull()` | Null argument | When the contract explicitly allows null |
| `times(2)` | A method/call pattern occurred exactly twice | Verifying interaction count |
| `never()` | Zero calls matching the pattern | Proving forbidden routes are not used |
| `verifyNoInteractions(template)` | No calls at all on the mock | Invalid input was blocked before sending |

**Mockito rule:** when using a matcher for **one** argument in a `verify`/`when` call, all remaining arguments must also be wrapped in appropriate matchers; never mix `eq(exchange)` with a raw literal `routingKey` in the same call.

**Do not scatter `any()` everywhere:** the following test can pass even when routing is wrong:

```java
verify(rabbitTemplate).convertAndSend(
        anyString(), anyString(), any(),
        any(MessagePostProcessor.class));
```

It only proves a signature-compatible call happened, not the **business routing rules**. When the contract specifies an exact exchange/key, use `eq(...)`.

### 7.3. Testing Boundary Events

High-value tests should cover at least three points:

```text
amount = 9_999_999   -> billing only
amount = 10_000_000  -> billing + risk
amount = 10_000_001  -> billing + risk
```

The point **right at the threshold** catches "`>`" instead of "`>=`" bugs. Every branch can be tested in the pure routing policy test; publisher tests should keep a few representative cases to prove **the decision translates into `RabbitTemplate` calls**.

## 8. Capturing Payloads and Inspecting MessagePostProcessor

### 8.1. Why Verifying Callback Presence Is Not Enough

The publisher calls:

```java
rabbitTemplate.convertAndSend(
    route.exchange(), route.routingKey(),
    event, message -> {
        message.getMessageProperties().setMessageId(event.eventId());
        return message;
    });
```

When `RabbitTemplate` is a default mock, Mockito **does not invoke the converter or the `MessagePostProcessor` lambda**. Thus:

```java
verify(rabbitTemplate).convertAndSend(
        eq("billing.events"), eq("payment.vn.paid"),
        same(event), any(MessagePostProcessor.class));
```

only confirms a callback was passed; it does not prove the callback actually sets `messageId` or the right headers. You must **capture the callback** and invoke it on a synthetic `Message` in the unit test.

### 8.2. ArgumentCaptor for MessagePostProcessor

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.same;
import static org.mockito.Mockito.verify;

import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;

import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessagePostProcessor;
import org.springframework.amqp.core.MessageProperties;

@Test
void attachesExpectedMetadataToPublishedMessage() {
    OrderEvent event = new OrderEvent(
            "E2001", "O2001", Region.VN, OrderStage.PAID,
            new BigDecimal("500000"));

    publisher.publish(event);

    ArgumentCaptor<MessagePostProcessor> processorCaptor =
            ArgumentCaptor.forClass(MessagePostProcessor.class);

    verify(rabbitTemplate).convertAndSend(
            eq("billing.events"),
            eq("payment.vn.paid"),
            same(event),
            processorCaptor.capture());

    Message before = new Message(
            "{}".getBytes(StandardCharsets.UTF_8),
            new MessageProperties());

    Message after =
            processorCaptor.getValue().postProcessMessage(before);

    assertSame(before, after);
    assertEquals("E2001",
            after.getMessageProperties().getMessageId());
    assertEquals("order:O2001",
            after.getMessageProperties().getHeaders()
                    .get("x-business-key"));
    assertEquals("1",
            after.getMessageProperties().getHeaders()
                    .get("x-schema-version"));
    assertEquals(MessageDeliveryMode.PERSISTENT,
            after.getMessageProperties().getDeliveryMode());
}
```

The snippet above is a **method added to `OrderEventPublisherTest`** from section 7: it uses the `publisher` and `rabbitTemplate` fields declared there. Do not copy it as a standalone top-level file without adding the class and setup.

When production switches to the 5-argument overload with `CorrelationData`, update the capture signature accordingly. Never force production code to keep the old overload just to keep a test green.

### 8.3. What Does Payload Capture Mean?

`same(event)` fits when the adapter is expected to pass **the exact object** provided by the caller. If the producer builds a new event envelope or transforms the payload before publishing, `same` is too rigid. In that case use `ArgumentCaptor<OrderEvent>`:

```java
ArgumentCaptor<OrderEvent> payloadCaptor =
        ArgumentCaptor.forClass(OrderEvent.class);

verify(rabbitTemplate).convertAndSend(
        eq("orders.events"),
        eq("order.vn.created"),
        payloadCaptor.capture(),
        any(MessagePostProcessor.class));

assertEquals("E1001", payloadCaptor.getValue().eventId());
assertEquals("O1001", payloadCaptor.getValue().orderId());
```

This is also a **method fragment** using the same test class, assuming the publisher sent the CREATED event with the IDs above. When the real payload is mapped to a different DTO, capture the payload type that `RabbitTemplate` actually receives.

**Do not assert JSON bytes using only a mock `RabbitTemplate`.** Mockito does not run `MessageConverter`. To verify content type, encoding, JSON schema, and field naming, test the real converter or write a dedicated integration test.

## 9. Testing Send Failures, No-Sends, and Partial Sends

### 9.1. Stubbing a Void Method

`RabbitTemplate.convertAndSend(...)` returns `void`. Mockito cannot use `when(template.convertAndSend(...)).thenThrow(...)` because the method has no return value. Use `doThrow(...).when(mock)`.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.MessagePostProcessor;

@Test
void propagatesTransportFailureToCaller() {
    OrderEvent event = new OrderEvent(
            "E3001", "O3001", Region.VN, OrderStage.CREATED,
            new BigDecimal("100000"));

    doThrow(new AmqpException("synthetic connection error"))
            .when(rabbitTemplate)
            .convertAndSend(
                    eq("orders.events"),
                    eq("order.vn.created"),
                    same(event),
                    any(MessagePostProcessor.class));

    assertThrows(AmqpException.class,
            () -> publisher.publish(event));

    verify(rabbitTemplate).convertAndSend(
            eq("orders.events"),
            eq("order.vn.created"),
            same(event),
            any(MessagePostProcessor.class));
}
```

This is a **test simulating an exception at the `RabbitTemplate` boundary**, not an actual broker disconnection. It proves the current service does not swallow the error. If business requirements call for error wrapping, logging, or persisting retry state, update expectations to match the new contract.

**Important:** `convertAndSend` does not throw an exception in every situation where a message fails to reach a queue. An unroutable publish may not fail synchronously. Broker ACK/NACK and publisher returns are separate signals requiring integration tests or a dedicated abstraction.

### 9.2. Testing Partial Send Success

For high-value PAID events, the policy generates two routes. Suppose the mock simulates billing succeeding while risk throws:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import org.mockito.InOrder;
import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.MessagePostProcessor;

@Test
void secondDestinationMayFailAfterFirstWasCalled() {
    OrderEvent event = new OrderEvent(
            "E3002", "O3002", Region.VN, OrderStage.PAID,
            new BigDecimal("10000000"));

    doThrow(new AmqpException("synthetic risk failure"))
            .when(rabbitTemplate)
            .convertAndSend(
                    eq("risk.events"),
                    eq("risk.vn.review"),
                    same(event),
                    any(MessagePostProcessor.class));

    assertThrows(AmqpException.class,
            () -> publisher.publish(event));

    InOrder order = inOrder(rabbitTemplate);
    order.verify(rabbitTemplate).convertAndSend(
            eq("billing.events"), eq("payment.vn.paid"),
            same(event), any(MessagePostProcessor.class));
    order.verify(rabbitTemplate).convertAndSend(
            eq("risk.events"), eq("risk.vn.review"),
            same(event), any(MessagePostProcessor.class));
    order.verifyNoMoreInteractions();
}
```

**This test only proves the first call happened before the second**; it does not prove the broker stored the first message. It exposes a real design risk: if the application already sent billing and risk fails, retrying the entire event may resend billing a second time.

Production solution when **each destination must be delivered reliably**:

1. Generate a stable `eventId` for the business event.
2. Persist the list of target destinations in a **transactional outbox** within the business transaction.
3. Track delivery outcomes **per destination** (`billing` and `risk`), rather than a single `sent` flag.
4. Use publisher confirms and publisher returns on a real `RabbitTemplate` to determine accepted/returned status.
5. On timeout, retry only pending destinations with the same event ID; consumers at each destination must be idempotent.

This is an **at-least-once + idempotency** design, not a multi-exchange atomic transaction.

### 9.3. Not Publishing When Data Is Invalid

A test more important than counting messages is proving that **validation always runs before any send**:

```java
OrderEvent invalid = new OrderEvent(
        "E3003", "", Region.VN, OrderStage.CREATED,
        BigDecimal.ONE);

assertThrows(IllegalArgumentException.class,
        () -> publisher.publish(invalid));

verifyNoInteractions(rabbitTemplate);
```

If code sends one message and only then discovers the input is missing a field needed for the second route, `verifyNoInteractions` catches that design bug.

## 10. Common Misconceptions That Produce Green Tests on Broken Systems

| Mistake | Why it is dangerous | Appropriate test/fix |
|---|---|---|
| Verifying only `convertAndSend(any(), any(), ...)` | Does not catch wrong exchange/routing key | Verify exact exchange/key per policy table |
| Testing only one PAID scenario | Misses threshold boundary bugs | Test below/at/above threshold |
| Mocking both policy and template simultaneously | Test only proves the stub was used, not real mapping | Test real policy; mock **only** the broker boundary |
| Only `verify(times(1))` for billing | Misses unwanted secondary routes | `verifyNoMoreInteractions` or verify entire plan |
| Assuming MPP ran when verifying the call | Mock `RabbitTemplate` does not invoke callbacks | Capture MPP and invoke it on a test `Message` |
| Comparing JSON text with a mock | No real conversion occurs | Unit test the converter or use integration |
| Using matchers for the wrong overload | Verify mismatches even when send logic is right | Match the 3/4/5-argument `convertAndSend` signature |
| Void mock throws no exception, assumed publish succeeded | Mockito does not simulate publisher confirms | Test confirms/returns against a real broker |
| Asserting too many internal details | Refactoring helpers breaks tests needlessly | Assert public contracts and observable interactions |
| Running `@SpringBootTest` for every routing case | Slow, prone to flakiness, bloats CI time | Fast unit tests for policy/adapter |
| Using `Thread.sleep(500)` to wait for listener | Flaky on slow CI or under load | Awaitility/latch/bounded timeout |
| Trusting `TestRabbitTemplate` to simulate exchanges | It routes directly by queue name | Use real RabbitMQ for bindings/exchanges |
| Using `verifyNoInteractions` after configuring mock/template | Test affected by setup calls or external stubs | Keep tests isolated and interaction-scoped |

### 10.1. Why Not Deeply Mock RabbitMQ Internals?

You can mock `Channel`, `ConnectionFactory`, publisher confirms, and AMQP methods, but that usually tests **Spring/RabbitMQ client implementation details** rather than business routing.

In most cases, the application should depend on a **port** like `EventPublisher`, test domain services with a fake port, and test `OrderEventPublisher` with a mocked `RabbitTemplate`. Only integration tests should bear responsibility for proving real exchanges/bindings.

## 11. Testing Externalized Routing Rules

Many projects move routing rules into `application.yml`:

```yaml
app:
  routing:
    orders-exchange: orders.events
    billing-exchange: billing.events
    risk-exchange: risk.events
    threshold-vnd: 10000000
```

This adds deployment flexibility but introduces two sources of error:

- **Broken configuration binding:** property names mismatch the `@ConfigurationProperties` class, invalid values, or wrong active profile.
- **Broken routing logic:** code picks the wrong exchange/key from the bound configuration.

Split into two test layers:

1. **Routing policy unit test** passing a sample config object to the constructor, checking mappings and boundaries.
2. **Configuration binding test** using `ApplicationContextRunner` or a small Spring test context to verify YAML/properties bind as expected and validate the config.

Do not hardcode the same exchange string in both code and test and assume you have proven production config is bug-free. If routes are configured at runtime, integration tests must verify the real bindings exist and match the routing plan.

**Constraint:** never let messages dictate their own exchange/routing key solely from untrusted headers. If business logic genuinely allows multiple destinations, use an internal allowlist and business authorization, and test disallowed inputs as well.

## 12. Spring AMQP Testing Utilities

### 12.1. `spring-rabbit-test` Is Not a Mockito Mock

Spring AMQP provides the `spring-rabbit-test` module to support listener testing:

```xml
<dependency>
    <groupId>org.springframework.amqp</groupId>
    <artifactId>spring-rabbit-test</artifactId>
    <scope>test</scope>
</dependency>
```

This article focuses on **mocking `RabbitTemplate`**. However, when testing the receiving/listener path, you also have:

- `TestRabbitTemplate`: invokes listeners directly by **queue name** inside the context, without a real RabbitMQ broker.
- `@RabbitListenerTest` and `RabbitListenerTestHarness`: spies on/captures listener invocations and can synchronize observation of async processing.
- `@RabbitAvailable`: supports integration tests against a running broker; can skip tests if no broker is available (unless configured as required).
- `@SpringRabbitTest`: provides a basic set of AMQP testing beans for the Spring context.

These tools solve **different problems** from policy unit tests; do not replace every Mockito test with heavier test infrastructure.

### 12.2. Limitations of TestRabbitTemplate

`TestRabbitTemplate` does not establish real RabbitMQ exchange/binding paths. It locates listeners in the Spring context and delivers messages directly by **queue name**. Publish calls like:

```java
testRabbitTemplate.convertAndSend(
        "payment.commands", "payload");
```

can trigger `@RabbitListener(queues="payment.commands")` in the test context. However, if production routing uses exchange `orders.events` and key `order.vn.created`, **never assume** `TestRabbitTemplate` executes broker topic/direct bindings and distributes messages as in production.

Additionally, `TestRabbitTemplate` **does not simulate publisher confirms and publisher returns**. To know whether a message is returned when no binding exists or whether the broker NACKs a publish, use an integration test with a broker and real confirm/return configuration.

### 12.3. When to Use @RabbitListenerTest?

Suppose you have a listener:

```java
@Component
class OrderInboundListener {
    private final OrderService service;

    OrderInboundListener(OrderService service) {
        this.service = service;
    }

    @RabbitListener(id = "orderInbound", queues = "orders.input")
    void onMessage(OrderCommand command) {
        service.process(command);
    }
}
```

`@RabbitListenerTest` can provide a harness to obtain a spy/advice for a listener with an `id`, verifying arguments and exceptions. For async listeners running on container threads, use a latch/await rather than an unbounded sleep.

**Do not** use the test harness to prove the producer chose the right exchange/routing key; that belongs to `OrderRoutingPolicyTest` and `OrderEventPublisherTest`.

## 13. Are Spring Context Tests with @MockitoBean Needed?

For pure policies/publishers, a Spring context is **not** needed. However, sometimes you want to verify that a real `@Service` is wired with the right `RabbitTemplate` bean or feature flag configuration.

Starting in **Spring Framework 6.2** (e.g., Spring Boot 3.4+), `@MockitoBean` is available to replace beans in the Spring test context:

```java
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.MessagePostProcessor;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

@SpringBootTest
class OrderPublisherSpringWiringTest {

    @MockitoBean
    RabbitTemplate rabbitTemplate;

    @Autowired
    OrderEventPublisher publisher;

    @Test
    void publisherUsesExpectedTemplateBean() {
        OrderEvent event = new OrderEvent(
                "E4001", "O4001", Region.VN,
                OrderStage.CREATED,
                new java.math.BigDecimal("100000"));

        publisher.publish(event);

        verify(rabbitTemplate).convertAndSend(
                eq("orders.events"),
                eq("order.vn.created"),
                same(event),
                any(MessagePostProcessor.class));
    }
}
```

This snippet **assumes** `OrderEventPublisher` and `OrderRoutingPolicy` are registered as beans (`@Service`/`@Bean`) in the application. Because section 6 intentionally kept them as unannotated Java classes, running this `@SpringBootTest` requires adding bean registration to Spring configuration. This is a **wiring test illustration**, not a standalone runnable file inside the initial unit test setup.

If multiple `RabbitTemplate` beans exist, use `@MockitoBean(name = "ordersRabbitTemplate")` and `@Qualifier` injection or name beans consistently so you do not mock the wrong broker template.

**Older Spring Boot `@MockBean` is deprecated** in recent releases; on Spring Framework 6.2+ prefer `@MockitoBean`. Do not apply the new annotation to projects running older Spring Boot/Spring Framework versions that do not support it.

## 14. Broker Integration Tests: Verifying What Mocks Cannot Know

Changes such as renaming an exchange, routing key, or binding can break the real system even while all policy and adapter unit tests pass. Therefore, critical routes should have at least one **integration test with a real RabbitMQ broker**.

### 14.1. What Needs to Be Verified?

1. Declare `DirectExchange("orders.events")` and a test queue.
2. Bind `order.vn.created` to queue `orders.created.test`.
3. Send an event with a real `RabbitTemplate`, using the real configured converter.
4. Wait for a bounded duration and verify the queue receives the message with matching body/headers.
5. Use an unmatched routing key to test publisher returns when `mandatory=true` and publisher returns are enabled.
6. For publish confirmations, check `CorrelationData` confirm ACK/NACK under real conditions; broker acceptance does not mean consumer commit.
7. Test retry/DLX queue configuration to verify non-requeued rejections route messages to the DLQ under the right conditions.

There is no need to push every domain case into integration tests: the policy is already tested via fast table-driven unit tests. Pick only a few representative **contract points** between code and RabbitMQ topology.

### 14.2. Testcontainers and a Real Broker

A popular choice is Testcontainers with a RabbitMQ container. Instead of hardcoding IP/port, the test can fetch the mapped host and AMQP port from Testcontainers and inject them into the Spring context via `@DynamicPropertySource`.

Abbreviated example illustrating **broker setup**, using the Testcontainers 1.x `RabbitMQContainer` API:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
class OrderRoutingBrokerIT {

    @Container
    static final RabbitMQContainer rabbit =
            new RabbitMQContainer("rabbitmq:4.1-management");

    @DynamicPropertySource
    static void brokerProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", rabbit::getHost);
        registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
    }

    @Test
    void realBrokerRoutingContract() {
        // 1. Declare exchange, queue, and binding in test setup.
        // 2. Send with a real RabbitTemplate.
        // 3. Receive with a bounded timeout, assert body + properties.
        // 4. Clean up queues/test resources after the test finishes.
    }
}
```

This is an **integration test skeleton**, not a full implementation: you must add the corresponding Testcontainers dependencies, Spring context beans, topology, and concrete assertions. With **Testcontainers 2.x**, artifact/package names may differ; pick APIs matching your project's BOM.

**Never run tests against production queues.** Test queues/exchanges should have dedicated names or be created and cleaned up per run, preventing other consumers from stealing messages and making tests flaky. If running tests in parallel, use randomized namespaces/queues and manage their lifecycle properly.

### 14.3. Do Not Use Thread.sleep as the Primary Synchronization Condition

An asynchronous message may arrive slower in CI. Tests like:

```java
rabbitTemplate.convertAndSend(...);
Thread.sleep(200);
assertEquals(1, received.size());
```

fail intermittently. Use `Awaitility`, `CountDownLatch`, `RabbitListenerTestHarness`, or `receive(...)` with a bounded timeout. The check must have a clear success condition and **explicit deadline**, rather than sleeping a fixed duration and guessing the consumer finished.

## 15. What Mockito Cannot Prove About Reliability

`RabbitTemplate.convertAndSend(...)` is the call to send a message, but a production system has many boundaries:

```mermaid
sequenceDiagram
    autonumber
    participant S as Order Service
    participant T as RabbitTemplate
    participant B as RabbitMQ
    participant C as @RabbitListener
    participant DB as Consumer DB
    S->>T: convertAndSend(exchange, key, event)
    T->>B: basic.publish
    B-->>T: Publisher confirm ACK / return
    B->>C: basic.deliver
    C->>DB: Apply transaction
    DB-->>C: Commit OK
    C-->>B: Consumer ACK
```

Mock tests usually observe only step 1. They provide **no evidence** for steps 2–5.

| Property | Can Mockito Unit Tests Verify It? | Better Verification Approach |
|---|---|---|
| Routing rules in Java | Yes | Test policy and publisher with exact arguments |
| Headers created by postprocessor | Yes, if MPP is invoked manually | Converter/integration tests to verify actual bytes |
| Exchanges/bindings declared properly | No | RabbitMQ integration test |
| Message confirmed ACK by broker | Not automatically | Correlated publisher confirms in integration |
| Unroutable message returned | Not automatically | `mandatory` + publisher returns + broker |
| Consumer ACKs properly after commit | Not from a producer mock | Consumer unit/integration + failure injection |
| Retry/backoff and DLQ work | Not from a producer mock | Integration with broker and container policy |
| Side effects not applied twice | No | Transaction/idempotency tests, redelivery tests |
| Sending to 2 exchanges as an atomic transaction | No; `RabbitTemplate` does not provide that | Per-destination outbox design and integration |

### 15.1. Publisher Confirms Need a Separate Contract

If you need to verify the broker actually accepted the message, configure:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

When using `CorrelationData`, the producer must reconcile `confirm.isAck()`, returns, and timeouts. **Confirm ACK does not prove the message was routed to a queue** unless returns are checked appropriately.

If publisher confirms are used, unit tests can mock **an abstraction such as `ConfirmedPublisher`** to verify how the business service handles `ACCEPTED`, `RETURNED`, `NACK`, and `UNKNOWN` outcomes; do not expect a mocked `RabbitTemplate` to emit real confirms. Then use real integration tests to confirm the adapter reconciles RabbitMQ outcomes accurately.

### 15.2. Consumer ACK Is Outside the Scope of a Producer Mock

A `@RabbitListener` with `AcknowledgeMode.AUTO` is normally ACKed by the container when the listener returns cleanly; if the listener kicks off an asynchronous job and returns `void`, it may ACK prematurely. Listeners and services must be tested separately, including crashes after DB commit but before ACK, and redelivery.

Testing a mocked publisher knows nothing about ACKs on the consumer channel. Verifying `convertAndSend` does not prove downstream processing succeeded.

## 16. Suggested Test Matrix for the Order Pipeline

| ID | Input/condition | Test layer | Expected assertion |
|---|---|---|---|
| T01 | `CREATED VN` | Policy unit | 1 route: `orders.events/order.vn.created` |
| T02 | `CREATED SG` | Policy unit | 1 route: `orders.events/order.sg.created` |
| T03 | `CANCELLED VN` | Policy unit | 1 route: `orders.events/order.vn.cancelled` |
| T04 | `PAID VN, 9,999,999` | Policy unit | Billing only |
| T05 | `PAID VN, 10,000,000` | Policy unit | Billing + risk |
| T06 | `PAID SG, 10,000,001` | Policy unit | SG billing + risk |
| T07 | Event missing ID | Publisher+mock | Throws; `verifyNoInteractions` |
| T08 | Event with null region | Publisher+mock | Throws; no send |
| T09 | PAID event with amount=0 | Policy unit | Validation failure |
| T10 | Valid CREATED | Publisher+mock | Exact exchange/key, exact payload, right overload |
| T11 | Low-value PAID | Publisher+mock | 1 send, no risk |
| T12 | High-value PAID | Publisher+mock | 2 sends in order |
| T13 | Metadata | Publisher+captor | Message ID, business key, schema version, persistent |
| T14 | RabbitTemplate throws `AmqpException` | Publisher+mock | Error propagated/handled per contract |
| T15 | Billing sent then risk fails | Publisher+mock | Exposes failure window, no atomicity assumed |
| T16 | Real JSON converter | Converter unit | DTO fields/contentType/schema |
| T17 | Matching binding | Broker integration | Expected queue receives message |
| T18 | Unmatched routing key | Broker integration | Returned when mandatory/returns enabled |
| T19 | Consumer DB commit before ACK | Consumer/integration | Redelivery does not duplicate side effects |
| T20 | Permanently invalid message | Consumer/broker integration | Reject/DLQ per config, no hot retry loop |

A good test suite does not need 20 slow integration tests: most should be millisecond policy/adapter tests, plus a targeted set of integration cases at key infrastructure boundaries.

## 17. Practice Exercises

### Exercise 1 — Catch a Wrong Routing Key

Copy the policy and publisher from sections 4–6. Write a `CREATED VN` test, then intentionally change the code from `order.vn.created` to `order.vn.create`.

**Expected:** the policy or publisher unit test fails immediately without a broker.

### Exercise 2 — Risk Threshold Condition

Test `PAID` events with amounts `9,999,999`, `10,000,000`, and `10,000,001`. Prove with tests that only the last two add the `risk.events` route.

**Expected:** no missed boundary equality and no extra routes sent.

### Exercise 3 — Capture MessagePostProcessor

Use `ArgumentCaptor` to capture the callback from the mocked `RabbitTemplate`. Construct a `Message`, execute the callback, and assert `messageId`, `x-business-key`, `x-schema-version`, and `PERSISTENT`.

**Expected:** clearly understand that mocks do not execute message postprocessors automatically.

### Exercise 4 — Transformed vs. Preserved Payload

Modify the publisher to wrap the event in a new envelope before sending. Update the test from `same(event)` to `ArgumentCaptor`/`argThat` checking important business fields.

**Expected:** tests follow the contract rather than relying on object identity with no business significance.

### Exercise 5 — Verify No Send on Invalid Input

Pass events missing `eventId`, `orderId`, `region`, with negative amounts, or `PAID` with amount 0. Use `assertThrows` and `verifyNoInteractions(template)`.

**Expected:** all invalid events are blocked before publishing.

### Exercise 6 — Simulate Transport Failure

Use `doThrow(new AmqpException(...))` on the matching `convertAndSend` overload. Assert the exception propagates to the caller or transitions to retry state per contract.

**Expected:** distinguish synchronous template errors from asynchronous publisher confirms.

### Exercise 7 — Partial Success on Multi-Destination Publish

Create a high-value PAID event; stub the `risk.events` call to throw while `billing.events` succeeds. Verify billing is called before risk and explain why retrying the entire publish can duplicate billing.

**Expected:** propose a per-destination outbox and idempotent consumers.

### Exercise 8 — Test the Real Converter

Use the Spring AMQP message converter configured in the application to convert `OrderEvent` into a `Message`; assert the JSON body, content type, encoding, and contract fields. Do not mock the converter in this test.

**Expected:** separate serialization errors from routing errors.

### Exercise 9 — TestRabbitTemplate with Queue Name

Use `spring-rabbit-test` and `TestRabbitTemplate` to invoke a listener in a Spring context without a broker; then try a complex exchange/key route and explain the limitation.

**Expected:** never confuse direct listener invocation with real broker routing.

### Exercise 10 — Bounded Broker Integration

Declare dedicated exchange/queue/binding via RabbitMQ Testcontainers. Send a `CREATED VN` event through a real `RabbitTemplate` and assert the queue receives the message within a bounded timeout. Also test a mismatched routing key with returns.

**Expected:** verify the contract between code and topology, not just mock calls.

### Exercise 11 — Mutation Testing the Rules

Intentionally change `>=` to `>`, change `billing.events` to `orders.events`, and change `VN` to `SG` in the routing logic.

**Expected:** every meaningful mutation must cause at least one failing test; otherwise, add boundary test cases.

### Exercise 12 — Organizing Tests in CI

Propose a pipeline:

```text
Every commit:
  Policy unit tests
  Publisher Mockito tests
  Converter tests

Merge/PR:
  RabbitMQ integration tests with isolated topology
  Confirm/returns smoke tests

Nightly or pre-release:
  Consumer redelivery/idempotency
  Retry/DLQ
  Failure injection/reconnect
```

**Expected:** identify the evidence each test layer produces and reduce unnecessary flakiness.

## 18. Self-Check Questions

1. Why should `OrderRoutingPolicy` be separated from `RabbitTemplate` before writing tests?
2. How do pure policy unit tests and mocked `RabbitTemplate` unit tests prove two different things?
3. Does Mockito automatically run `MessagePostProcessor` when mocking `convertAndSend`?
4. How does `same(event)` differ from `eq(event)` and `ArgumentCaptor`?
5. Why is `verify(convertAndSend(anyString(), anyString(), ...))` too weak an assertion for business routing?
6. When production uses the 4-argument overload, is verifying the 3-argument overload valid?
7. Why must you test all three values: `9,999,999`, `10,000,000`, and `10,000,001`?
8. What kind of bug does `verifyNoMoreInteractions` catch that `verify(times(1))` might miss?
9. Why use `doThrow` instead of `when(...).thenThrow` with `convertAndSend`?
10. If an event must publish to two exchanges, does a mock test prove the broker writes them atomically?
11. Can a mocked `RabbitTemplate` emit publisher confirm ACKs/returns like a real broker?
12. Can `TestRabbitTemplate` replace integration tests for real exchanges + bindings?
13. How does using `@MockitoBean` in a Spring context differ from creating a `@Mock` with `MockitoExtension`?
14. When do you need a broker integration test instead of adding more unit tests?
15. Why should you not use `Thread.sleep` as the sole condition for waiting on a listener?
16. If a consumer crashes after a DB commit and before ACK, can a publisher test detect duplicate side effects?

## Key Takeaways

- **Business routing is a contract**: test `event → exchange + routingKey + destinations` with data tables and boundary cases.
- **Separating pure policies from transport** keeps unit tests fast and clear. In publisher tests, mock `RabbitTemplate`, but run the **real producer and policy**.
- **Verify the exact `convertAndSend` overload**, exact destination, call count, and payload. `ArgumentCaptor<MessagePostProcessor>` lets you inspect headers and message IDs that mocks do not execute automatically.
- **Not sending is a behavior that must be tested**: invalid events must be blocked before any publish call.
- **Two publish calls are not an atomic transaction**. Mocks verify call ordering; reliability requires publisher confirms, returns, outbox, and idempotency.
- **`TestRabbitTemplate` and `RabbitListenerTestHarness` do not replace a RabbitMQ broker** for exchanges/bindings/confirms. Use timeout-bounded integration tests to verify real topology and delivery.
- Combine policy unit tests, Mockito adapter tests, converter tests, broker integration tests, and consumer failure tests to build **Spring AMQP** applications verifiable for both correctness and reliability.

## References

- [Spring AMQP — Testing Support](https://docs.spring.io/spring-amqp/reference/testing.html)
- [Spring AMQP — RabbitTemplate and Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html)
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring Framework — @MockitoBean and @MockitoSpyBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html)
- [Mockito — API / Verification and Stubbing](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html)
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/)
- [RabbitMQ — Exchanges and Bindings](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [Testcontainers — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/)
