# spring-rabbit-test, @SpringRabbitTest, and @RabbitListenerTest

In applications using **Spring AMQP**, testing messaging is not like testing an ordinary synchronous method. A producer can publish via `RabbitTemplate` and return before `@RabbitListener` is ever called; the broker still has to route through exchanges, queues, and bindings; and the consumer may ACK, NACK, retry, dead-letter, or receive redeliveries upon connection loss. A test that only checks whether a listener method was called is insufficient to conclude that asynchronous processing is reliable.

The **`spring-rabbit-test`** library supports multiple testing levels: setting up lightweight Spring Rabbit infrastructure with **`@SpringRabbitTest`**, instrumenting listeners via Mockito spies and invocation capture with **`@RabbitListenerTest`**, testing directly without a broker using **`TestRabbitTemplate`**, or running real-broker integration tests with **`@RabbitAvailable`** and tools like Testcontainers.

This lesson belongs to the **Testing** chapter of the **SPRING_AMQP** module. The goal is to understand the capabilities and limitations of each tool, build JUnit 5 examples verifying `@RabbitListener`, and know when real RabbitMQ tests are mandatory to verify routing, confirms, ACK/NACK, retries, dead-lettering, transactions, and recovery.

## 1. Choose the Testing Layer Before Choosing an Annotation

| Testing Layer | Runs Real RabbitMQ? | Main Components | What It Verifies | What It Cannot Prove |
|---|---|---|---|---|
| **Unit test** | No | JUnit 5, Mockito, service/listener classes | Validation, mapping, branching, exceptions, dependency calls | Listener container, routing, ACK/NACK, or broker recovery |
| **Brokerless listener test** | No | `TestRabbitTemplate`, test context, listener beans | Adapter invoking listener, payload conversion, simulated replies | Exchange routing, real deliveries, quorum/TTL/DLX, and network |
| **Listener instrumentation** | Depends on context setup | `@RabbitListenerTest` + `RabbitListenerTestHarness` | Spies, invocation arguments, result/exception, waiting for async callbacks | Does not provide a broker itself; does not replace end-to-end tests |
| **Spring Rabbit test context** | Only needed if test actually connects | `@SpringRabbitTest` | Provides `ConnectionFactory`, `RabbitTemplate`, `RabbitAdmin`, listener factory | Does not start a RabbitMQ broker itself |
| **Integration test** | **Yes** | `@RabbitAvailable`, RabbitMQ Testcontainers, or dedicated CI broker | Exchange/queue/binding, ACK/NACK, DLX, redelivery, publisher confirms | Does not by itself represent full production network/cluster |
| **Fault/chaos test** | **Yes** | Network proxy, stopping/restarting broker, containers | Disconnections, ambiguous outcomes, duplicates, and recovery | Does not guarantee every possible system execution schedule is covered |

**No single annotation replaces the entire test pyramid.** `@SpringRabbitTest` provides Spring beans; `@RabbitListenerTest` lets you observe listeners; only adding a real broker lets you verify RabbitMQ behavior at the protocol level.

~~~mermaid
flowchart TB
    UNIT["Unit test: business rules"] --> MOCK["Listener adapter: TestRabbitTemplate"]
    MOCK --> HAR["Harness: spy + capture"]
    HAR --> INT["RabbitMQ integration: routing + ACK/DLX"]
    INT --> FAULT["Fault injection: reconnect + duplicate"]
~~~

Each layer should have its own goal, execution speed, and failure signal. Unit tests run frequently; integration tests verify communication contracts; fault tests protect hard-to-reproduce boundaries.

## 2. Installing the spring-rabbit-test Dependency

Add the test dependency matching your Spring AMQP version. If the project uses Spring Boot, let the Boot BOM manage versions rather than picking an incompatible standalone version.

### Maven

~~~xml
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

    <dependency>
        <groupId>org.springframework.amqp</groupId>
        <artifactId>spring-rabbit-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

### Gradle

~~~groovy
implementation 'org.springframework.boot:spring-boot-starter-amqp'
testImplementation 'org.springframework.boot:spring-boot-starter-test'
testImplementation 'org.springframework.amqp:spring-rabbit-test'
~~~

`spring-rabbit-test` provides utilities specifically for **RabbitMQ listeners with Spring AMQP**; do not add it as a production runtime dependency if it is only needed for tests. Mockito/JUnit 5 are typically provided by `spring-boot-starter-test`; when using plain Spring Framework, add them explicitly and configure the appropriate test engine.

### Package / Import Distinctions

| API | Package to Know | Role |
|---|---|---|
| `@SpringRabbitTest` | `org.springframework.amqp.rabbit.test.context.SpringRabbitTest` | Adds infrastructure beans to the Spring test context |
| `@RabbitListenerTest` | `org.springframework.amqp.rabbit.test.RabbitListenerTest` | Enables listener spy/capture |
| `RabbitListenerTestHarness` | `org.springframework.amqp.rabbit.test.RabbitListenerTestHarness` | Retrieves spies, delegates, and invocation data |
| `TestRabbitTemplate` | `org.springframework.amqp.rabbit.test.TestRabbitTemplate` | Invokes listeners directly without a broker |
| `@RabbitAvailable` | `org.springframework.amqp.rabbit.junit.RabbitAvailable` | JUnit 5 condition: runs integration tests only when a broker is available |

**JUnit note:** `@RabbitAvailable` is processed by `RabbitAvailableCondition` via JUnit Jupiter (`@ExtendWith`), even though its package name contains `junit` rather than `junit.jupiter`. Do not confuse it with the legacy JUnit 4 `@Rule` `BrokerRunning` in older docs; check the Javadoc for the exact Spring AMQP release branch your project uses.

## 3. @SpringRabbitTest: Minimal Test Context for RabbitMQ

`@SpringRabbitTest` (introduced in Spring AMQP **2.3**) is used when you want to test via the **Spring TestContext** **without booting an entire Spring Boot application**. This annotation registers the following infrastructure beans:

| Provided Bean | Typical Bean Name | Purpose |
|---|---|---|
| `CachingConnectionFactory` | `autoConnectionFactory` | Connection/channel caching for tests |
| `RabbitTemplate` | `autoRabbitTemplate` | Producer and request/reply API |
| `RabbitAdmin` | `autoRabbitAdmin` | Declaring RabbitMQ topology |
| `RabbitListenerContainerFactory` | `autoContainerFactory` | Creating listener containers |
| `@EnableRabbit` infrastructure | `@RabbitListener` processors | Detecting listeners and registering containers |

These beans **do not create an embedded RabbitMQ broker inside the JVM**. When the application starts connecting, a broker must be available. When paired with `@RabbitAvailable`, the test's connection factory can leverage the broker configuration supplied by the condition.

### 3.1. JUnit 5 Example Verifying Infrastructure

~~~java
import static org.junit.jupiter.api.Assertions.assertNotNull;

import org.junit.jupiter.api.Test;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.amqp.rabbit.test.context.SpringRabbitTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Configuration;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(SpringRabbitInfrastructureTest.Config.class)
@SpringRabbitTest
class SpringRabbitInfrastructureTest {

    @Autowired RabbitTemplate template;
    @Autowired RabbitAdmin admin;
    @Autowired RabbitListenerEndpointRegistry registry;

    @Test
    void infrastructureBeansAreAvailable() {
        assertNotNull(template);
        assertNotNull(admin);
        assertNotNull(registry);
    }

    @Configuration
    static class Config {
        // Add listener, exchange/queue/binding beans if needed by the test.
    }
}
~~~

The test above only verifies **bean wiring**; it does not send any message through a broker. To test routing/consumption, declare the topology, listener, and a real RabbitMQ instance. Never equate "test context initialized successfully" with "the broker works".

### 3.2. When Not to Use @SpringRabbitTest?

In `@SpringBootTest`, Spring Boot AMQP auto-configuration already creates the RabbitMQ infrastructure from your application properties. Documentation for `@SpringRabbitTest` **discourages** combining this annotation with Spring Boot tests to avoid overlapping bean-creation mechanisms. For Boot tests, use `@SpringBootTest` (or an explicitly designed context slice) and add `@RabbitListenerTest` when instrumentation is needed.

You can configure the container type on `@SpringRabbitTest` via its `containerType` attribute; however, **switching SMLC/DMLC** does not turn a unit test into an integration test and does not guarantee identical batching, transaction, or ACK semantics.

## 4. @RabbitListenerTest: Attaching Spies and Capture to Listeners

`@RabbitListenerTest` is placed on a `@Configuration` class to replace the normal `@RabbitListener` processor with **`RabbitListenerTestHarness`**. It also enables `@RabbitListener` detection like `@EnableRabbit`. Once the test context is created, the harness can:

1. **Spy:** wrap the listener in a **Mockito spy**, allowing `verify(...)` or custom `Answer` stubs while still invoking the real method when appropriate.
2. **Capture:** record arguments, return values, and Throwables from each listener invocation; tests can wait for captured data instead of calling `Thread.sleep`.

Both options are controlled independently:

~~~java
@Configuration
@RabbitListenerTest(spy = true, capture = true)
class ListenerHarnessConfiguration {
    // @Bean definitions for listeners to observe.
}
~~~

The defaults for `@RabbitListenerTest` are **`spy=true`, `capture=false`**. If you only need to record `InvocationData` without a Mockito spy, use `@RabbitListenerTest(spy=false, capture=true)`.

**Limitations to remember:** a listener you want to spy/capture must have an **explicit `id`** on `@RabbitListener`; **`final` listener methods** cannot be spied/advised by this mechanism. AOP proxies, overloaded methods, custom factories, and complex lifecycles should also be verified in integration tests rather than assuming Mockito sees the exact target method.

## 5. Hands-On with RabbitListenerTestHarness: Waiting for Callbacks Instead of Sleep

Suppose the application needs to verify that a consumer receives a command from queue `tests.order.created`. We write a short integration test using **`@SpringJUnitConfig`**, **`@SpringRabbitTest`**, **`@RabbitAvailable`**, and **`@RabbitListenerTest`**.

### 5.1. Listener with an id and Non-Final Method

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;

public class OrderCreatedListener {
    @RabbitListener(
            id = "orderCreatedListener",
            queues = "tests.order.created",
            containerFactory = "autoContainerFactory")
    public void handle(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }
        // Simple test: real business logic may delegate to a separate service.
    }
}
~~~

`containerFactory = "autoContainerFactory"` references the factory created by `@SpringRabbitTest`, **not the default factory name of a full Spring Boot application**. In Boot projects, you typically use `rabbitListenerContainerFactory` or your application's actual factory bean name.

### 5.2. Test with Spy and Capture

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.verify;

import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.junit.RabbitAvailable;
import org.springframework.amqp.rabbit.test.RabbitListenerTest;
import org.springframework.amqp.rabbit.test.RabbitListenerTestHarness;
import org.springframework.amqp.rabbit.test.context.SpringRabbitTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@RabbitAvailable(queues = "tests.order.created")
@SpringJUnitConfig(OrderListenerIntegrationTest.Config.class)
@SpringRabbitTest
class OrderListenerIntegrationTest {

    @Autowired
    RabbitTemplate rabbitTemplate;

    @Autowired
    RabbitListenerTestHarness harness;

    @Test
    void shouldCaptureListenerInvocation() throws Exception {
        rabbitTemplate.convertAndSend("tests.order.created", "order-42");

        RabbitListenerTestHarness.InvocationData data =
                harness.getNextInvocationDataFor(
                        "orderCreatedListener", 10, TimeUnit.SECONDS);

        assertNotNull(data, "Listener was not invoked within 10 seconds");
        assertEquals("order-42", data.getArguments()[0]);
        assertNull(data.getThrowable());

        OrderCreatedListener spy = harness.getSpy("orderCreatedListener");
        assertNotNull(spy);
        verify(spy).handle("order-42");
    }

    @Configuration
    @RabbitListenerTest(spy = true, capture = true)
    static class Config {
        @Bean
        OrderCreatedListener orderCreatedListener() {
            return new OrderCreatedListener();
        }
    }
}
~~~

This example uses a **real broker**, defaulting to local per `@RabbitAvailable` conditions unless configured with another test address. `@RabbitAvailable(queues=...)` creates and prepares queues before the test, **purges between tests** by default, and cleans up queues after the test suite completes; never point it at a broker/vhost containing production data.

**Why use `getNextInvocationDataFor`?** RabbitMQ listeners run on consumer threads. If you write:

~~~java
rabbitTemplate.convertAndSend("tests.order.created", "order-42");
verify(spy).handle("order-42");  // May run before the listener!
~~~

the test becomes *flaky*: `convertAndSend` only sends the message without waiting for the consumer to process it. `getNextInvocationDataFor(id, 10, SECONDS)` performs a bounded wait for the invocation, allowing the test to confirm an observed event without an arbitrary `Thread.sleep(2000)`.

### 5.3. Capturing Errors and Return Values

`InvocationData` holds:

| Method | Contents | Usage |
|---|---|---|
| `getArguments()` | Arguments passed to the listener method | Inspect payload, headers, or converted objects |
| `getResult()` | Value returned by the listener method (if any) | Inspect request/reply or method outcome |
| `getThrowable()` | Exception thrown inside the tracked method | Inspect validation/error paths |

The following example sends an empty payload so the listener throws an exception:

~~~java
rabbitTemplate.convertAndSend("tests.order.created", "");

RabbitListenerTestHarness.InvocationData data =
        harness.getNextInvocationDataFor(
                "orderCreatedListener", 10, TimeUnit.SECONDS);

assertNotNull(data);
assertNotNull(data.getThrowable());
~~~

**Warning:** when a listener throws an exception, the container may requeue by default; that causes the same payload to be invoked repeatedly and the test to capture consecutive invocations. When testing error cases, configure an error handler, `defaultRequeueRejected`, and a DLX or **bounded** retry mechanism using a dedicated queue. Do not accidentally create a hot retry loop in your test suite.

For listeners returning `CompletableFuture`/`Mono`, `getResult()` holds the async handle returned from the method, **which does not mean the underlying work has finished**. Tests must await completion or verify business side effects separately, including errors emitted after the method returned.

## 6. Spy and Mockito Answer: Waiting for a Controlled Invocation Count

When `spy = true`, tests can obtain the listener spy:

~~~java
OrderCreatedListener spy =
        harness.getSpy("orderCreatedListener");

verify(spy).handle("order-42");
~~~

When you need to wait for **two invocations**, `spring-rabbit-test` provides `LatchCountDownAndCallRealMethodAnswer`, specifically designed to work with the harness:

~~~java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doAnswer;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.springframework.amqp.rabbit.test.mockito.LatchCountDownAndCallRealMethodAnswer;

OrderCreatedListener spy = harness.getSpy("orderCreatedListener");
LatchCountDownAndCallRealMethodAnswer answer =
        harness.getLatchAnswerFor("orderCreatedListener", 2);

doAnswer(answer).when(spy).handle(anyString());

rabbitTemplate.convertAndSend("tests.order.created", "order-1");
rabbitTemplate.convertAndSend("tests.order.created", "order-2");

assertTrue(answer.await(10), "Did not receive two callbacks");
assertTrue(answer.getExceptions() == null || answer.getExceptions().isEmpty());
~~~

`getLatchAnswerFor` configures an `Answer` that still invokes the real method, counts callbacks, and records exceptions, rather than stubbing out the method and skipping business logic. You can also use `getLambdaAnswerFor(listenerId, callRealMethod, callback)` when you want to alter the method's return value via `InvocationOnMock`.

**Note:** when writing a custom complex `Answer` for the harness, proxy mechanics and delegate calls can behave differently from a plain Mockito spy. When calling the original method, prefer the harness-provided helpers; the documentation also describes extending `ForwardsInvocation` and `harness.getDelegate(id)` to avoid recursive spy calls.

Latch tests only verify that the method was invoked enough times; they **do not verify that the broker ACKed**, that the message left the queue, or that the database committed. Those outcomes need additional assertions at the right testing layer.

## 7. TestRabbitTemplate: Testing Listeners Without RabbitMQ

`TestRabbitTemplate` is another utility in `spring-rabbit-test`. When registered as a bean, it discovers listener containers in the context, retrieves the message listener, and **invokes it directly on the test thread**, without going through a broker.

Characteristics to understand:

- It supports routing **by queue name**. Do not expect it to simulate exchanges, routing keys, headers exchanges, or binding rules.
- It can use `convertAndSend` and some request/reply operations to exercise message adapters/converters and listener methods.
- By default, invocation semantics are not equivalent to a consumer running against a real broker; callbacks usually execute synchronously on the test thread.
- It does not fully simulate publisher confirms/returns, manual ACKs, redelivery, TTL retries, dead-lettering, AMQP transactions, quorum queues, or connection recovery.

### 7.1. Configuring a Brokerless Test

~~~java
import static org.mockito.Mockito.mock;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.test.TestRabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableRabbit
class NoBrokerRabbitConfig {

    @Bean
    ConnectionFactory connectionFactory() {
        return mock(ConnectionFactory.class);
    }

    @Bean
    SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
            ConnectionFactory connectionFactory) {
        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAutoStartup(false); // Do not attempt to connect to RabbitMQ.
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        return factory;
    }

    @Bean
    TestRabbitTemplate testRabbitTemplate(ConnectionFactory connectionFactory) {
        return new TestRabbitTemplate(connectionFactory);
    }

    @Bean
    EchoListener echoListener() {
        return new EchoListener();
    }

    static class EchoListener {
        @RabbitListener(queues = "tests.echo")
        public String reply(String payload) {
            return "echo:" + payload;
        }
    }
}
~~~

Test:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.amqp.rabbit.test.TestRabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(NoBrokerRabbitConfig.class)
class NoBrokerListenerTest {

    @Autowired
    TestRabbitTemplate template;

    @Test
    void shouldReturnReplyWithoutBroker() {
        Object reply = template.convertSendAndReceive(
                "tests.echo", "hello");
        assertEquals("echo:hello", reply);
    }
}
~~~

This example is for **narrow-scoped listener/adapter testing**. With real AMQP request/reply, the message must route to the right queue, the listener container must run, and a reply message must return to the waiting caller; `TestRabbitTemplate` does not simulate that full path.

If you want to verify "a command sent to a direct exchange with routing key `orders.created` reaches queue `orders.q`", switch to a RabbitMQ integration test. A test with `TestRabbitTemplate.convertAndSend("orders.q", ...)` does not prove the binding is declared accurately.

## 8. @RabbitAvailable: Broker-Backed Integration and Queue Lifecycle Management

`@RabbitAvailable` is a JUnit 5 extension condition that checks broker reachability before running integration tests. If no broker is available, tests are **skipped** by default rather than failing with connection refused.

Example:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.amqp.rabbit.junit.RabbitAvailable;

@RabbitAvailable(
        queues = {"tests.integration.in", "tests.integration.dead"},
        purgeAfterEach = true)
class BrokerAvailableTest {
    @Test
    void brokerIsRequiredForThisScenario() {
        // Add real publish/consume steps.
    }
}
~~~

Attributes:

| Attribute | Meaning |
|---|---|
| `queues` | List of queues created/prepared for the test, cleaned up after the test class |
| `purgeAfterEach` | When `true` (default), purges test queues between test methods |
| `management` | When `true`, the condition also requires the RabbitMQ Management plugin |

**Never point `@RabbitAvailable(queues=...)` at a production broker/vhost:** the extension may **purge** the named queues. Use a dedicated test broker or vhost with isolated queue names. Do not grant CI test accounts permission to delete business queues.

### 8.1. Avoiding "Green Builds" Caused by Skipped Tests on CI

During local development, skipping when RabbitMQ is not running can be acceptable. On nightly CI or release pipelines, however, you typically want the build to **fail** if integration tests did not actually run.

Set the environment variable:

~~~bash
RABBITMQ_SERVER_REQUIRED=true
~~~

When this variable is `true`, `@RabbitAvailable` will not silently treat a missing broker as a passing suite; tests fail if the broker is unavailable. CI should clearly separate:

- Unit test step: no broker required, runs on every pull request.
- Integration test step: starts a broker then runs tests, **must pass**.
- Fault test step: may need dedicated infrastructure conditions, but must run on a schedule and alert if skipped.

Test environment variables such as `RABBITMQ_TEST_HOSTNAME`, `RABBITMQ_TEST_PORT`, `RABBITMQ_TEST_USER`, and `RABBITMQ_TEST_PASSWORD` can configure connections. If tests use the Management API, separate admin endpoints/credentials are also needed. Never print secrets into logs.

## 9. Testcontainers: Ephemeral Brokers, Reproducible Environments

If CI supports containers, **RabbitMQ Testcontainers** runs a real broker on dynamically assigned ports. It solves differences in local developer RabbitMQ setups and lowers the risk of tests accidentally pointing to a shared business broker.

Spring Boot example with Testcontainers integration (requires compatible test dependencies, including `spring-boot-testcontainers` and the RabbitMQ Testcontainers module):

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
class OrderRoutingIntegrationTest {

    @Container
    @ServiceConnection
    static RabbitMQContainer rabbitmq =
            new RabbitMQContainer("rabbitmq:4.1-management");

    @Autowired
    RabbitTemplate template;

    @Autowired
    RabbitAdmin admin;

    @Test
    void shouldRouteThroughRealExchangeAndBinding() {
        String suffix = java.util.UUID.randomUUID().toString();
        DirectExchange exchange =
                new DirectExchange("tests.orders.x." + suffix, false, true);
        Queue queue = QueueBuilder.nonDurable(
                "tests.orders.q." + suffix).autoDelete().build();

        admin.declareExchange(exchange);
        admin.declareQueue(queue);
        admin.declareBinding(
                BindingBuilder.bind(queue).to(exchange).with("orders.created"));

        try {
            template.convertAndSend(
                    exchange.getName(), "orders.created", "order-100");
            Object received =
                    template.receiveAndConvert(queue.getName(), 5_000);
            org.junit.jupiter.api.Assertions.assertEquals(
                    "order-100", received);
        } finally {
            admin.deleteQueue(queue.getName());
            admin.deleteExchange(exchange.getName());
        }
    }
}
~~~

This example proves a **real exchange/binding** accepts the message from the producer and the queue can be read back, while cleaning up topology in `finally`. It **does not yet prove that a business listener processed and ACKed** the message; to test that, register the listener in the test context, publish to its queue, and await business state/capture. `@ServiceConnection` wires the broker into Spring Boot tests; image tags and Testcontainers imports must match your build.

If not using `@ServiceConnection`, you can register host/port via `@DynamicPropertySource`:

~~~java
@DynamicPropertySource
static void rabbitProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.rabbitmq.host", rabbitmq::getHost);
    registry.add("spring.rabbitmq.port", rabbitmq::getAmqpPort);
}
~~~

These two snippets illustrate **two ways of supplying connection properties**; in a real project, pick one primary approach to avoid confusing overrides. For TLS, user/secrets, vhosts, or complex cluster topologies, add explicit configuration. `@ServiceConnection` does not alter the semantics of ACKs or publish outcomes.

### 9.1. An Integration Test Should Assert the Whole Journey

When the scenario is `OrderCreated`, complete criteria can include:

~~~mermaid
flowchart TD
    TEST["JUnit test"] --> SEND["RabbitTemplate publish"]
    SEND --> EX["Exchange"]
    EX --> BIND["Routing key + binding"]
    BIND --> Q["Queue"]
    Q --> LISTENER["@RabbitListener"]
    LISTENER --> DB["Database / service fake"]
    DB --> ASSERT["Assert outcome + ACK/DLQ/duplicate"]
~~~

For instance, tests should verify **business effects**, not just `Mockito.verify(listener)`:

~~~java
// Repository/service beans represent application business components.
String eventId = "event-100";
rabbitTemplate.convertAndSend(
        "tests.orders.x", "orders.created", eventId);

// Awaitility can be used if the project adds the corresponding test dependency.
await().atMost(java.time.Duration.ofSeconds(10))
       .untilAsserted(() ->
           assertEquals(1L, orderRepository.countByEventId(eventId)));
~~~

This is a **test body excerpt**; `orderRepository`, queue/binding setup, and `await()` must be provided by the test context/imports. With at-least-once delivery, assert **data mutation counts** or unique business keys, not only callback execution counts.

## 10. Testing Routing, Publisher Confirms, and Returns

A routing test should verify that RabbitMQ understands the topology properly:

1. Declare the direct/topic exchange, durable queue, and binding for the expected routing key.
2. Enable `publisher-confirm-type: correlated` and `publisher-returns: true`; set `mandatory=true` when unroutable messages must be detected.
3. Publish a message with `CorrelationData`, wait for the result, and check that there is no returned message.
4. Assert the consumer/repository received the expected content.
5. Send with an invalid routing key and verify a returned message arrives, **even though the broker may ACK the publish**.

Example configuration (test or application profile):

~~~yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

Example verifying the publish outcome (assuming topology/connection are declared):

~~~java
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.connection.CorrelationData;

CorrelationData correlation =
        new CorrelationData(UUID.randomUUID().toString());

rabbitTemplate.convertAndSend(
        "tests.orders.x", "orders.created", "order-100", correlation);

CorrelationData.Confirm confirm =
        correlation.getFuture().get(10, TimeUnit.SECONDS);

assertTrue(confirm.isAck(), "Broker NACKed publish");
assertNull(correlation.getReturned(), "Message was not routed to a queue");
~~~

**Publisher confirm ACK only confirms the publish side** per broker/queue behavior; it does not prove the listener processed or ACKed the message. Routing tests should include consumer-side assertions. Testing the return path is valuable because missing bindings or wrong routing keys are bugs `TestRabbitTemplate` cannot detect.

## 11. Testing ACK/NACK, Retries, DLX, and Idempotency

A rigorous integration test suite must exercise **success, transient failure, permanent failure, and failures at the ACK boundary**.

| Scenario | Test Setup | Key Assertion |
|---|---|---|
| Listener succeeds | Valid message, responsive database | Business effect commits, message is ACKed and leaves queue |
| Permanent validation error | Payload violates schema or rule | Message moves to DLQ/parking queue, does not requeue infinitely |
| Transient DB error | Fake/service throws first, succeeds next | Retries within limit; business logic writes only once |
| Manual ACK | Listener `ackMode="MANUAL"`, calls `basicAck` after commit | No ACK before commit; redelivery handled safely |
| Channel dies before ACK | Drop connection after commit and before ACK | Broker may redeliver; unique key prevents duplicate effect |
| Publisher hasn't received confirm | Cut network while publish is in flight | Outbox row retained; retried with same `eventId` |
| DLQ has no binding | Intentionally misconfigure test topology | Alert/detect message not reaching parking queue |
| Infinite retry loop | Repeated NACK with requeue | Test detects exceeding attempt/time threshold |
| Duplicate message | Publish the same `eventId` twice | Business effect appears exactly once |
| Competing consumers | Multiple consumers, fast/slow payloads | No ordering assumptions on completion; verify DB consistency |
| Async listener | Returns `CompletableFuture`/`Mono` | ACK after real completion, exceptions not swallowed |
| Batch listener | Collects multiple messages and throws on one item | Understand batch retry/ACK scope and handle idempotently |

### 11.1. Principles for Testing Failures

If a listener fails with `defaultRequeueRejected=true`, the same message may be redelivered immediately. Do not simply let a test wait 10 seconds and assume "nothing appeared in the DLQ". Actively configure a DLX, isolate failure queues, bound retries, and record invocation counts.

Example topology with a parking queue:

~~~java
@Bean
Queue testOrdersQueue() {
    return QueueBuilder.durable("tests.orders.q")
            .deadLetterExchange("tests.orders.dlx")
            .deadLetterRoutingKey("orders.failed")
            .build();
}

@Bean
DirectExchange testOrdersDlx() {
    return new DirectExchange("tests.orders.dlx", true, false);
}

@Bean
Queue testOrdersParkingQueue() {
    return QueueBuilder.durable("tests.orders.parking.q").build();
}

@Bean
Binding parkingBinding(
        @Qualifier("testOrdersParkingQueue") Queue queue,
        @Qualifier("testOrdersDlx") DirectExchange dlx) {
    return BindingBuilder.bind(queue).to(dlx).with("orders.failed");
}
~~~

This example assumes corresponding imports from `org.springframework.amqp.core` and `org.springframework.beans.factory.annotation.Qualifier`; you must also declare the exchange/queue/binding for **routing into the main queue**. After a failure with `requeue=false`, the test should wait for the message in the parking queue and inspect headers/payload, without assuming `x-death` counts every kind of retry.

### 11.2. Using a Database Unique Key to Verify Idempotency

~~~sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

The listener/service records the processed event and the business effect in the **same database transaction**. A test can publish two messages with the same `eventId` and assert the business table grows by only one record. If the service also calls an HTTP API or sends emails, a database unique key **does not automatically protect** external side effects; verify idempotency keys or an outbox for downstream actions.

## 12. Avoiding Flaky Tests in Asynchronous Systems

A test that occasionally fails under heavy CI load is rarely caused by broken business logic. It is often caused by **waiting on the wrong signal**, shared test queues, an unready broker, or leftover listeners from another test still running.

### 12.1. Do Not Use Thread.sleep as a Success Condition

The code below cannot determine whether the consumer actually finished processing:

~~~java
rabbitTemplate.convertAndSend("tests.orders.q", "order-42");
Thread.sleep(500);
assertEquals(1, repository.countOrders());
~~~

On a fast laptop 500 ms might suffice, whereas parallel CI runs will fail. It is far better to wait for **a meaningful condition**:

~~~java
await()
    .atMost(Duration.ofSeconds(10))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> assertEquals(1, repository.countOrders()));
~~~

`await()` from **Awaitility** is available once you add that test dependency. With listener instrumentation, use `harness.getNextInvocationDataFor(...)` or `getLatchAnswerFor(...)` as shown earlier, then verify state after the callback arrives.

### 12.2. Do Not Use Invocation Counts as Proof of "Exactly Once"

RabbitMQ is typically designed for **at-least-once** delivery on reliable flows: a delivery can be redelivered after the consumer commits to the DB if the ACK is lost. A test that only checks `verify(spy, times(1))` during a normal run does not prove the logic avoids duplicate writes during redelivery.

For business effects, assert via **database state** and idempotency constraints; for routing, assert the message arrived in the target queue; for publishers, assert correlated confirms/returns; for ACKs, check unacked/ready queue counts appropriately and test redelivery deliberately.

### 12.3. Isolating Resources Between Tests

Practices:

- Each suite or test class should use its own queue/exchange prefix such as `tests.orders.<suite-id>`, never production names.
- With `@RabbitAvailable`, understand `purgeAfterEach` and when the extension creates/deletes queues.
- When sharing a broker, avoid running parallel tests against the same queue; disable parallel execution for that integration test group if needed.
- When caching the Spring TestContext, ensure old listeners do not consume messages from new tests unexpectedly; consider `@DirtiesContext` when a test mutates bean/container lifecycles.
- After a failed test, clean up test broker topology/DB tables through controlled mechanisms; never purge production queues.
- Never hardcode fixed ports when Testcontainers supplies dynamic ports; pass connection properties via `@ServiceConnection` or `@DynamicPropertySource`.

### 12.4. Distinguishing Test Timeouts from Business Timeouts

A `10 seconds` timeout waiting for a callback is only the **test's waiting limit**. It does not change:

- RabbitMQ heartbeats or connection timeouts.
- `RabbitTemplate` reply wait timeouts.
- Listener retry intervals/`backOff`.
- Retry queue TTLs or dead-letter behavior.
- Application `CompletableFuture`/`Mono` execution durations.

Set test timeouts higher than needed for valid scenarios, yet short enough to fail fast. Never inflate timeouts indefinitely to mask a retry loop or deadlock.

## 13. Capstone Exercise: Choosing the Right Testing Level

Suppose the business requirement is:

> "When an `OrderCreated` event is published to `orders.events.x` with routing key `orders.created`, the invoice service creates an invoice once. If the payload is invalid, the message goes to a parking queue. If the connection drops after the DB commit, redelivery must not create a second invoice."

Split the tests as follows:

| Test Case | Recommended Tool | Core Assertion |
|---|---|---|
| Validate empty `orderId` | Mockito/JUnit unit test | Throws expected exception and never touches the database |
| Convert String/JSON payload into listener parameter | `TestRabbitTemplate` if no broker needed | Listener receives expected type/value |
| Listener invoked twice, last invocation throws | `@RabbitListenerTest(capture=true)` | `InvocationData` contains arguments, result/throwable |
| Exchange/binding routes successfully | `@SpringRabbitTest` + broker or `@SpringBootTest` + Testcontainers | Message reaches target queue, consumer processes it |
| Wrong routing key | Real broker + correlated confirms/returns | Publisher return received, not marked successful |
| Invalid message goes to parking | Real broker, isolated DLX/test queues | Message quarantined, no infinite loop |
| Consumer dies before ACK | Real broker + fault injection | Redelivery occurs and DB remains idempotent |
| Upgrading Spring AMQP or RabbitMQ version | Integration/fault suite in pipeline | No regressions in converters, ACK/NACK, retries, recovery |

### Practical Implementation Order

1. Write unit tests for the event-processing service, with mocked DB or dedicated transaction tests.
2. Write `TestRabbitTemplate` tests for listener adapters/converters if fast feedback is needed.
3. Enable `@RabbitListenerTest(spy=true, capture=true)` in the test context to observe arguments, exceptions, and async callbacks.
4. Use real RabbitMQ via `@RabbitAvailable` or Testcontainers to test routing, confirms, queue arguments, retries, and DLQs.
5. Add crash/reconnect scenarios to verify duplicate handling and recovery.
6. Run the same suite whenever dependencies, queue types, retry policies, or listener concurrency change.

## 14. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "`spring-rabbit-test` is an embedded RabbitMQ broker" | It is a **test support library**, not a real broker |
| "`@SpringRabbitTest` is enough for end-to-end tests" | It only registers infrastructure beans; real send/receive still needs a broker |
| "Projects with `@SpringBootTest` must also add `@SpringRabbitTest`" | Spring Boot already has AMQP auto-configuration; avoid duplicate bean creation |
| "`@RabbitListenerTest` needs a broker to spy" | The harness instruments listeners in the context; a broker is only needed when testing real deliveries |
| "Spies always work on listeners without an id" | The harness requires `@RabbitListener(id=...)` to identify them |
| "Final listener methods can still be spied/captured" | `final` methods cannot be spied/advised by this mechanism |
| "Successful capture means the ACK reached the broker" | Invocation is recorded when the method runs; ACKs are handled separately by the container/broker |
| "`TestRabbitTemplate` simulates exchange bindings" | It routes directly by **queue name**, bypassing real broker routing |
| "Sending a message and verifying immediately is fine" | Consumers are async; use wait/capture/latch with a timeout |
| "`@RabbitAvailable` fails the build if no broker is found" | It skips by default; CI can set `RABBITMQ_SERVER_REQUIRED=true` to fail |
| "`@RabbitAvailable` is safe against a production broker" | The extension can declare/purge/delete test queues; isolate environments |
| "Testing only the happy path proves exactly-once" | You must test duplicates after DB commit with unrecorded ACKs |
| "Increasing sleep time fixes flaky tests" | Wait on business conditions, isolate queues, and control lifecycles |

## 15. Checklist Before Accepting a RabbitMQ Test Suite

1. **Right versions:** `spring-rabbit-test` matches `spring-rabbit` and the Spring Boot BOM.
2. **Right test types:** unit, brokerless listener, spy/capture, or integration/fault tests.
3. **Test context:** do not stack `@SpringRabbitTest` onto unnecessary Boot auto-configuration.
4. **Listener instrumentation:** has an `id`, is not `final`, and enables `spy/capture` intentionally.
5. **Test synchronization:** uses invocation capture, latches, or conditional awaits; never just `sleep`.
6. **Broker environment:** dedicated vhost/container, never touching business queues.
7. **CI actually runs:** missing brokers must never silently turn green in pipelines requiring integration tests.
8. **Routing:** tests real exchanges/queues/bindings, including invalid routing keys and publisher returns.
9. **Delivery:** tests ACK/NACK, bounded retries, DLX, and parking queues.
10. **Failures:** tests connection loss, redelivery, ambiguous publish outcomes, and stable event IDs.
11. **Idempotency:** asserts business effects via state/unique constraints, not just listener call counts.
12. **Cleanup:** queues, containers, test databases, and listener lifecycles are cleanly managed.

### Official Documentation for Version Reference

- [Spring AMQP — Testing Support](https://docs.spring.io/spring-amqp/reference/testing.html): `spring-rabbit-test`, `@SpringRabbitTest`, `@RabbitListenerTest`, `TestRabbitTemplate`, and JUnit conditions.
- [Spring AMQP Javadoc — SpringRabbitTest](https://docs.spring.io/spring-amqp/docs/current/api/org/springframework/amqp/rabbit/test/context/SpringRabbitTest.html): infrastructure beans and `containerType`.
- [Spring AMQP Javadoc — RabbitListenerTest](https://docs.spring.io/spring-amqp/docs/current/api/org/springframework/amqp/rabbit/test/RabbitListenerTest.html): `spy` and `capture`.
- [Spring AMQP Javadoc — RabbitListenerTestHarness](https://docs.spring.io/spring-amqp/docs/current/api/org/springframework/amqp/rabbit/test/RabbitListenerTestHarness.html): `getSpy`, `getNextInvocationDataFor`, and Mockito answers.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): running infrastructure containers and configuring connections in tests.

**Conclusion:** `spring-rabbit-test` helps test **SPRING_AMQP** applications at multiple layers, with each tool serving a clear scope: use **`@SpringRabbitTest`** for lightweight RabbitMQ infrastructure in Spring TestContext; use **`@RabbitListenerTest` + `RabbitListenerTestHarness`** to spy/capture listeners; use **`TestRabbitTemplate`** to test adapters without a broker; and use **real RabbitMQ** whenever you must prove routing, confirms, ACK/NACK, retries, dead-lettering, and connection recovery. Combining timeout-bounded conditional waits, isolated test resources, and idempotency checks yields a test suite that is low-flake and faithfully reflects asynchronous message processing.
