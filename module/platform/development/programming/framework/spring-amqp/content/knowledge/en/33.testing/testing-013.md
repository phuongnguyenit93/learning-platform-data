# Testing Batch, RPC, Stream, and Protocol Scopes by Usage

> **Chapter:** Testing  
> **Technologies:** Spring AMQP, RabbitMQ, `RabbitTemplate`, `@RabbitListener`, `spring-rabbit-test`, JUnit 5, Testcontainers, and RabbitMQ Stream  
> **Focus:** Choose tests **based on the communication patterns the application actually uses**: batch messages, request/reply (RPC), streams, and cross-protocol interoperability. Never equate a unit test passing through mocks with real RabbitMQ delivery guarantees.

## 1. Scenario: Same RabbitMQ, Four Features Requiring Four Different Tests

An e-commerce platform integrates RabbitMQ with Spring AMQP:

- `OrderService` uses `RabbitTemplate` to send events to exchange `orders.events`, with queues bound by routing keys; `@RabbitListener` consumes events.
- An ingestion pipeline groups multiple records **into batches** to reduce overhead.
- An internal API sends a request and awaits a **reply** from a worker to calculate shipping quotes.
- An analytics service reads a **RabbitMQ Stream** and needs to replay records by offset.
- During an upgrade, one application migrates from **AMQP 0-9-1** to **AMQP 1.0** while sharing the same RabbitMQ broker and queues.

If you only write a test calling `rabbitTemplate.convertAndSend(...)` and checking that no exception was thrown, you have not proven de-batching, RPC correlation, offset replay, or cross-protocol property conversion. Conversely, if the application **does not use Streams**, booting Stream infrastructure in every test run makes the suite heavy, slow, and hard to maintain without adding meaningful assurance.

**Guiding principle:** analyze **which features are actually enabled in production**, define concrete pass/fail conditions, pick the smallest test layer capable of proving them, and keep a focused set of real-broker integration/end-to-end tests for critical boundaries.

### Learning Objectives

After this lesson, you will be able to:

1. Design a **basic messaging / batch / RPC / stream / protocol** test matrix with clear scope and passing criteria.
2. Use `spring-rabbit-test`, `TestRabbitTemplate`, `@RabbitListenerTest`, and Testcontainers in their intended roles.
3. Distinguish **producer-created batches** from **consumer-created batches**, verifying ack boundaries and aggregated items.
4. Test replies, timeouts, late replies, correlation, duplicate business effects, and routing errors in RPC.
5. Test RabbitMQ Streams via offsets/retention/replay without imposing queue `basic.ack` semantics onto streams.
6. Write AMQP 0-9-1 ↔ AMQP 1.0 interoperability tests based on real clients/protocols rather than ports.

## 2. Map the Scope Before Writing Test Code

An application doing only standard publish/consume **does not** need batch, RPC, and stream tests. Use the table below as a filter:

| Deployed Feature | Spring/RabbitMQ Tooling | Minimum Test | High-Value Failure Tests |
| --- | --- | --- | --- |
| Basic publish/consume | `RabbitTemplate`, `@RabbitListener`, exchange/queue/binding | Publish → queue → consumer → committed data | Wrong routing key, requeue/DLQ, redelivery/idempotency |
| Producer-created batch | `BatchingRabbitTemplate`, `SimpleBatchingStrategy` | N logical messages → 1 physical AMQP batch message → de-batched to N items | Undersized batch, flush/timeout, single-item error, producer crash before flush |
| Consumer-created batch | `SimpleRabbitListenerContainerFactory` + `consumerBatchEnabled` | N separate deliveries → `List<Message>` in listener | Partial batch on timeout, size exceeding `batchSize` with producer batch, partial item failure |
| Request/reply | `RabbitTemplate.convertSendAndReceive`, value-returning `@RabbitListener` | Reply matches request, payload/correlation accurate | Timeout, late reply, duplicate request, unroutable request |
| RabbitMQ Stream | `spring-rabbit-stream`, `RabbitStreamTemplate`, `StreamListenerContainer` | Append → consumer receives and replays from chosen offset | Restart, offset tracking, retention, duplicate processing, stream unavailable |
| Protocol interoperability | AMQP 0-9-1 and AMQP 1.0 clients | Protocol A producer → Protocol B consumer on shared topology | Message property differences, type conversion, settlement, routing, auth/TLS |

**Scope distinction:** a queue with `x-queue-type=stream` does not prove the application uses the **native Stream protocol**; RabbitMQ allows accessing streams via other protocols. Only when the application actually uses native stream clients/consumer offsets do you need dedicated Stream client tests. Similarly, port `5672` can serve both **AMQP 0-9-1 and AMQP 1.0** on RabbitMQ 4.x; tests must verify the **client library/handshake**, not infer from the port.

## 3. Testing Pyramid for Asynchronous Systems

```mermaid
flowchart TD
    U["Unit: mapper, validator, idempotency decisions"] --> C["Component: Spring wiring / TestRabbitTemplate"]
    C --> I["Integration: Real RabbitMQ via Testcontainers"]
    I --> E["End-to-end / fault injection: broker + DB + network"]
    E --> O["Observability / recovery assertions"]
```

| Layer | Real Dependencies | What It Proves | Cannot Prove |
| --- | --- | --- | --- |
| **Unit** | JUnit, Mockito, no broker | Right routing key chosen, schema, service call counts, retry policy, error classification logic. | Real exchanges/bindings, broker ack/confirm, network timeouts. |
| **Component** | Spring context, `TestRabbitTemplate` or `RabbitListenerTestHarness` | Annotations, message converters, listener handlers, service wiring. | Broker delivery, real TTL/DLX, SASL/TLS, queue survival across restarts. |
| **Broker integration** | Real RabbitMQ (e.g., Testcontainers) | Topology declaration, routing, consumers, batch wire format, RPC, stream links, protocol conversion. | Network partitions, multi-node races, real cluster failover with a single container. |
| **End-to-end / resilience** | Broker + database/IdP/stream plugin, fault injector | Redelivery, business outcomes, retries/DLQ, recovery, timeouts, idempotency. | Cannot claim exactly-once under every fault without complete design and evidence. |

Synchronous tests like `assertEquals("ok", service.handle(...))` are useful, yet **insufficient** to prove messages route and ack properly across multiple instances. Conversely, integration tests do not need to boot every cloud service: bring in only the dependencies required for the hypothesis under test.

### 3.1. Spring AMQP Testing Utilities

`org.springframework.amqp:spring-rabbit-test` provides:

- **`TestRabbitTemplate`**: dispatches directly to listeners in the Spring context without a broker; primarily routes by **queue name** and invokes listeners on the test thread, so it does not verify exchanges, bindings, publisher confirms, or real queue semantics.
- **`@RabbitListenerTest` and `RabbitListenerTestHarness`**: spies/captures arguments, results, and exceptions on listeners with an `id`; suited for testing async handlers without `Thread.sleep()`.
- **`@SpringRabbitTest`**: adds Spring Rabbit infrastructure in plain Spring Framework tests; **unnecessary** when `@SpringBootTest` already provides matching auto-configuration.
- **`@RabbitAvailable`**: JUnit 5 condition checking whether RabbitMQ is reachable and creating/purging test queues; fits managed test brokers, though tests may **skip** if no broker is present. For CI gates requiring messaging checks, prefer Testcontainers or `broker-required` config so skipped tests never produce a false green pipeline.

Gradle dependency example, selecting compatible versions from the Spring Boot/Spring AMQP BOM:

```groovy
dependencies {
    // Spring AMQP 0-9-1: application already has the starter matching Boot version.
    testImplementation 'org.springframework.amqp:spring-rabbit-test'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    // Testcontainers 2.x: use artifact names with the testcontainers- prefix.
    testImplementation 'org.testcontainers:testcontainers-junit-jupiter'
    testImplementation 'org.testcontainers:testcontainers-rabbitmq'
}
```

Examples use **Testcontainers 2.x**; the 1.x line uses `org.testcontainers:rabbitmq` and `org.testcontainers:junit-jupiter` with `org.testcontainers.containers.RabbitMQContainer`. In Spring Boot 4.x, some starters/test modules may be split or renamed per BOM. **Never pin arbitrary versions** without checking your project's Spring Boot/Testcontainers stack. Along with JUnit 5, integration tests require a Docker/Podman runtime capable of running containers; authoring this lesson **did not run** Docker or builds.

## 4. Unit Tests: Verify Business Decisions Before Connecting to a Broker

Suppose the application has a publisher accepting `RabbitOperations` (an easy-to-mock interface) and a service decoupled from RabbitMQ:

```java
import org.springframework.amqp.rabbit.core.RabbitOperations;

public final class OrderEventPublisher {
    private final RabbitOperations rabbit;

    public OrderEventPublisher(RabbitOperations rabbit) {
        this.rabbit = rabbit;
    }

    public void publishPaid(String operationId, long orderId) {
        if (operationId == null || operationId.isBlank()) {
            throw new IllegalArgumentException("operationId required");
        }
        rabbit.convertAndSend("orders.events", "order.paid",
                operationId + "|" + orderId);
    }
}
```

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;
import org.springframework.amqp.rabbit.core.RabbitOperations;

class OrderEventPublisherTest {
    @Test
    void usesContractedExchangeAndRoutingKey() {
        RabbitOperations rabbit = mock(RabbitOperations.class);
        new OrderEventPublisher(rabbit).publishPaid("op-42", 42L);

        verify(rabbit).convertAndSend("orders.events", "order.paid", "op-42|42");
    }

    @Test
    void rejectsMissingOperationIdBeforePublish() {
        RabbitOperations rabbit = mock(RabbitOperations.class);
        assertThrows(IllegalArgumentException.class,
                () -> new OrderEventPublisher(rabbit).publishPaid("", 42L));
        verifyNoInteractions(rabbit);
    }
}
```

This is a **unit test of the publish decision**, not a broker test. It catches wrong exchange/routing key strings in code, yet **does not know** whether `orders.events` exists, whether `order.paid` has a binding, or whether the message is durably stored. Those checks belong in integration tests.

## 5. Integration Baseline: Real RabbitMQ via Testcontainers

Spinning up an isolated broker tests routing/acks/consumers without relying on a developer-local broker at `localhost:5672`. The example below uses **Spring Boot AMQP 0-9-1** (`spring.rabbitmq.*` properties) and JUnit 5. Each test suite should use isolated queues or randomized names so suites never collide on shared data.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.AnonymousQueue;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.rabbitmq.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
@Import(RabbitRoundTripIT.ProbeConfiguration.class)
class RabbitRoundTripIT {
    @Container
    static final RabbitMQContainer RABBIT = new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:4.1-management"))
            .withEnv("RABBITMQ_DEFAULT_USER", "test")
            .withEnv("RABBITMQ_DEFAULT_PASS", "test-secret-only-for-ci");

    @DynamicPropertySource
    static void rabbitProperties(DynamicPropertyRegistry props) {
        props.add("spring.rabbitmq.host", RABBIT::getHost);
        props.add("spring.rabbitmq.port", RABBIT::getAmqpPort);
        props.add("spring.rabbitmq.username", () -> "test");
        props.add("spring.rabbitmq.password", () -> "test-secret-only-for-ci");
    }

    @Autowired RabbitTemplate template;
    @Autowired AnonymousQueue itOrdersQueue;
    @Autowired Probe probe;

    @Test
    void sendsThroughRealBrokerAndReachesListener() throws Exception {
        template.convertAndSend("", itOrdersQueue.getName(), "order-42");
        assertThat(probe.received.await(10, TimeUnit.SECONDS)).isTrue();
        assertThat(probe.payload).isEqualTo("order-42");
    }

    static class Probe {
        final CountDownLatch received = new CountDownLatch(1);
        volatile String payload;
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class ProbeConfiguration {
        @Bean AnonymousQueue itOrdersQueue() {
            return new AnonymousQueue();
        }

        @Bean Probe probe() {
            return new Probe();
        }

        @Bean ItListener itListener(Probe probe) {
            return new ItListener(probe);
        }

        static class ItListener {
            private final Probe probe;

            ItListener(Probe probe) {
                this.probe = probe;
            }

            @RabbitListener(queues = "#{itOrdersQueue.name}")
            public void receive(String payload) {
                probe.payload = payload;
                probe.received.countDown();
            }
        }
    }
}
```

This is a **test structural template**: a real application needs a Spring Boot entrypoint and compatible AMQP listener infrastructure. In projects with multiple queues/beans of the same type, use `@Qualifier` or distinct bean names; when running multiple test methods, recreate/reset `Probe` per test so a spent latch from a previous test never leaks. Only **one** test method is shown here for illustration.

This test proves the message traversed a **real broker**, yet it uses the **default exchange** (`""`) with the queue name as routing key; it **has not** yet verified the application's `orders.events` exchange and bindings. For production topology, add a test using business exchanges/routing keys and assert delivery to the target queue. `AnonymousQueue` provides isolated test queues, not production durable queues.

### 5.1. When to Use `@ServiceConnection`?

In Spring Boot versions supporting Testcontainers service connections, `@ServiceConnection` on `RabbitMQContainer` can replace `@DynamicPropertySource`. However, `ConnectionDetails` types and matching rules vary across versions and stacks (RabbitMQ AMQP 0-9-1, AMQP 1.0, Stream). **Use it only once you confirm Boot supplies the exact connection details type your application uses**; explicit dynamic host/port properties above clearly document AMQP 0-9-1 and make upgrades easier to diagnose.

### 5.2. Wait on Conditions, Not Fixed Sleeps

Write asynchronous assertions using `CountDownLatch.await(timeout)` or Awaitility with `atMost(...)`. Avoid `Thread.sleep(500)` before reading a queue: on slow CI, 500 ms may be too short; on fast machines, every test wastes time. A **bounded timeout** also lets the pipeline fail clearly if a consumer dies rather than hanging forever.

When asserting database outcomes, wait until the state has **committed** rather than just until the listener is entered:

```java
await().atMost(Duration.ofSeconds(10)).untilAsserted(() ->
        assertThat(orderRepository.findById(42L).orElseThrow().getStatus())
                .isEqualTo("PAID"));
```

This snippet requires Awaitility and imports for `await`, `Duration`, and `assertThat`; it is an **assertion fragment** inside a database-backed integration test, not a standalone Java class. Asserting committed business state is far more meaningful than merely asserting a "received" log line.

## 6. Batching: Distinguish Producer-Created vs. Consumer-Created Before Testing

**Two distinct concepts:**

1. **Producer-created batch**: `BatchingRabbitTemplate` packs N logical messages into **one physical AMQP delivery**; Spring adds header `springBatchFormat=lengthHeader4` so the container de-batches on receipt. If the producer crashes before sending the batch, buffered in-memory records can be lost.
2. **Consumer-created batch**: the producer sends **N separate deliveries**; `SimpleMessageListenerContainer` gathers deliveries per `batchSize`/timeout and invokes the listener **once with a list**. If any delivery is itself a producer batch, de-batching can yield a list **larger than `batchSize`**.

```mermaid
flowchart LR
    subgraph Producer-created
      A1["Logical 1"] --> PA["BatchingRabbitTemplate"]
      A2["Logical 2"] --> PA
      A3["Logical 3"] --> PA
      PA -->|"1 physical delivery / lengthHeader4"| QB[("Queue")]
      QB --> DA["De-batch: 3 logical records"]
    end
    subgraph Consumer-created
      B1["Physical 1"] --> QC[("Another queue")]
      B2["Physical 2"] --> QC
      B3["Physical 3"] --> QC
      QC --> CB["Container gathers deliveries"]
      CB --> LB["Listener List of messages"]
    end
```

### 6.1. Producer-Created Batch: Verify Wire Format and Flush

Conceptual configuration example with an AMQP 0-9-1 `ConnectionFactory` and a lifecycle-managed `TaskScheduler`:

```java
import org.springframework.amqp.rabbit.batch.SimpleBatchingStrategy;
import org.springframework.amqp.rabbit.core.BatchingRabbitTemplate;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.scheduling.TaskScheduler;

// Inside a factory method or test setup:
var strategy = new SimpleBatchingStrategy(3, 64 * 1024, 1_000);
var batchingTemplate =
        new BatchingRabbitTemplate(connectionFactory, strategy, taskScheduler);

batchingTemplate.convertAndSend("", "it.batch.producer", "A");
batchingTemplate.convertAndSend("", "it.batch.producer", "B");
batchingTemplate.convertAndSend("", "it.batch.producer", "C");
// Once 3 items accumulate, the strategy may emit one batch message.
// For an undersized batch in another test, call batchingTemplate.flush().
```

**Key assertions** to perform against a real broker:

- Before listener de-batching, **one** AMQP delivery carries header `springBatchFormat=lengthHeader4` and a body packing multiple items. To inspect the raw frame/delivery, use the native RabbitMQ Java client `basicGet` with **no other consumer** on the queue, instead of inferring from listener call counts.
- With container de-batching enabled, the listener receives all three logical items `A`, `B`, `C` per the configured listener signature.
- When only two items are sent, `flush()`/timeout emits a partial batch; never make tests depend on wall-clock timing when you can trigger `flush()` explicitly.
- When the producer crashes **before flush**, do not expect the broker to hold items still buffered in RAM; if zero event loss is required, use an outbox or durable source queue.

`SimpleBatchingStrategy` groups by exchange/routing key within a batch; when sending to different routing keys, understand how the strategy flushes and test routing per key. When an error occurs on one item inside **one physical delivery**, reject/redelivery can apply to the **entire producer batch**, not just the third logical item.

### 6.2. Consumer-Created Batch: Configuration and List Assertions

```java
import java.util.List;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Component;

@Configuration(proxyBeanMethods = false)
class BatchTestConfig {
    @Bean("consumerBatchFactory")
    SimpleRabbitListenerContainerFactory consumerBatchFactory(ConnectionFactory cf) {
        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(cf);
        factory.setConsumerBatchEnabled(true);
        factory.setBatchListener(true);
        factory.setBatchSize(3);
        factory.setReceiveTimeout(500L);
        return factory;
    }
}

@Component
class OrderBatchListener {
    @RabbitListener(queues = "it.batch.consumer",
            containerFactory = "consumerBatchFactory")
    void onBatch(List<Message> messages) {
        for (Message message : messages) {
            // Production: parse + idempotent service; test asserts committed data.
            System.out.println(new String(message.getBody(),
                    java.nio.charset.StandardCharsets.UTF_8));
        }
    }
}
```

`consumerBatchEnabled=true` enables **de-batching** for producer batches; the factory configures the required support. In recent Spring AMQP releases, `consumerBatchEnabled` also marks the listener as a batch listener; setting `batchListener=true` explicitly improves readability. **`batchSize=3` does not guarantee every invocation receives exactly 3 items**: timeouts emit partial batches, and de-batching a producer-created batch can yield more than 3 logical items.

**Cases to test**:

| Input and Context | Valid Assertion | Fragile/Wrong Assertion |
| --- | --- | --- |
| 3 independent deliveries, single consumer, empty queue beforehand | Each message processes once at the business level; the list may batch up to 3 if timing aligns. | Every environment is guaranteed to invoke the listener only once. |
| 2 deliveries, no third message | Partial batch dispatches after configured timeout. | Must block forever waiting for `batchSize`. |
| One producer batch holding 5 logical items | De-batching preserves all 5 logical items; a single list may exceed physical `batchSize`. | List must contain at most 3 items. |
| One item throws an exception | Requires retry/requeue/DLQ policy and idempotency for the batch or individual items. | RabbitMQ automatically acks the other two items inside the same physical batch. |

**Stable strategy:** in business tests, assert on the **complete set of committed `operationId`s** rather than hardcoding exact `List` callback counts (since batch boundaries vary with scheduling, prefetch, and timeouts). Assert exact batch sizes only when you **deliberately control** the environment, consumer count, and flush/timeout triggers to test batch boundaries themselves.

## 7. RPC: Testing Replies, Correlation, and Unknown State on Timeout

`RabbitTemplate.convertSendAndReceive()` sends a request and waits for a correlated reply. When the broker supports **Direct Reply-To**, Spring AMQP normally uses it by default; replies are not buffered in a durable queue for replay if the caller loses its connection. Never claim "send succeeded so the remote method committed".

```mermaid
sequenceDiagram
    participant C as Client RabbitTemplate
    participant Q as RabbitMQ request queue
    participant S as @RabbitListener RPC server

    C->>Q: Request + replyTo + correlation
    Q->>S: Deliver request
    S->>S: Validate + business logic
    S-->>C: Reply routed via replyTo
    Note over C,S: If replyTimeout elapses, caller may receive null
    Note over C,S: Server may still finish processing and reply late
```

### 7.1. Testing the Happy Path

RPC handler:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class ShippingQuoteRpcHandler {
    @RabbitListener(queues = "it.rpc.quotes")
    public String quote(String request) {
        if (!request.startsWith("weight:")) {
            throw new IllegalArgumentException("Invalid quote request");
        }
        return "quote:" + request.substring("weight:".length());
    }
}
```

Integration test once `it.rpc.quotes` and the listener are declared and running:

```java
@Test
void rpcReplyIsCorrelatedToRequest() {
    Object reply = rabbitTemplate.convertSendAndReceive(
            "", "it.rpc.quotes", "weight:5");
    assertThat(reply).isEqualTo("quote:5");
}
```

Here `rabbitTemplate` is a test context bean connected to the real broker; the snippet **does not declare the queue or start the listener itself**. In tests with multiple concurrent callers, send distinct request payloads/correlations and assert every reply matches its corresponding request, rather than merely counting total replies.

### 7.2. Timeout Does Not Prove the Server Didn't Process It

With `RabbitTemplate`, `replyTimeout` defaults to **5 seconds**; on expiration, `convertSendAndReceive(...)` returns **`null`**. Test against an **existing queue with zero consumers** so you do not confuse a timeout with an unroutable message error:

```java
RabbitTemplate shortTimeoutTemplate = new RabbitTemplate(connectionFactory);
shortTimeoutTemplate.setReplyTimeout(250L); // test-only

Object reply = shortTimeoutTemplate.convertSendAndReceive(
        "", "it.rpc.no-consumer", "operation:op-101");

assertThat(reply).isNull();
// Clean up queue it.rpc.no-consumer after test: request may still be waiting!
```

`it.rpc.no-consumer` must exist beforehand with no consumer; the template does not fail on unroutable because the queue exists. A short timeout suits controlled lab tests; never treat `250 ms` as a production SLA. When a request **reaches** the server yet the reply arrives late, the caller still receives `null` even though the server committed side effects. The accurate conclusion is **UNKNOWN** state, not automatically "business operation failed".

### 7.3. Three Most Important RPC Cases

| Case | Outcome to Assert | Pitfall to Avoid |
| --- | --- | --- |
| Timely reply | Exact payload, exact correlation, no cross-request reply mix-up. | Checking only non-null reply without checking request ID. |
| Reply arrives after timeout | Caller times out; late reply is handled/logged by `replyErrorHandler` or configured handler. | Feeding an old request's late reply into a new request. |
| Request retry after timeout | `operationId` stays identical; server-side inbox/idempotency blocks duplicate side effects. | Minting a new request ID and charging/saving the order a second time. |

Also test **unroutable** requests with `mandatory` and publisher returns: distinguish `NO_ROUTE` from consumer timeouts. When the server throws an exception, how errors return to the RPC caller depends on reply/error handler configuration; never assume a Java exception travels over the wire like an in-JVM method call.

**Batch RPC is a different problem:** a `List<?>` batch listener does not support 1:1 correlated replies per item automatically; never put a batch `@RabbitListener` into an RPC pipeline expecting Spring to match each element's reply. If you need RPC over N items, wrap them in one request envelope returning **one response envelope**, or send individual correlated requests.

## 8. RabbitMQ Stream: Offsets and Replay Differ from Standard Queue Acks

A RabbitMQ Stream is an **append-only log**, allowing multiple consumers to read the same messages from different offsets within retention limits. Stream consumers do not remove messages from the log when "acking" as on AMQP queues. Therefore, stream tests require their own criteria:

- Producer appends a record and receives a publish confirmation/result via the native stream API.
- Consumer starts from `first`, `next`, a specific offset, or a stored offset; verify **replay** per business requirements.
- On consumer restart, stored offset tracking decides where consumption resumes; test duplicates and **idempotency**.
- Old segments can be deleted by **retention policies**, so never assume every offset lives forever.

### 8.1. Setup Using the Native Stream Client

Spring AMQP provides `org.springframework.amqp:spring-rabbit-stream` with `RabbitStreamTemplate` and `StreamListenerContainer`/`StreamRabbitListenerContainerFactory`. RabbitMQ requires enabling the **`rabbitmq_stream` plugin**, where the Stream protocol listens on **port `5552`** by default, distinct from AMQP's port 5672.

```bash
# Illustrative command only in an authorized test environment.
rabbitmq-plugins enable rabbitmq_stream
```

```java
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;
import org.springframework.amqp.rabbit.listener.RabbitListenerContainerFactory;
import org.springframework.rabbit.stream.listener.StreamListenerContainer;
import org.springframework.rabbit.stream.config.StreamRabbitListenerContainerFactory;
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class StreamTestConfig {
    @Bean
    RabbitStreamTemplate streamTemplate(Environment env) {
        return new RabbitStreamTemplate(env, "it.stream.orders");
    }

    @Bean("streamTestListenerFactory")
    RabbitListenerContainerFactory<StreamListenerContainer> streamTestListenerFactory(
            Environment env) {
        var factory = new StreamRabbitListenerContainerFactory(env);
        factory.setConsumerCustomizer((id, builder) ->
                builder.offset(OffsetSpecification.first()));
        return factory;
    }
}
```

Here `Environment env` is **`com.rabbitmq.stream.Environment`**, *not* `org.springframework.core.env.Environment` or AMQP 1.0's `com.rabbitmq.client.amqp.Environment`. Configure the stream environment bean pointing to port `5552` with matching URI/credentials/networking per plugin config; **never substitute a 0-9-1 `CachingConnectionFactory`**.

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class StreamOrdersListener {
    @RabbitListener(id = "it-stream-orders", queues = "it.stream.orders",
            containerFactory = "streamTestListenerFactory")
    public void onEvent(String payload) {
        // Test records eventId; business effect must be idempotent on replay.
        System.out.println("stream event=" + payload);
    }
}
```

The stream listener factory supports a subset of annotation properties compared to queue listeners; `queues` on a stream listener should target **one stream**. Never assume `concurrency`/ack/requeue attributes from `SimpleRabbitListenerContainerFactory` work identically.

### 8.2. Testing Publish and Offset Replay

```java
// In an integration test, the stream and Environment were already created.
Boolean accepted = streamTemplate.convertAndSend("event-42")
        .get(10, java.util.concurrent.TimeUnit.SECONDS);
assertThat(accepted).isTrue();
```

`RabbitStreamTemplate.convertAndSend` returns `CompletableFuture<Boolean>`; a `true` from the send future **does not prove** downstream analytics committed to the DB. Replay tests should attach a **native consumer/stream listener with `OffsetSpecification.first()`** on an isolated test stream and **verify the event ID** reappears in the new consumer. For broker-stored offset tracking, test both a new consumer name and the original consumer identity after restart if the app relies on it.

**Never write tests asserting** "after consumption the message disappears from the queue" for a Stream. Instead, assert offsets/records and retention policies. If production uses super streams, add tests for partition routing, per-partition offsets, and single-active-consumer behavior rather than testing only a single stream.

### 8.3. Testcontainers for Streams Needs More Than Exposing a Port

A `RabbitMQContainer` set up for AMQP 0-9-1 **does not guarantee** the Stream plugin is enabled or port 5552 is open. Integration tests must:

1. Use an image/config enabling `rabbitmq_stream` before connecting.
2. Expose port `5552` via Testcontainers and connect to the **mapped port**, never hardcoding `localhost:5552`.
3. Handle advertised host/port metadata returned by the broker to the Stream client, especially inside Docker networks. **Exposing the port alone is insufficient** if the broker advertises an internal container address unreachable from the test JVM.
4. Provision the stream before publishing, configure retention/consumer offsets explicitly, and clean up resources afterward.

A test failing to connect due to misconfigured Stream metadata should be classified as an **environment/network failure**, not reported as "stream replay broken" or silently skipped. For projects using only `RabbitTemplate` on standard queues, **keep** the Stream plugin out of baseline CI if unused.

## 9. Protocol Testing: AMQP 0-9-1, AMQP 1.0, and Interoperability

RabbitMQ **4.0+** supports native AMQP 1.0 alongside AMQP 0-9-1 on the broker; port **5672** accepts both by default, with the broker distinguishing them via the **protocol header/handshake**. To prove which protocol an application uses, verify the actual client stack:

| Protocol / Client | Spring API | What Must Be Tested |
| --- | --- | --- |
| AMQP 0-9-1 | `RabbitTemplate`, `CachingConnectionFactory`, `@RabbitListener` with SMLC/DMLC | Exchanges, bindings, queues, `basic.ack`/`basic.nack`, confirms/returns, 0-9-1 headers. |
| RabbitMQ AMQP 1.0 | `RabbitAmqpTemplate` and matching AMQP 1.0 listener/connection factory beans | Address v2, sender outcomes, link/settlement, SASL, 1.0 properties. |
| Native RabbitMQ Stream protocol | `RabbitStreamTemplate`, Stream client `Environment` | Stream metadata, offsets, retention, super stream partitions, publisher confirmations. |

**Do not take an AMQP 0-9-1 test, change a port, and call it a protocol test.** Both protocols can share port 5672 while having completely different acknowledgement semantics, message properties, and APIs. A real protocol test must instantiate **both clients/stacks** or verify the API in use is genuinely AMQP 1.0.

### 9.1. Interoperability Matrix Through a Shared Queue

Suppose a RabbitMQ 4.x broker has exchange `it.interop.events` and queue `it.interop.received` bound with `created`. Run inside **one test vhost** using UTF-8/JSON payloads with a fixed schema.

| Producer | Consumer | Key Assertion |
| --- | --- | --- |
| AMQP 0-9-1 `RabbitTemplate` | AMQP 0-9-1 listener | Baseline routing/body/headers, 0-9-1 ack/retry. |
| AMQP 1.0 `RabbitAmqpTemplate` | AMQP 1.0 listener | Sender outcome, address v2, 1.0 settlement/consumption. |
| AMQP 0-9-1 `RabbitTemplate` | AMQP 1.0 listener | Broker translates contracted message properties; payload, content type, correlation ID verified. |
| AMQP 1.0 `RabbitAmqpTemplate` | AMQP 0-9-1 listener | Reverse translation of properties/headers, routing key, redelivery; zero business payload loss. |

To prevent **competing consumers** from causing non-deterministic results, run only **one consumer on the queue** per cell of the matrix, or use separate queues with identical declarations. When consumers A and B listen on the same queue, RabbitMQ delivers each message to only one of them; A receiving it does not prove B works. To **broadcast**, bind **two separate queues** to the same exchange.

### 9.2. Properties Prone to Bugs Across Protocols

- `messageId`, `correlationId`, `replyTo`, `contentType`, headers/application properties, and delivery mode/persistence.
- Routing addresses: RabbitMQ AMQP 1.0 recommends **address v2** (`/exchanges/<exchange>/<routing-key>`, `/queues/<queue>`); never assume a 0-9-1 exchange name maps verbatim inside a hand-built URI.
- Header data types: maps/lists/byte arrays and annotations can be converted by the broker/client; assert **contracted values** rather than unnecessary implementation-specific Java classes.
- TTL, delays, dead-lettering, redelivery, priority, and stream-specific properties; include cases only if your application actually uses them.
- Auth/transport: SASL, TLS/mTLS, vhost permissions; never use a shared admin account to mask runtime permission errors.

The objective is preserving the **business envelope** and accurate routing/settlement rules, not proving every non-contracted metadata field round-trips byte-for-byte.

## 10. Fault Injection: Testing Failure Windows Invisible on the Happy Path

```mermaid
sequenceDiagram
    participant P as Producer
    participant A as RabbitMQ
    participant C as Consumer
    participant D as Business DB

    P->>A: Publish operationId=op-7
    A->>C: Deliver op-7
    C->>D: Commit business effect + dedupe marker
    D-->>C: Commit OK
    Note over C,A: Connection drops before broker records ack
    A->>C: Redelivery op-7
    C->>D: Duplicate operationId, skip side effect
    C-->>A: Ack after safe processing
```

Tests should **inject faults at exact boundaries** rather than merely running `kill -9` on a container at a random instant. Common boundaries:

| Failure Window | Possible Outcome | Assertion to Place |
| --- | --- | --- |
| Producer DB commits before broker publish | DB has record while event isn't sent if crash occurs. | Outbox written in same transaction; relay can republish. |
| Broker accepts message, confirm lost | Producer retries and creates duplicate. | Idempotent consumer: single business effect. |
| Batch producer crashes before flush | Logical items still in RAM may be lost. | Do not promise durability; test outbox if lossless guarantee required. |
| Batch consumer processes 2/3, 3rd item fails | Physical or consumer batch retries/acks per container config. | Never duplicate the 2 committed items; verify DLQ/partial failure policy. |
| RPC commits on server, reply lost | Caller times out while server succeeded. | Lookup/reconcile by `operationId`; do not resend as a brand-new action. |
| Stream consumer saves DB then crashes before offset store | Record replays after restart. | Offset recovers per policy; business effect is idempotent. |
| AMQP 1.0 delivery unsettled | Can redeliver when link/connection recovers. | Message causes no duplicate side effects. |

### 10.1. Verifying Idempotency via Data, Not Just `verify(times(1))`

Suppose `PaymentEventService` writes to PostgreSQL; enforce a unique constraint `(consumer_name, operation_id)` in the **same transaction** as the payment state update:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(80) NOT NULL,
    operation_id VARCHAR(100) NOT NULL,
    PRIMARY KEY (consumer_name, operation_id)
);
```

Key integration check:

1. Send an event with `operationId=op-7` **twice** (or force redelivery after commit).
2. Wait for the database to reach the expected business state.
3. Assert **business side-effect count == 1** and dedupe marker == 1, not just how many times the listener was invoked.
4. Check ack/DLQ/retry and attempt metrics to confirm duplicates were cleanly recognized.

If a test only checks `verify(service, times(1))`, it can **hide** a real redelivery bug when the broker delivers twice. Reliability tests must allow duplicate deliveries while preventing duplicate **business effects**.

### 10.2. Choosing Repeatable Fault-Injection Points

- Use a test-controlled **failpoint** right after DB commit/before ack or right after publish/before client confirm recording; avoid hoping for lucky millisecond timing.
- Drop connections or stop consumers/containers deterministically, recover them, and wait on a timeout-bounded condition.
- Use isolated test queues/vhosts and clean up afterward. When testing DLX, use dedicated source and DLQ queues; verify payloads and `x-death`/metadata for your broker version.
- Never run fault injection on production RabbitMQ or an unisolated shared CI cluster.

## 11. Fighting Flaky Tests: Concurrency, Isolation, and Timeouts

Messaging tests often flake due to misunderstood mechanics:

| Anti-Pattern | Why It Fails | Replacement |
| --- | --- | --- |
| `Thread.sleep(300)` before asserting | Scheduling/CI slowness causes intermittent passes and failures. | Awaitility or latches with explicit deadlines. |
| Tests A and B share `orders.work` | Messages leak across tests; consumers steal each other's deliveries. | Isolated test queues/vhosts, unique names, or dedicated contexts. |
| `purgeQueue()` while listeners remain active | Deletes messages currently in flight for another test. | Never share queues; clean up after stopping containers. |
| Asserting batch callbacks always receive exactly N items | Batch boundaries vary with prefetch/timeouts and producer batches. | Assert processed IDs; constrain boundaries only when testing boundaries. |
| Asserting global ordering across multiple consumers | RabbitMQ does not guarantee strict business-effect order across retries/redeliveries/parallelism. | Test ordering per business key or restrict concurrency. |
| Testing RPC timeout using a nonexistent queue | Tests routing errors rather than worker timeouts. | Existing queue, zero consumers, intentional `mandatory` configuration. |
| Stream test defaults consumer to `next` | Misses records published before subscription. | Use `OffsetSpecification.first()` or an explicit offset. |
| Mocking everything and calling it end-to-end | Exercises neither broker nor protocol. | Use Testcontainers/real broker for messaging contracts. |
| Asserting message counts without asserting DB | Message may arrive while side effect fails. | Verify transactions, markers, and idempotency directly. |
| Leaving queues/streams uncleaned | Stale backlogs/offsets skew subsequent runs. | Isolated names, lifecycle cleanup, per-suite containers. |

**Distinguish determinism from realism:** unit tests must be strictly deterministic; messaging integration tests have natural latency so they assert **eventually** within a deadline. Never turn timeouts into `catch(Exception ignored) {}` or skip tests when a required CI broker is unreachable.

## 12. Final Test Matrix Mapped to Real Products

| Product / Flow | Mandatory Baseline | Add If Batching | Add If RPC | Add If Stream | Add If Migrating Protocol |
| --- | --- | --- | --- | --- | --- |
| Notification worker on AMQP 0-9-1 queue | Routing, ack/retry/DLQ, idempotency | No | No | No | No |
| Bulk record import worker | Routing + database commit | Producer vs. consumer batch, partial flush, item failure | No | No | If clients mix protocols |
| Shipping quote RPC | Request/reply topology | Do not use batch listener for 1:1 replies | Correlation, late reply, timeout, `UNKNOWN`, retry dedup | No | If one side switches protocol |
| Analytics replay with stream | Event schema + committed data | Only if app actually batches records | No | Offsets, retention, restart, super stream | If AMQP producer and Stream consumer interoperate |
| System migrating 0-9-1 → 1.0 | Routing + final data state | Per legacy features if any | Per RPC if any | Per stream if any | Bidirectional interop + headers/settlement/TLS |

### 12.1. Criteria for an Effective Test Suite

A test suite is valuable when it answers both **business** and **operational** questions:

1. Messages reach the **right queue/stream** with the right schema after exchange/binding/address mapping.
2. When consumers succeed, business data commits and ack/settlement follows proper semantics.
3. On failure, retry/requeue/DLQ/timeouts reflect the **right error category**, never silently dropping messages or looping forever.
4. For batches, verify **logical items**, **physical delivery** counts, and partial failure policies without conflating them.
5. For RPC, replies match the exact request, and timeouts/late replies never cause duplicate business effects.
6. For streams, offsets/replay/retention follow log semantics rather than traditional queue assumptions.
7. For protocols, clients genuinely speak 0-9-1/1.0/Stream, and message contracts plus permissions remain valid.
8. Tests have explicit stop conditions, isolated resources, and reproducible CI outcomes.

## 13. Common Misconceptions

| Misconception | Accurate Reality |
| --- | --- |
| "`TestRabbitTemplate` passing proves RabbitMQ routing/confirms work." | It invokes listeners directly by queue name **without a broker**; use broker integration tests for routing/confirms. |
| "`batchSize=3` means callbacks always receive 3 items." | Partial batches and producer de-batching can yield logical counts other than 3. |
| "A batch is N physical messages on the broker." | Producer-created batches pack N logical items into **one** physical delivery; consumer batches gather multiple deliveries. |
| "RPC timeout means the worker hasn't done anything." | The worker may already have committed; state is **UNKNOWN** until reconciled. |
| "One batch listener can automatically return N correlated RPC replies." | Batch listeners do not maintain a 1:1 input-to-reply correlation mapping. |
| "Stream consumption deletes messages from the queue." | Streams are append-only logs; consumers track offsets within retention limits. |
| "Changing port 5672 to 5671/5552 switches AMQP 0-9-1 to 1.0." | 5671 is typically TLS and 5552 is native Stream; 0-9-1 and 1.0 can both use 5672. |
| "Publisher confirm means the consumer updated the DB." | Confirms mark broker accept/persist boundaries, not consumer business side effects. |
| "Running Testcontainers means unit tests aren't needed." | Unit tests catch mapping/domain bugs cheaply and fast; broker tests verify messaging contracts at another layer. |

## 14. Summary

Spring AMQP testing should follow **product scope down to technical layers**, not start by enabling every conceivable RabbitMQ plugin. For standard queue flows, pair unit tests, targeted `spring-rabbit-test` checks, and real-broker integration tests. **Batching** requires distinguishing producer-created vs. consumer-created, flushes/partial lists, and ack granularity. **RPC** requires correlation, timeouts, late replies, and handling `UNKNOWN` via idempotency/reconciliation. **Streams** require offsets, replay, retention, and Stream protocol metadata. **Protocol tests** require real 0-9-1/1.0 clients and bidirectional interoperability checks during stack transitions.

**Final guarantees must be measured in committed business data**, not merely listener logs or `convertAndSend()` calls. Combining publisher confirms, consumer acknowledgements/settlement, retries, dead-lettering, transactions, and idempotent `operationId`s turns asynchronous tests into strong evidence of end-to-end reliability.

### References

- [Spring AMQP — Testing Support](https://docs.spring.io/spring-amqp/reference/testing.html): `spring-rabbit-test`, `TestRabbitTemplate`, `@RabbitListenerTest`, `@SpringRabbitTest`, `@RabbitAvailable`.
- [Spring AMQP — Sending Messages / Batching](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html): `BatchingRabbitTemplate`, `SimpleBatchingStrategy`, flushing, and producer-created batches.
- [Spring AMQP — `@RabbitListener` with Batching](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/batch.html): `consumerBatchEnabled`, batch listeners, partial batches, and ack implications.
- [Spring AMQP — Request/Reply Messaging](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html): direct reply-to, `replyTimeout`, `replyErrorHandler`, and late replies.
- [Spring AMQP — RabbitMQ Stream Support](https://docs.spring.io/spring-amqp/reference/stream.html): `RabbitStreamTemplate`, `StreamListenerContainer`, offsets, and super streams.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@ServiceConnection`, `@DynamicPropertySource`, and connection details.
- [Testcontainers for Java — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/): dependencies and `RabbitMQContainer` for Testcontainers 2.x.
- [RabbitMQ — Streams and Super Streams](https://www.rabbitmq.com/docs/streams): offsets, retention, and stream semantics.
- [RabbitMQ — Stream Plugin](https://www.rabbitmq.com/docs/stream): plugin, Stream protocol, and listener port 5552.
- [RabbitMQ — AMQP 1.0](https://www.rabbitmq.com/docs/amqp): dual protocols, version negotiation, and interoperability.
