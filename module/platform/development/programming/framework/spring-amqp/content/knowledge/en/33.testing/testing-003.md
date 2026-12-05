# `TestRabbitTemplate` and the Limits of Brokerless Simulation in Spring AMQP

Testing asynchronous processing is harder than testing a normal Java method: a producer sends a message via `RabbitTemplate`, RabbitMQ routes it from an exchange to a queue, a listener container receives a delivery, and `@RabbitListener` processes and replies to or acknowledges the message. A test running that entire chain needs a broker, exchange/queue/binding setup, and mechanisms to await asynchronous outcomes. However, **not every scenario requires starting a real RabbitMQ broker**.

In the **Testing** chapter of **SPRING_AMQP**, `TestRabbitTemplate` (from the `spring-rabbit-test` library) is a tool for basic testing of listener invocation flows **in memory, without going through a broker**. It helps verify that payloads are converted, listeners are selected by queue, and business logic responds as expected. Equally important is understanding its limits: a brokerless test **does not prove that exchanges/bindings route properly, that ack/requeue/TTL/DLX work, that publisher confirms arrive, or that the application recovers from network outages**.

The goal of this lesson is to know **when to use `TestRabbitTemplate`, how to write a test without RabbitMQ, and when an integration test with a real broker is mandatory** to ensure a reliable asynchronous system.

## 1. Three Testing Levels to Distinguish

| Level | What Actually Runs | Strengths | Cannot Prove |
|---|---|---|---|
| **Pure unit test** | Direct calls to Java services, mocked dependencies | Fast execution; tests business branches | Listener adapter, converters, routing, broker |
| **Brokerless component test with `TestRabbitTemplate`** | Spring context, listener adapter/bean, and test template | Verifies message dispatch into listeners and replies without starting a broker | Real exchange routing, broker ack/DLX, networking, real concurrency |
| **Broker-backed integration test** | Spring AMQP with real RabbitMQ or Testcontainers | Verifies topology, delivery, confirms, retries, and integration faults | Does not replace load testing, chaos testing, or large E2E suites on its own |

Order workflow example:

```text
HTTP request
  -> OrderService creates event
  -> RabbitTemplate basic.publish
  -> RabbitMQ exchange + binding + queue
  -> listener container
  -> @RabbitListener
  -> database / external API
```

Unit tests can call `OrderService` or the `@RabbitListener` method directly. `TestRabbitTemplate` goes one step further: it dispatches a message into the listener adapter registered by Spring, but **skips RabbitMQ's publishing, storage, and delivery pipeline**. Only an integration test with a real broker verifies the entire path in between.

### Questions to Ask Before Choosing a Test Type

1. Am I testing **processing logic** or **broker AMQP behavior**?
2. Could the bug I want to catch only manifest with an exchange, queue, binding, or vhost?
3. Do I need to verify that the producer received a broker confirm, or that a message was redelivered or dead-lettered?
4. Does the test depend on ordering, competing consumers, timing, timeouts, prefetch, or connection recovery?
5. Do I need to verify idempotency when the same event is delivered multiple times?

If the question falls into items 2–4, **do not rely solely on `TestRabbitTemplate`**.

## 2. How Does `TestRabbitTemplate` Work?

`TestRabbitTemplate` is a subclass of `RabbitTemplate` in the package:

```java
import org.springframework.amqp.rabbit.test.TestRabbitTemplate;
```

When registered as a **Spring bean** in the test context, it can discover listener containers registered in that context, including containers created from `@RabbitListener`. When sending a message, it selects a listener by **the queue name passed in the routing key**, retrieves the message listener from the container, and **invokes it directly on the test thread**.

```mermaid
flowchart LR
    T["JUnit test thread"] --> TR["TestRabbitTemplate"]
    TR --> M{"Look up queue name"}
    M --> A["Message listener / adapter"]
    A --> L["@RabbitListener"]
    L --> B["Business service or test spy"]
    subgraph X["Not involved in this flow"]
      R["RabbitMQ broker"]
      E["Exchange + binding"]
      Q["Queue storage / delivery"]
    end
```

This call path has three characteristics:

- **No real broker needed** for a message to reach the listener. Tests can use a mocked `ConnectionFactory` to satisfy Spring AMQP infrastructure components in the context.
- **Routes by queue name**, rather than simulating direct, topic, fanout, or headers exchange algorithms.
- **Runs synchronously on the test thread** in typical setups, so assertions can check results right after `convertAndSend(...)` or `convertSendAndReceive(...)` without `Thread.sleep(...)`.

Spring AMQP documentation also covers basic request–reply (`sendAndReceive`/`convertSendAndReceive`) with a listener returning a result. This is a simulated call into the listener; **it does not prove the broker creates reply queues, handles direct reply-to, matches correlation IDs, or handles network timeouts properly**.

### 2.1. Routing Keys in Tests Are Not Production Routing Keys

Suppose production sends:

```java
rabbitTemplate.convertAndSend(
        "orders.exchange", "order.created", "ORD-101");
```

RabbitMQ uses exchange `orders.exchange` and bindings to find the matching queue. With `TestRabbitTemplate`, to invoke a listener consuming queue `orders.created.queue`, the test typically needs:

```java
testRabbitTemplate.convertAndSend(
        "orders.created.queue", "ORD-101");
```

Here `"orders.created.queue"` is the **queue name**, not the `order.created` key production publishes. If you write a test using only `order.created` and the listener is not invoked, production code is not necessarily broken; the test may simply be misusing `TestRabbitTemplate` semantics.

Therefore, a brokerless test like this verifies **the listener receives the right message when targeted by queue**, not **that the binding from `order.created` to the queue is configured accurately on RabbitMQ**.

### 2.2. When Multiple Containers Register the Same Queue

When the same queue name is attached to multiple listener containers, `TestRabbitTemplate` selects containers using internal dispatch logic, and some versions provide `setBroadcast(true)` to send to every listener found for that queue name.

**Do not confuse test broadcast with real RabbitMQ.** In a real broker, multiple consumers on the **same queue** are normally competing consumers receiving distinct deliveries per broker policy; they do not all receive every message by default. If your goal is fanning out an event to multiple services, you must test a topology with multiple queues/bindings through a real broker.

In your initial tests, ensure only **one listener is registered for the test queue** so you do not depend on selection order across multiple containers.

## 3. Preparing Dependencies

Examples use **Java 17+, Spring Boot 3.x, JUnit 5, Mockito, and Spring AMQP**. Sample code follows Spring AMQP 3.x; align APIs with your project's actual version.

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.amqp:spring-rabbit-test'
}
```

`spring-rabbit-test` provides `TestRabbitTemplate` along with utilities such as `@RabbitListenerTest`/`RabbitListenerTestHarness` and `@RabbitAvailable`. You do not need `Testcontainers` just to run brokerless tests; Testcontainers is for the real-broker testing layer.

Distinctions:

- `@SpringJUnitConfig` creates a Spring test context for JUnit 5.
- `@EnableRabbit` enables `@RabbitListener` registration in the context.
- `@SpringRabbitTest` can add infrastructure beans for plain Spring tests, but **does not automatically turn a regular `RabbitTemplate` into `TestRabbitTemplate`**; you must declare the test template bean if you want direct invocation.
- `@SpringBootTest` auto-configures many Spring Boot beans, which can also cause listener containers to attempt connecting to a broker on startup. For brokerless tests, control auto-startup and auto-declaration.

## 4. Complete Example: Sending and Receiving Without RabbitMQ

Goal: one listener receives an `orderId`, while another receives a query and returns `accepted:...`. The test verifies both **one-way invocation** and **request–reply** in the same Spring context, with no broker. Two distinct test queues avoid mixing fire-and-forget calls with reply-expecting calls.

The code below is **a single Java test file** `BrokerlessOrderListenerTest.java`. Helper classes are nested so the example remains self-contained.

```java
import com.rabbitmq.client.Channel;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.Connection;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.test.TestRabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.anyBoolean;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.mock;

@SpringJUnitConfig(classes = BrokerlessOrderListenerTest.Config.class)
class BrokerlessOrderListenerTest {

    @Autowired
    private TestRabbitTemplate testRabbitTemplate;

    @Autowired
    private OrderRecorder recorder;

    @Test
    void routesToListenerAndSupportsSimpleReply() {
        // The routing key here is the QUEUE NAME the listener registered.
        testRabbitTemplate.convertAndSend("orders.test", "ORD-101");
        assertEquals(List.of("ORD-101"), recorder.received());

        Object reply = testRabbitTemplate.convertSendAndReceive(
                "orders.reply", "ORD-102");
        assertEquals("accepted:ORD-102", reply);
        assertEquals(List.of("ORD-101", "ORD-102"),
                recorder.received());
    }

    static class OrderRecorder {
        private final List<String> messages = new ArrayList<>();

        void record(String orderId) {
            messages.add(orderId);
        }

        List<String> received() {
            return List.copyOf(messages);
        }
    }

    static class OrderListener {
        private final OrderRecorder recorder;

        OrderListener(OrderRecorder recorder) {
            this.recorder = recorder;
        }

        @RabbitListener(queues = "orders.test")
        public void onMessage(String orderId) {
            if (orderId == null || orderId.isBlank()) {
                throw new IllegalArgumentException("Missing orderId");
            }
            recorder.record(orderId);
        }

        @RabbitListener(queues = "orders.reply")
        public String onQuery(String orderId) {
            if (orderId == null || orderId.isBlank()) {
                throw new IllegalArgumentException("Missing orderId");
            }
            recorder.record(orderId);
            return "accepted:" + orderId;
        }
    }

    @Configuration
    @EnableRabbit
    static class Config {

        @Bean
        OrderRecorder orderRecorder() {
            return new OrderRecorder();
        }

        @Bean
        OrderListener orderListener(OrderRecorder recorder) {
            return new OrderListener(recorder);
        }

        @Bean
        ConnectionFactory connectionFactory() {
            // Mock purely to support Spring infrastructure.
            ConnectionFactory factory = mock(ConnectionFactory.class);
            Connection connection = mock(Connection.class);
            Channel channel = mock(Channel.class);

            given(factory.createConnection()).willReturn(connection);
            given(connection.createChannel(anyBoolean()))
                    .willReturn(channel);
            given(channel.isOpen()).willReturn(true);
            return factory;
        }

        @Bean
        SimpleRabbitListenerContainerFactory
                rabbitListenerContainerFactory(ConnectionFactory cf) {
            SimpleRabbitListenerContainerFactory factory =
                    new SimpleRabbitListenerContainerFactory();
            factory.setConnectionFactory(cf);
            // Prevent the container from opening real consumers to RabbitMQ.
            factory.setAutoStartup(false);
            return factory;
        }

        @Bean
        TestRabbitTemplate testRabbitTemplate(ConnectionFactory cf) {
            // Spring context lets the template locate registered listeners.
            return new TestRabbitTemplate(cf);
        }
    }
}
```

### What Is Actually Being Tested?

1. Spring detects the `OrderListener` bean with two `@RabbitListener` methods on `orders.test` and `orders.reply`.
2. `TestRabbitTemplate` finds the matching container and adapter by queue name on each send.
3. `convertAndSend` dispatches the message to the listener **on the test thread**.
4. The listener validates and records an entry into `OrderRecorder`.
5. `convertSendAndReceive` to `orders.reply` receives `"accepted:ORD-102"` from the listener's String return value.

In this demo, no message is ever written to a RabbitMQ queue. `OrderRecorder` uses a plain `ArrayList` only because the demo calls execute synchronously on the test thread; it is **not** a thread-safe repository or durable event store for production use.

### Why `setAutoStartup(false)`?

In a Spring context, listener containers normally start up and look for a real broker. In brokerless tests, disabling container auto-startup avoids unnecessary network connection attempts while still letting Spring register listener endpoints so `TestRabbitTemplate` can find them. This isolates invocation from RabbitMQ connectivity.

Setting `setAutoStartup(false)` on the listener factory is **not suitable for broker-backed tests**: when using a real broker, the container must start to receive deliveries. Also be careful never to leak this setting into production where consumers should start automatically.

When using `@SpringBootTest`, remember that Spring Boot may auto-create `RabbitAdmin` and other connection beans. For reliable brokerless tests, use a dedicated test configuration or exclude unintended auto-connecting beans; mocking one `ConnectionFactory` while another listener container auto-starts can still make the test fail.

## 5. Testing Business Rules and Message Conversion

`TestRabbitTemplate` is helpful when you want to verify that a specific message passes through the adapter into the listener's parameters:

- Does the `@RabbitListener` method have the right signature and test queue name?
- Is a String, byte array, or DTO payload converted properly by the configured converter?
- Are headers supported by the listener mapped properly when manually constructing a `Message` with `MessageProperties`?
- Which service does the listener call, what record does it create, or what reply does it return?
- Given an invalid payload, does the business method throw an error instead of silently succeeding?

### Example: Creating a Raw Message with Headers

If a listener uses `@Header`, you can build a `Message` with explicit properties to test the mapping logic:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;

MessageProperties properties = new MessageProperties();
properties.setContentType(MessageProperties.CONTENT_TYPE_TEXT_PLAIN);
properties.setContentEncoding(StandardCharsets.UTF_8.name());
properties.setHeader("eventType", "ORDER_CREATED");

Message message = new Message(
        "ORD-101".getBytes(StandardCharsets.UTF_8), properties);

testRabbitTemplate.send("orders.test", message);
```

For this test, add a listener receiving the header, for example:

```java
@RabbitListener(queues = "orders.test")
public void process(
        String orderId,
        @Header("eventType") String eventType) {
    // Inspect eventType and run business logic.
}
```

**This is an alternative listener version for the section 4 example**—do not register both on the same queue in one test if your goal is targeting a specific listener. In this header example, `MessageProperties` is constructed manually rather than by a broker, so the test **does not verify** how RabbitMQ populates `deliveryTag`, `redelivered`, or consumer metadata.

### Converter Tests Need a Clear Scope

If you use `Jackson2JsonMessageConverter` or a custom converter, tests can verify serialization/deserialization and validation within Spring. However, this test **does not prove** that a real producer uses **the same converter, content type, and schema version** as the consumer in another deployment. You still need producer–consumer contract testing and at least one integration test sending real messages through the broker.

## 6. The Most Important Limitation: No Broker Topology Simulation

`TestRabbitTemplate` does not implement RabbitMQ's routing engine. The following checks have **no conclusive value** if run only through the test template:

| RabbitMQ Feature | Why Brokerless Tests Cannot Verify It |
|---|---|
| Direct exchanges and binding keys | No real exchange to match routing keys |
| Topic routing `orders.*` / `orders.#` | No broker wildcard binding algorithm |
| Fanout exchanges | No real fanout from one exchange to multiple queues |
| Headers exchanges | No binding arguments and broker-side header matching rules |
| Default exchange | Does not test the broker's special empty-exchange semantics |
| Durable or quorum queues/exchanges | No disk persistence or broker replication |
| Vhosts and user ACLs | No RabbitMQ authentication/authorization checks |
| DLX, TTL, max-length, priority | No broker-enforced queue policies |
| Alternate exchanges, mandatory returns | No broker routing-failure/return handling |

For example, this test can **PASS even when production FAILS**:

```java
// Test: goes directly to the listener on queue orders.created
testRabbitTemplate.convertAndSend("orders.created", "ORD-101");
```

In production, the producer actually publishes:

```java
rabbitTemplate.convertAndSend(
        "orders.events", "created.invalid", "ORD-101");
```

If the queue is bound to `created` rather than `created.invalid`, the broker never routes messages to the target queue. The brokerless test still passes because it **bypasses production exchanges, bindings, and routing keys**. Catching this bug requires an integration test that declares the real topology and publishes along the production path.

## 7. Limitations Around Acknowledgement, Retries, and Dead-Lettering

When running through a real broker, a listener container executes this cycle:

```mermaid
flowchart TD
    B["RabbitMQ delivers message"] --> L["@RabbitListener processes"]
    L --> R{"Completed?"}
    R -->|Success| A["basic.ack per policy"]
    R -->|Failure| N["nack/reject or retry"]
    N -->|requeue| B
    N -->|reject, no requeue| D["DLX/DLQ if configured"]
```

`TestRabbitTemplate` can verify that a listener throws an exception or executes its error handling logic, **but it does not produce real RabbitMQ deliveries or consumer acknowledgements**.

### What Cannot Be Concluded from Brokerless Tests Alone

- **`AUTO` ack:** a normal method return in a test does not prove the broker received `basic.ack`.
- **`MANUAL` ack:** do not rely on a fake channel to prove valid delivery tags, accurate `basicAck(multiple)`, or that the broker removed the delivery from unacked state.
- **Redelivery:** calling a listener twice in test code does not prove RabbitMQ automatically redelivers after a connection drop.
- **Listener retry advice:** some Spring retry logic can execute along the invocation path, but do not generalize that the entire lifecycle, reject/requeue, and container retries behave identically to a real broker. Test the exact scope of the advice.
- **Dead-letter:** hand-crafting a "DLQ-like" message does not prove DLX/binding/`x-death` headers or TTL expiration work.
- **Prefetch and concurrency:** synchronous execution on the test thread does not simulate in-flight delivery counts, consumer counts, competing consumers, or race conditions.

Therefore, verifying that a handler "throws the right exception" is **necessary but insufficient** to prove three retries followed by DLQ routing work. You must test against a broker and observe the real queue and DLQ.

## 8. Limitations Around Publisher Confirms and Returns

`TestRabbitTemplate` is not an AMQP producer talking to a broker, so it does not support verifying **publisher confirmations and publisher returns** semantics.

| What You Want to Test | `TestRabbitTemplate` | Appropriate Test |
|---|---|---|
| Listener returns `accepted` | Yes | Brokerless test |
| `RabbitTemplate` actually publishes to an exchange | No | Broker-backed integration test |
| Confirm `ack`/`nack` from broker | No | Broker + `ConfirmType.CORRELATED` |
| Returned message with `mandatory=true` | No | Broker + `ReturnsCallback` |
| Publishing to a nonexistent exchange | No | Broker to observe channel/protocol errors |
| Producer losing network around confirm time | No | Fault injection / integration test |

A publisher confirm `ack` also **does not prove the consumer finished processing**. Distinguish three layers:

1. The broker confirms it handled the publish (**publisher confirm**).
2. The message is routed to a queue per topology, or returned when unroutable under matching conditions.
3. The consumer receives and acks the delivery after processing (**consumer ack**).

A test that only sees the listener invoked directly proves none of the broker signals across these three layers.

## 9. Limitations Around Timing, Concurrency, and Connection Failures

In production, listener containers run on framework-managed threads and are subject to broker behavior:

- Network latency and connection/channel opening timeouts.
- Consumer concurrency, prefetch, batching, backpressure, and queue throughput.
- Connection/channel failures, recovery intervals, and BackOff.
- Message redelivery when a connection closes before ack.
- Situations where a producer publishes successfully but loses the connection before receiving the confirm.
- Processing order variations when multiple consumers or retries run concurrently.

By default, `TestRabbitTemplate` dispatches messages to listeners **directly on the test thread**, so:

```text
TestRabbitTemplate:
  test calls convertAndSend()
  -> listener executes synchronously
  -> assertion runs immediately

Real RabbitMQ:
  producer sends message
  -> exchange and queue
  -> container receives delivery on another thread
  -> listener executes / acks
  -> test must wait until condition is met
```

Adding `Thread.sleep(1000)` to a brokerless test **does not turn it into an asynchronous test**. Conversely, with a real broker, never guess a fixed sleep is enough; use a latch, Awaitility, or an explicit timeout-bounded condition wait.

If business logic involves idempotency or concurrency limits, add tests with real concurrent deliveries/workers to uncover race conditions that brokerless tests never generate.

## 10. When to Mock `RabbitTemplate` Instead of Using `TestRabbitTemplate`?

The two approaches serve different goals.

### Mock `RabbitTemplate` to Test Producers

If you want to verify that a service passes the expected exchange, routing key, and payload:

```java
import org.junit.jupiter.api.Test;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class OrderPublisherUnitTest {
    @Test
    void sendsToExpectedExchangeAndRoutingKey() {
        RabbitTemplate template = mock(RabbitTemplate.class);
        OrderPublisher publisher = new OrderPublisher(template);

        publisher.publish("ORD-101");

        verify(template).convertAndSend(
                "orders.events", "order.created", "ORD-101");
    }

    static class OrderPublisher {
        private final RabbitTemplate template;

        OrderPublisher(RabbitTemplate template) {
            this.template = template;
        }

        void publish(String orderId) {
            template.convertAndSend(
                    "orders.events", "order.created", orderId);
        }
    }
}
```

This unit test verifies the producer **passes the arguments defined by the team's contract**, but does not verify that exchange `orders.events` actually exists or that binding `order.created` is declared properly.

### Use `TestRabbitTemplate` to Test Consumers

The brokerless template fits when you want to send a message through the listener adapter and verify `@RabbitListener` invokes the business service and returns a reply. It is **not appropriate** when your primary goal is verifying that a producer publishes through topology.

If you want to spy on listeners or capture invocation arguments and outcomes, you can combine `@RabbitListenerTest` and `RabbitListenerTestHarness` from `spring-rabbit-test` in an appropriate context. Those tools do not replace a real broker either.

## 11. Integration Tests with Real RabbitMQ: The Missing Pieces

When you need to verify topology, publisher confirms, redelivery, or dead-lettering, use a **real RabbitMQ broker** in an isolated test environment. Two common options:

- **Testcontainers:** starts a temporary RabbitMQ container for the test suite, controls the version, exposes ports, and tears down cleanly per lifecycle.
- **`@RabbitAvailable`:** a JUnit utility in `spring-rabbit-test` that checks for an available broker before running matching tests; understand your CI's skip vs. fail policy.

### 11.1. Dependencies for Testcontainers

Gradle example for a project using Testcontainers with centrally managed BOM/versions:

```groovy
dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.amqp:spring-rabbit-test'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:rabbitmq'
}
```

Testcontainers requires a compatible container runtime; if CI does not support containers, provide a dedicated test broker or choose an alternative strategy.

### 11.2. Example Broker Setup with Testcontainers

The following snippet illustrates **the broker bootstrap part** of a Spring Boot integration test. A complete test must declare exchanges/queues/bindings, publish a message, and wait for the listener to finish.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
class RabbitBrokerIntegrationTest {

    @Container
    static final RabbitMQContainer rabbit =
            new RabbitMQContainer("rabbitmq:3.13-management");

    @DynamicPropertySource
    static void rabbitProperties(DynamicPropertyRegistry properties) {
        properties.add("spring.rabbitmq.host", rabbit::getHost);
        properties.add("spring.rabbitmq.port", rabbit::getAmqpPort);
        properties.add("spring.rabbitmq.username",
                rabbit::getAdminUsername);
        properties.add("spring.rabbitmq.password",
                rabbit::getAdminPassword);
    }

    @Autowired
    RabbitTemplate rabbitTemplate;

    @Test
    void publishedMessageReachesRealQueue() {
        // Example structure:
        // 1. Queue/exchange/binding already declared in the test context.
        // 2. Send using production RabbitTemplate to exchange/routing key.
        // 3. Wait for assertion on latch/repository with a timeout.
        // 4. Verify outcome and, if needed, broker state/ack/DLQ.
    }
}
```

**This is a skeleton, not a complete asserting test**: without sending a message, the test verifies no delivery. Add your application's listener/test repository or latch mechanism and isolate topology per test suite. The RabbitMQ image version shown is purely illustrative; in CI choose a supported image and **pin a verified version** instead of floating `latest` tags.

In real-broker tests, never use `TestRabbitTemplate` to send messages when verifying routing; use the **standard `RabbitTemplate` wired to the broker container**. If both template beans live in the same context, use `@Qualifier` to avoid accidentally injecting the test template instead of the production template.

### 11.3. `@RabbitAvailable` for a Pre-Provisioned Broker

Example test using an existing RabbitMQ broker in the environment with JUnit 5:

```java
import org.junit.jupiter.api.Test;
import org.springframework.amqp.rabbit.junit.RabbitAvailable;

@RabbitAvailable(queues = "orders.integration.queue")
class OrdersWithBrokerTest {
    @Test
    void testWithLiveBroker() {
        // Spring context/test setup here must use a ConnectionFactory
        // pointing to the exact broker checked by @RabbitAvailable.
    }
}
```

`@RabbitAvailable` helps manage broker preconditions and test queues; **it does not start a broker itself or automatically prove all messages reach listeners**. In pipelines where real-broker testing is mandatory, configure it so a missing broker fails rather than silently skipping.

## 12. Recommended Test Matrix

Split responsibilities clearly: brokerless tests check business logic fast; real-broker tests prove environment properties and AMQP protocol behavior.

| Scenario to Guarantee | Unit test / mock | `TestRabbitTemplate` | Real Broker |
|---|:---:|:---:|:---:|
| Service builds the right exchange/routing key arguments | **Yes** | Not the goal | Possible |
| Listener receives String payload and calls service | Possible | **Yes** | Yes |
| Simple request–reply from listener return value | Partial | **Yes** | **Yes** |
| JSON converter with listener adapter | Partial | **Yes** | Yes |
| Real direct/topic/fanout binding routing | No | **No** | **Yes** |
| User permissions and virtual hosts | No | **No** | **Yes** |
| Publisher confirms/returns | No | **No** | **Yes** |
| `MANUAL` ack, redelivery on connection drop | No | **No** | **Yes** |
| TTL, DLX/DLQ, and `x-death` | No | **No** | **Yes** |
| Prefetch, concurrency, competing consumers | No | **No** | **Yes** |
| Connection recovery/BackOff | No | **No** | **Yes** |
| Business idempotency when invoked twice | **Yes** | **Yes** at logic level | Yes for real redelivery scenarios |
| High-load performance and multi-node chaos | No | No | Dedicated load/chaos tests on real broker |

**A green test only guarantees what it actually executed.** Requiring no broker is `TestRabbitTemplate`'s advantage, and also the exact reason it cannot verify most RabbitMQ operational risks.

## 13. Designing an Effective CI Strategy

A testing pipeline for Spring AMQP can consist of:

1. **Many fast unit tests:** service logic, validation, error mapping, routing decisions, idempotency.
2. **Brokerless component tests:** `TestRabbitTemplate` verifying consumer adapters, payload converters, and basic request–reply.
3. **Broker-backed integration tests:** verifying exchanges/queues/bindings, publisher confirms, mandatory returns, listener acks, retries, DLQs, and permissions.
4. **Selective failure-path tests:** stopping the broker, verifying redelivery, unknown confirms, reconnect, and retries.
5. **Periodic performance/soak tests:** load, multiple consumers, prefetch, queue backlogs, broker/cluster failures; keep separate from fast PR CI if needed.

### Avoiding Flaky Tests with a Real Broker

- Use **dedicated** test queues/exchanges or properly namespaced names so concurrent tests never mutate a shared queue.
- Set meaningful timeouts and wait on **conditions** instead of fixed sleeps.
- Clean up data to preserve test isolation; if using `@RabbitAvailable`, understand how queue purging works between tests.
- Generate a unique event ID per test, while keeping one stable ID within each retry scenario.
- Inspect publisher confirms/returns and the DLQ on test failure to tell whether the bug occurred in publishing, routing, or the listener.
- Run tests with production-like settings for queue types, durability, acknowledgement, retries, and connection factories.
- Do not hit real external APIs; use HTTP stubs for downstream dependencies while testing the broker.

## 14. Common Misconceptions

**"`TestRabbitTemplate` is a full RabbitMQ broker emulator."** False. It looks up listeners by queue name and calls them directly; it does not implement broker protocols or topology.

**"A passing listener test means the binding from exchange to queue is right."** False. The test can go straight to the listener even when the production routing key is wrong.

**"A listener returning a String in a test means production direct reply-to is verified."** False. Basic request–reply is supported, but it does not test reply queues, correlation, timeouts, or real network errors.

**"Calling the listener twice in a test proves broker redelivery works."** False. Re-invoking checks logical idempotency; broker redelivery requires tests with a real broker and acks.

**"All `@RabbitListener` errors will retry and go to the DLQ just like in brokerless tests."** False. Retries, reject/requeue, and DLX are distinct mechanisms, largely executed by the listener container or RabbitMQ.

**"A brokerless test runs super fast so it can replace all integration tests."** False. A real broker is required for guarantees around routing, delivery, confirmations, authorization, and recovery.

### Self-Check Questions

1. How does `TestRabbitTemplate` invoke listeners, and why does it not require a RabbitMQ broker?
2. Why must you pass the **queue name** as the routing key in the `TestRabbitTemplate` example instead of the production exchange routing key?
3. If a `convertSendAndReceive` test returns the expected reply, what have we verified, and what remains unverified?
4. Why can a listener that writes to the DB and loses its ack be redelivered even though the brokerless test passed?
5. Which scenarios strictly require a real broker: topic bindings, DLQ, publisher confirms, permissions, prefetch?
6. When using Testcontainers, why must you send with the real production `RabbitTemplate` instead of `TestRabbitTemplate`?
7. How do you partition CI tests so the pipeline stays fast while still catching critical topology and delivery bugs?

## 15. Summary and Official References

`TestRabbitTemplate` is useful for **fast, deterministic component tests that do not depend on a running RabbitMQ instance**. It helps verify listeners and request–reply at the Java/Spring adapter invocation layer. However, any claim about **exchanges, queues, bindings, durability, publisher confirms, acknowledgements, retries, dead-lettering, concurrency, or network recovery** must be verified with appropriate tests against a real broker.

When designing a reliable asynchronous system with Spring AMQP, pair each tool with its testing goal: **mocks for producer/service logic, `TestRabbitTemplate` for listener invocation, Testcontainers/`@RabbitAvailable` for real AMQP behavior, and fault injection for failure states**.

Official references:

- [Spring AMQP — Testing Support](https://docs.spring.io/spring-amqp/reference/testing.html)
- [Spring AMQP — `TestRabbitTemplate` API](https://docs.spring.io/spring-amqp/docs/3.1.x/api/org/springframework/amqp/rabbit/test/TestRabbitTemplate.html)
