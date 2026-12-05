# RabbitMQContainer, Testcontainers, and Connection Configuration for Spring Boot

When building asynchronous applications with **Spring AMQP**, unit tests for services or converters cannot prove that `RabbitTemplate` published to the right exchange/routing key, that the broker routed to a queue, that `@RabbitListener` received the message, or that ACK/NACK, retry, and dead-lettering work properly. Those require **real RabbitMQ**.

**Testcontainers** lets you spin up RabbitMQ inside a Docker container, run it alongside JUnit, and clean up automatically afterward. Specifically, **`RabbitMQContainer`** exposes the actual host, mapped port, and credentials, while Spring Boot can wire automatically via **`@ServiceConnection`** or **`@DynamicPropertySource`**. Consequently, developer laptops and CI runners never have to assume RabbitMQ is listening on `localhost:5672`.

This lesson belongs to the **Testing** chapter of the **SPRING_AMQP** module. We practice testing from publisher to consumer, exchange–queue–binding, the ACK path, message errors, and DLQ, and discuss isolation, lifecycle, CI environments, and Spring Boot/Testcontainers version differences.

> **Primary example scope:** Java 17+, **Spring Boot 3.5.x**, **Testcontainers 1.21.x**, and RabbitMQ AMQP **0-9-1**, using `spring-boot-starter-amqp`. A dedicated section near the end explains how to migrate to **Spring Boot 4.2 + Testcontainers 2.0.x**, where artifact names and Java packages changed. The code snippets are ready to drop into a properly configured project; they are not test outputs executed within this lesson.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish unit tests, mock-based listener tests, real-broker integration tests, and multi-service end-to-end tests.
2. Start `RabbitMQContainer` using Testcontainers + JUnit Jupiter.
3. Use `getHost()`, `getAmqpPort()`, `getAmqpUrl()`, credentials, and dynamic port mapping properly.
4. Connect Spring Boot to a RabbitMQ container using **`@ServiceConnection`** (Spring Boot 3.1+) or **`@DynamicPropertySource`**.
5. Write an integration test sending a message via `RabbitTemplate`, receiving it with `@RabbitListener`, and awaiting async outcomes with Awaitility.
6. Test exchange–queue–binding topology, error paths to DLQ, retries, and idempotency without creating flaky tests.
7. Manage lifecycle, isolation, ApplicationContext caching, and Docker/CI concerns.
8. Identify Testcontainers **1.x → 2.x** and Spring Boot **3.x → 4.2** differences to avoid wrong imports/artifacts.

## 2. Why Do Tests Need Real RabbitMQ?

Suppose a producer sends an order event:

```text
HTTP/API
   -> OrderService
   -> RabbitTemplate.convertAndSend(exchange, routingKey, payload)
   -> RabbitMQ exchange
   -> binding
   -> orders.work.q
   -> @RabbitListener
   -> database/side effect
   -> ACK, or reject/DLQ on failure
```

A unit test can mock `RabbitTemplate` and verify `convertAndSend(...)` was called. However, it **does not** prove:

- That exchanges, queues, and bindings have the exact names and types.
- That the routing key delivers the message to the expected queue.
- That JSON/content-type is decoded accurately by the listener's converter.
- That the broker enforces prefetch, registers consumers, and handles ACK/redelivery as expected.
- That the queue has a compatible dead-letter exchange and routing key configured.
- That the consumer recovers when connections drop or messages are redelivered.

Testcontainers runs a real broker so those boundaries can be tested directly.

```mermaid
flowchart LR
    subgraph JVM["JUnit + Spring Boot Test JVM"]
        TEST["JUnit test"] --> TEMPLATE["RabbitTemplate"]
        LIST["@RabbitListener"] --> SVC["Business service / test projection"]
    end
    subgraph DOCKER["Docker — Testcontainers"]
        R["RabbitMQContainer<br/>AMQP port 5672"]
        X["Exchange"] --> Q["Queue"]
        Q --> DLX["Dead-letter queue on reject"]
    end
    TEMPLATE --> R
    R --> X
    Q --> LIST
```

**No Docker Compose is needed** if you only need a single RabbitMQ broker. Testcontainers creates and starts the container, waits for readiness per module strategy, exposes mapped ports, and cleans up resources. A **compatible running container runtime** is required (Docker Desktop, Docker Engine, or a supported Testcontainers environment).

## 3. Pick the Right Versions Before Copying Code

The two changes most likely to cause compile errors are **Testcontainers artifact names** and **the Spring Boot AMQP starter**.

| Library Stack | Testcontainers RabbitMQ Module | Java Import | Boot AMQP 0-9-1 Starter |
| --- | --- | --- | --- |
| **Spring Boot 3.5.x + Testcontainers 1.21.x** | `org.testcontainers:rabbitmq` | `org.testcontainers.containers.RabbitMQContainer` | `org.springframework.boot:spring-boot-starter-amqp` |
| **Spring Boot 4.2.x + Testcontainers 2.0.x** | `org.testcontainers:testcontainers-rabbitmq` | `org.testcontainers.rabbitmq.RabbitMQContainer` | `org.springframework.boot:spring-boot-starter-rabbitmq` |

The JUnit Jupiter module also changed from `org.testcontainers:junit-jupiter` (1.x) to `org.testcontainers:testcontainers-junit-jupiter` (2.x).

**Do not mix 1.x code imports with 2.x dependencies by casting or adding ad-hoc dependencies.** When upgrading to Boot 4.2, `spring-boot-starter-amqp` now targets **generic AMQP 1.0**, not RabbitMQ AMQP 0-9-1 as in Boot 3.x. The `spring.rabbitmq.*` properties continue to serve the RabbitMQ 0-9-1 stack.

### Choosing a RabbitMQ Image

The examples use:

```text
rabbitmq:4.1-management
```

The `-management` tag includes the RabbitMQ Management UI/API alongside AMQP. Pin an explicit versioned tag instead of `rabbitmq:latest`: unexpected image updates cause inconsistent test runs. For strictly reproducible pipelines, consider pinning the image digest with scheduled security updates.

**Note:** RabbitMQ broker 4.1 and Testcontainers 1.21 are **two independent version numbers**. `1.21` is neither the RabbitMQ version nor the AMQP protocol version.

## 4. Gradle Dependencies for Spring Boot 3.5

In a Gradle project with Spring Boot dependency management or BOM enabled:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-testcontainers")

    testImplementation("org.testcontainers:rabbitmq")
    testImplementation("org.testcontainers:junit-jupiter")

    // Use for explicit asynchronous polling/assertions.
    testImplementation("org.awaitility:awaitility")
}

tasks.named("test") {
    useJUnitPlatform()
}
```

Testcontainers 1.21.x versions are managed by the Spring Boot 3.5.x BOM. Avoid hardcoding individual module versions when using the proper BOM. `spring-boot-testcontainers` provides **`ServiceConnection`** integration; `org.testcontainers:junit-jupiter` provides `@Testcontainers` and `@Container`.

For Maven, add the corresponding `test`-scoped dependencies and ensure compatible JUnit Platform/Surefire versions.

### External Project Requirements

1. A container runtime is running and Testcontainers can reach the Docker API.
2. The test runner has permission to create temporary containers, networks, and volumes.
3. The machine can pull the RabbitMQ image (or a configured registry mirror is available).
4. The test runner has sufficient RAM/CPU to boot the broker; the first image pull is slower than subsequent runs.
5. Never use production broker endpoints or credentials as fallback defaults in integration tests.

## 5. What Does RabbitMQContainer Actually Provide?

With Testcontainers 1.x:

```java
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.utility.DockerImageName;

RabbitMQContainer rabbit = new RabbitMQContainer(
        DockerImageName.parse("rabbitmq:4.1-management"))
    .withAdminUser("it_user")
    .withAdminPassword("it_password");
```

The snippet above only **constructs the Java object**. The container does not start until `rabbit.start()` is called or its lifecycle is managed by JUnit/Spring.

Once started, these methods expose the real connection endpoints:

| API | Illustrative Output | Purpose |
| --- | --- | --- |
| `rabbit.getHost()` | `localhost` or runtime hostname | Host reachable from the **test process**. |
| `rabbit.getAmqpPort()` | `32789` | Host port mapped to **port 5672 inside the container**. |
| `rabbit.getAmqpUrl()` | `amqp://localhost:32789` | AMQP URI constructed by the module, **without username/password**. |
| `rabbit.getAdminUsername()` | `it_user` | Configured connection username. |
| `rabbit.getAdminPassword()` | `it_password` | Test password. |
| `rabbit.getHttpUrl()` | `http://localhost:32790` | Management HTTP URL, helpful with `-management` images. |
| `rabbit.isRunning()` | `true` | Container process is running; does not prove all messages were processed. |
| `rabbit.getLogs()` | Broker logs | Diagnosing startup, ports, plugins, and broker errors. |

These port values are **purely illustrative**. Testcontainers assigns dynamic mapped ports so multiple tests/CI jobs can run RabbitMQ without colliding on host port 5672. **Never hardcode 5672 on the host**: `5672` is the AMQP port **inside** the container.

### Network Addressing Model

```text
JUnit/Spring Boot process (host)
    host = rabbit.getHost()
    port = rabbit.getAmqpPort()   // e.g. 32789
          |
          | Docker port mapping
          v
RabbitMQ container
    internal AMQP port = 5672
    internal HTTP management port = 15672
```

When running against remote Docker or Testcontainers Cloud, `getHost()` may **not be `localhost`**. Always read it from the API rather than hardcoding `127.0.0.1`. If *another container* talks to RabbitMQ on the same Docker network, it must use the network alias and internal port—**not** the host-mapped port used by the host test process.

## 6. Recommended Approach: @ServiceConnection (Spring Boot 3.1+)

Spring Boot integrates with Testcontainers via **`@ServiceConnection`**. When Spring detects a `RabbitMQContainer`, Boot creates a matching `RabbitConnectionDetails` bean and passes the host, mapped port, and credentials to RabbitMQ auto-configuration.

This is the cleanest path when tests use **Spring Boot** and a supported container.

### 6.1 Minimal Test Class

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@Testcontainers
class RabbitConnectionIntegrationTest {

    @Container
    @ServiceConnection
    static final RabbitMQContainer rabbit =
            new RabbitMQContainer(
                DockerImageName.parse("rabbitmq:4.1-management"))
                .withAdminUser("it_user")
                .withAdminPassword("it_password");

    @Test
    void rabbitContainerIsAvailable() {
        assertThat(rabbit.isRunning()).isTrue();
        assertThat(rabbit.getAmqpPort()).isPositive();
    }
}
```

In this test:

- `@Testcontainers` enables the JUnit 5 extension.
- `@Container` on a **static** field shares one container across the test class and stops it after the class finishes.
- `@ServiceConnection` registers `RabbitConnectionDetails` for Boot to configure the connection factory.
- `@SpringBootTest` boots the application context and real Spring AMQP beans.
- No need to hardcode `spring.rabbitmq.host` or `spring.rabbitmq.port` in `application-test.yml`.

**Limitation of the initial assertion:** `rabbit.isRunning()` only proves the container process is up, not that Spring actually connected to the broker or that listeners receive messages. A real integration test must verify **send–route–receive behavior** as shown in the upcoming sections.

### 6.2 Configuration Precedence

When Spring Boot receives `RabbitConnectionDetails` from `@ServiceConnection`, those connection details take precedence over standard connection properties. For example, if a test profile contains:

```yaml
spring:
  rabbitmq:
    host: rabbitmq.internal.example
    port: 5672
```

while `@ServiceConnection` is active, Spring Boot uses the **container's host/port/credentials** instead of those YAML properties. This cleanly isolates tests from external infrastructure; however, if you manually construct a custom `ConnectionFactory` bypassing Boot auto-configuration, that custom bean may not consume `RabbitConnectionDetails`.

### 6.3 When Is @ServiceConnection Not Enough?

- The application builds its own `CachingConnectionFactory` without using Spring Boot's `RabbitConnectionDetails`.
- The container uses a custom image/module whose service type Boot cannot auto-detect.
- You need custom properties, credentials, or non-standard vhosts beyond what service connection configures.
- The test needs a different client protocol from AMQP 0-9-1, such as Streams or AMQP 1.0: connection details must match that protocol.

In such cases, use `@DynamicPropertySource` or explicit connection beans with clear lifecycles.

## 7. Flexible Approach: @DynamicPropertySource

Spring Framework's `@DynamicPropertySource` lets tests add **runtime-evaluated properties** to the Spring `Environment` before connection beans are created.

Instead of `@ServiceConnection`, expose host, port, username, and password explicitly:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@Testcontainers
class RabbitDynamicPropertiesIntegrationTest {

    @Container
    static final RabbitMQContainer rabbit =
        new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:4.1-management"))
            .withAdminUser("it_user")
            .withAdminPassword("it_password");

    @DynamicPropertySource
    static void rabbitProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", rabbit::getHost);
        registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
        registry.add("spring.rabbitmq.username", rabbit::getAdminUsername);
        registry.add("spring.rabbitmq.password", rabbit::getAdminPassword);
    }

    @Test
    void brokerPortIsMapped() {
        assertThat(rabbit.getAmqpPort()).isPositive();
    }
}
```

**Syntax note:** the `@DynamicPropertySource` method must be **static**. Each `registry.add(...)` accepts a *Supplier*, so pass method references like `rabbit::getHost` instead of eagerly evaluating values before the container starts.

If the application configures `spring.rabbitmq.addresses`, that can override `host/port` because Spring RabbitMQ auto-config has specific precedence rules for `addresses`. In that case, override `addresses` directly in the test, for example:

```java
registry.add("spring.rabbitmq.addresses", rabbit::getAmqpUrl);
registry.add("spring.rabbitmq.username", rabbit::getAdminUsername);
registry.add("spring.rabbitmq.password", rabbit::getAdminPassword);
```

`getAmqpUrl()` **does not include credentials**, so still pass username/password unless relying on matching defaults. Avoid combining `@ServiceConnection` and `@DynamicPropertySource` on the **same connection** unnecessarily: differing precedence makes it confusing which settings actually win.

### Choosing the Configuration Mechanism

| Criterion | `@ServiceConnection` | `@DynamicPropertySource` |
| --- | --- | --- |
| Minimum Spring Boot | **3.1+**. | Works wherever Spring Framework supports `DynamicPropertySource`, including Boot prior to 3.1. |
| Extra test dependency | `spring-boot-testcontainers`. | Does not require `spring-boot-testcontainers`; still requires Testcontainers. |
| Config boilerplate | Very concise; container recognized by Boot. | Explicitly registers host, mapped port, credentials/vhost. |
| AMQP 0-9-1 wiring | Boot generates `RabbitConnectionDetails`. | Boot reads `spring.rabbitmq.*` from `Environment`. |
| Best fit | Boot auto-configured apps and supported containers. | Custom broker settings, older Boot, multiple connection factories. |
| Primary risk | Custom `ConnectionFactory` might ignore connection details. | Typoing property names, using `5672` instead of mapped port, forgetting credentials. |

## 8. End-to-End Walkthrough: publish → exchange → queue → @RabbitListener

To prove the real flow in an integration test, let us build a minimal sample application.

### 8.1 Topology Used in the Test

Declare a direct exchange, work queue, dead-letter exchange, and DLQ. Use `it.orders` prefixes to keep them distinct from production names:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TestOrderTopology {
    public static final String WORK_EXCHANGE = "it.orders.events.x";
    public static final String WORK_QUEUE = "it.orders.work.q";
    public static final String WORK_KEY = "it.order.created";
    public static final String DEAD_EXCHANGE = "it.orders.dead.x";
    public static final String DEAD_QUEUE = "it.orders.dead.q";
    public static final String DEAD_KEY = "it.order.failed";

    @Bean
    DirectExchange workExchange() {
        return new DirectExchange(WORK_EXCHANGE);
    }

    @Bean
    DirectExchange deadExchange() {
        return new DirectExchange(DEAD_EXCHANGE);
    }

    @Bean
    Queue workQueue() {
        return QueueBuilder.durable(WORK_QUEUE)
                .deadLetterExchange(DEAD_EXCHANGE)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
    }

    @Bean
    Queue deadQueue() {
        return QueueBuilder.durable(DEAD_QUEUE).build();
    }

    @Bean
    Binding workBinding(
            @Qualifier("workQueue") Queue queue,
            @Qualifier("workExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with(WORK_KEY);
    }

    @Bean
    Binding deadBinding(
            @Qualifier("deadQueue") Queue queue,
            @Qualifier("deadExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with(DEAD_KEY);
    }
}
```

With `spring-boot-starter-amqp` and default auto-configuration, `RabbitAdmin` declares these `@Bean` queues/exchanges/bindings once the broker connection is established. These beans must be within component scan or `@Import`ed into the Spring context started by the test.

**Do not** call Testcontainers' `withQueue(...)` or `withExchange(...)` if Spring already declares the topology. Avoid declaring the same queue twice with differing arguments, as the broker will throw `PRECONDITION_FAILED`.

### 8.2 Thread-Safe Test Projection Under Multiple Consumers

To observe listener execution, use a synchronized in-memory bean. In this test it acts as a **test probe**, not a production business store:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.stereotype.Component;

@Component
public class OrderTestProjection {
    private final ConcurrentMap<String, AtomicInteger> counts =
            new ConcurrentHashMap<>();

    public void record(String eventId) {
        counts.computeIfAbsent(eventId, k -> new AtomicInteger())
              .incrementAndGet();
    }

    public int processedCount(String eventId) {
        AtomicInteger counter = counts.get(eventId);
        return counter == null ? 0 : counter.get();
    }
}
```

Use `ConcurrentHashMap` and `AtomicInteger` because the listener runs on container threads while assertions run on the JUnit thread. A plain `HashMap` is unsafe for concurrent reads and writes.

### 8.3 Listener Handling Both Success and Malformed Data Flows

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderTestListener {
    private final OrderTestProjection projection;

    public OrderTestListener(OrderTestProjection projection) {
        this.projection = projection;
    }

    @RabbitListener(
        id = "it-orders-listener",
        queues = TestOrderTopology.WORK_QUEUE)
    public void receive(String eventId) {
        if (eventId.startsWith("poison:")) {
            // Use this simulated failure branch only for this lesson/test.
            throw new AmqpRejectAndDontRequeueException(
                "Invalid test payload");
        }
        projection.record(eventId);
    }
}
```

When the payload starts with `poison:`, the exception tells the container to reject **without requeue**. With the configured DLX/DLQ, the broker routes the message to `it.orders.dead.q`. For normal messages, the listener returns cleanly so the container sends an `AUTO` ACK.

`record(...)` **does not** run inside a database transaction. This test verifies **routing, conversion, listener invocation, and DLX**; do not treat it as proof of durable business transactions or effectively-once semantics.

### 8.4 Integration Test Actually Sending and Receiving Messages

Assume the project has `@SpringBootApplication OrdersApplication` and the three classes above under its component-scan package.

```java
import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

@SpringBootTest(classes = OrdersApplication.class)
@Testcontainers
class OrdersRabbitIntegrationTest {

    @Container
    @ServiceConnection
    static final RabbitMQContainer rabbit =
        new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:4.1-management"))
            .withAdminUser("it_user")
            .withAdminPassword("it_password");

    @Autowired
    RabbitTemplate rabbitTemplate;

    @Autowired
    OrderTestProjection projection;

    @Test
    void routedMessageReachesListener() {
        String eventId = "order:" + UUID.randomUUID();

        rabbitTemplate.convertAndSend(
            TestOrderTopology.WORK_EXCHANGE,
            TestOrderTopology.WORK_KEY,
            eventId
        );

        await().atMost(Duration.ofSeconds(10))
               .untilAsserted(() ->
                   assertThat(projection.processedCount(eventId))
                       .isEqualTo(1));
    }
}
```

**Why use a UUID in the test?** Each test gets a distinct event ID. When Spring caches the `ApplicationContext` or multiple tests use the same queue, leftovers from an earlier test will not falsely satisfy a later test's assertion. However, if two tests share a listener and queue concurrently, messages can be stolen by a **competing consumer** in another test; isolation practices address that.

**Why not `Thread.sleep(2000)` then assert?** Listeners execute asynchronously; processing and startup speed depend on CI resources. Awaitility polls the condition until the timeout, returning immediately once the condition holds. The 10-second timeout is simply a test budget, not a system SLA guarantee.

**What this test actually proves:** Spring opens a connection to the broker container, `RabbitTemplate` sends to the exchange, the binding routes into the queue, and the listener receives a String payload and updates the test projection. It does not prove ACKs reached the broker across every failure window, does not prove events are processed once in production, and does not cover publisher confirms.

## 9. Testing Dead-Lettering in a Controlled Way

Add a test to `OrdersRabbitIntegrationTest` from section 8.4:

```java
@Test
void invalidMessageGoesToDeadLetterQueue() {
    String payload = "poison:" + UUID.randomUUID();

    rabbitTemplate.convertAndSend(
        TestOrderTopology.WORK_EXCHANGE,
        TestOrderTopology.WORK_KEY,
        payload
    );

    await().atMost(Duration.ofSeconds(10))
           .untilAsserted(() -> {
               Object dead = rabbitTemplate.receiveAndConvert(
                   TestOrderTopology.DEAD_QUEUE, 300);
               assertThat(dead).isEqualTo(payload);
           });
}
```

This test relies on:

1. The work queue having valid `x-dead-letter-exchange` and `x-dead-letter-routing-key` arguments.
2. The listener receiving the poison payload and throwing `AmqpRejectAndDontRequeueException`.
3. The container rejecting without requeue, causing RabbitMQ to apply dead-letter routing.
4. The test using `RabbitTemplate` to **pull** the message from the DLQ for verification.

**Important warning about reading the DLQ in assertions:** `receiveAndConvert` consumes and ACKs whichever message it pulls. Therefore, use it only on a **test-dedicated DLQ** with no competing DLQ consumers. If multiple poison-message tests run concurrently, correlate by event ID instead of assuming the first message pulled belongs to the current test.

Also note that broker DLX routing and `x-death` metadata are verified **against the actual `Message`**. If you want to assert `x-death`, retrieve `org.springframework.amqp.core.Message` via `rabbitTemplate.receive(queue, timeout)` and inspect `MessageProperties.getXDeathHeader()` per your Spring AMQP version; do not convert straight to `String` via `receiveAndConvert` when checking headers.

### If Testing Retries Before DLQ

A solid retry scenario must clarify **where retries happen**:

| Retry Layer | Behavior | What to Test |
| --- | --- | --- |
| Spring Retry advice inside listener | Retries within the same listener invocation before rejecting. | Attempt count, backoff, final exception, timing of DLQ arrival. |
| Broker redelivery via requeue | Message returns to the queue and can be redelivered. | Prevent infinite requeue on permanent errors; verify redelivery. |
| TTL + dead-letter retry queue | Routes message through a delay queue and back. | TTL, routing, attempt count, `x-death`, and stop condition. |
| Republish-message recoverer | Application publishes the failed message to an error exchange. | Matching publish confirm/ACK; not identical to broker DLX. |

Never write a test that just waits "roughly 2 seconds" and assumes retries worked. Use latches, spies, counters, or persisted attempt rows to verify attempt counts; use Awaitility for the **final state** with a timeout comfortably exceeding the controlled backoff budget.

## 10. Putting RabbitMQContainer in the Spring Context Lifecycle

Using static `@Container` in JUnit is straightforward. However, there is a practical gotcha:

- Spring TestContext can **cache the `ApplicationContext`** across multiple test classes.
- With the JUnit Jupiter extension, a static container is **stopped after its test class finishes**.
- If Spring reuses that cached context in another test class, its `ConnectionFactory` or listeners still point to a stopped container.

Spring Boot documentation recommends another pattern when you want the container to live for the exact lifetime of the Spring context: declare the **container as a Spring bean inside `@TestConfiguration`**.

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.utility.DockerImageName;

@TestConfiguration(proxyBeanMethods = false)
public class RabbitTestContainersConfig {

    @Bean
    @ServiceConnection
    RabbitMQContainer rabbitMQContainer() {
        return new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:4.1-management"))
            .withAdminUser("it_user")
            .withAdminPassword("it_password");
    }
}
```

Usage in a test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;

@SpringBootTest(classes = OrdersApplication.class)
@Import(RabbitTestContainersConfig.class)
class OrdersRabbitWithSpringManagedContainerTest {

    @Test
    void loadsContextAndContainer() {
        // Broker container is managed by Spring alongside ApplicationContext.
    }
}
```

With this pattern, **no `@Testcontainers`/`@Container` field annotation is needed** because Spring manages the container bean; it starts the container before dependent application beans and stops it after those beans are destroyed. This fits integration suites that leverage context caching well.

**Never combine a static `@Container` with another `@Bean RabbitMQContainer` unless you intentionally want two separate brokers started.** Choose one clear ownership/lifecycle model and share it consistently.

## 11. Spring Boot 4.2 and Testcontainers 2.x: How to Migrate

When upgrading a project from Boot 3.5 to **Boot 4.2**, both the AMQP 0-9-1 starter and Testcontainers modules change names. With the new BOM:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-rabbitmq")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-testcontainers")

    testImplementation("org.testcontainers:testcontainers-rabbitmq")
    testImplementation("org.testcontainers:testcontainers-junit-jupiter")
    testImplementation("org.awaitility:awaitility")
}
```

Testcontainers 2.0.5 (for example, the line managed by Boot 4.2) moves the class to a new package:

```java
import org.testcontainers.rabbitmq.RabbitMQContainer;
import org.testcontainers.utility.DockerImageName;

RabbitMQContainer rabbit =
    new RabbitMQContainer(
        DockerImageName.parse("rabbitmq:4.1-management"));
```

The `@ServiceConnection` annotation remains:

```java
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
```

In Spring Boot 4.2, AMQP 0-9-1 connection details are still auto-detected from `RabbitMQContainer` and wired into the RabbitMQ starter. Always check the exact BOM/versions in your build because **Testcontainers 2.x** relocated packages across many other modules as well.

### Concrete Migration Table

| Item | Boot 3.5 / Testcontainers 1.21 | Boot 4.2 / Testcontainers 2.0 |
| --- | --- | --- |
| AMQP 0-9-1 dependency | `spring-boot-starter-amqp` | **`spring-boot-starter-rabbitmq`** |
| RabbitMQ Testcontainers artifact | `org.testcontainers:rabbitmq` | **`org.testcontainers:testcontainers-rabbitmq`** |
| JUnit Testcontainers artifact | `org.testcontainers:junit-jupiter` | **`org.testcontainers:testcontainers-junit-jupiter`** |
| Java import | `org.testcontainers.containers.RabbitMQContainer` | **`org.testcontainers.rabbitmq.RabbitMQContainer`** |
| Service connection annotation | `org.springframework.boot.testcontainers.service.connection.ServiceConnection` | Same annotation package. |
| AMQP 0-9-1 properties | `spring.rabbitmq.*` | Still **`spring.rabbitmq.*`**. |
| `@DynamicPropertySource` | Supported. | Supported. |

In Boot 4.2, `spring-boot-starter-amqp` serves generic AMQP 1.0, while `spring-boot-starter-amqp-rabbitmq` serves RabbitMQ-specific AMQP 1.0. If your tests use `RabbitTemplate` and `@RabbitListener` over AMQP 0-9-1, pick the **RabbitMQ 0-9-1 starter** rather than accidentally switching protocols.

### Note If Testing RabbitMQ Streams

`RabbitMQContainer` can support Streams testing, but **AMQP 0-9-1 `@ServiceConnection` does not automatically configure the Streams protocol**. Recent Spring Boot releases require opting into `RabbitStreamConnectionDetails` for stream service connections, and the container must expose port **5552** (or 5551 with TLS). This lesson only tests AMQP 0-9-1; never pass `getAmqpPort()` (5672) as a Streams port.

## 12. Data Management and Test Isolation

A stable test suite controls **who reads from the queue**, **leftover messages**, **bean state**, and **parallelism**.

### 12.1 Test Isolation by Scope

| Strategy | Advantages | Trade-offs |
| --- | --- | --- |
| **One `RabbitMQContainer` per test class** | Fresh broker; data/topology isolated from other test classes. | Slower startup; must prevent cached contexts pointing to stopped brokers. |
| **Spring-managed container bean per context** | Lifecycle matches Spring context; safely shares context across test classes. | Queue data persists across tests sharing that context; must isolate test state. |
| **Dedicated queue per test class/suite** | Avoids competing consumers across suites. | Must provision/clean up topology and manage naming. |
| **Random event ID per test** | Assertions aren't fooled by old events. | Does not stop two different consumers from competing on the same queue. |
| **Purge queue before test** | Simple cleanup of stale messages when idle. | Unsafe if listeners are active, unacked deliveries exist, or tests run in parallel. |
| **Using `@DirtiesContext`** | Forces a fresh context when truly required. | Expensive startup; can mask isolation flaws in test design. |

### 12.2 Never Purge a Queue While Listeners Are Active

Calling `RabbitAdmin.purgeQueue(...)` in `@BeforeEach` while a listener from the previous test still holds unacked messages may fail to clear those deliveries. Once the listener finishes or redelivers them, they can leak into the current test.

Prefer:

1. Dedicated queues per test class/suite, isolated from other service consumers.
2. Unique event IDs, asserting outputs tied to each ID.
3. Purging only when guaranteed no consumers or in-flight messages exist.
4. When proving a queue is empty, checking ready/unacked counts over a sufficient window instead of relying on a single asynchronous poll.
5. Running tests that share mutable queues/state sequentially, or giving each test independent resources.

### 12.3 Never Use Fixed Sleeps for Synchronization

Avoid:

```java
rabbitTemplate.convertAndSend(exchange, key, eventId);
Thread.sleep(1000);
assertThat(projection.processedCount(eventId)).isEqualTo(1);
```

On fast machines it wastes time; on busy CI 1 second is too short. Use Awaitility, `CountDownLatch`, database polling, or queue-state checks with explicit timeouts. Timeouts should reflect test environment load/SLAs without turning into infinite waits.

### 12.4 Testing Multiple Consumers and Idempotency

If you need to prove **one event never causes duplicate side effects**, do not merely assert that the listener was invoked once. At-least-once delivery can redeliver after a DB commit if the ACK is lost.

Design the test with a **real database** (e.g., adding a `PostgreSQLContainer`), a schema with a unique constraint, and transactions:

```sql
CREATE TABLE processed_events (
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

Publish the same `eventId` multiple times and verify **business side-effect counts** do not double. To explicitly simulate a lost ACK, write a separate test using `AcknowledgeMode.MANUAL`, close the connection after commit, and check the dedup marker. Never use the in-memory `OrderTestProjection` from section 8 as proof of durable idempotency.

## 13. Testing Publisher Confirms and Returns

A test that delivers a message to a queue does not prove **the producer received a publisher confirm** or handled unroutable messages. For critical flows, add tests that:

- Enable `publisherConfirmType=CORRELATED` on `CachingConnectionFactory` (or the matching Spring Boot property).
- Use `RabbitTemplate.invoke`/`CorrelationData` or `RabbitTemplate.ConfirmCallback` to verify publisher ACK/NACK.
- Enable publisher returns and `mandatory=true` to detect routing keys that match no queue.
- Send a message with an unbound routing key and assert a **return** reaches the callback/correlation per your Spring AMQP API.
- Test publish timeout/connection loss: outcomes may be indeterminate; producer retries can create duplicates and require stable event IDs.

**Never confuse producer ACK with consumer ACK:** a publisher confirm means the broker accepted the publish under its semantics, not that the consumer committed to the database. End-to-end tests need separate assertions on business effects.

## 14. Testing Retries, Dead-Lettering, and Recovery

A comprehensive test suite should cover the following scenarios:

| Scenario | Test Action | Outcome to Verify |
| --- | --- | --- |
| **Happy path** | Publish a valid event. | Listener processes it, service state updates, no errors. |
| **Routing** | Publish to expected exchange/routing key. | Message lands in expected queue and right consumer. |
| **Non-retryable failure** | Publish a poison payload. | Rejected without requeue; message reaches DLQ with expected metadata. |
| **Transient error/retry** | Make downstream stub fail a few times. | Retries run with backoff and limit; eventually succeeds or hits DLQ. |
| **Duplicate** | Publish the same event ID twice. | Business effect protected by unique key/inbox. |
| **Consumer restart** | Stop/start consumer or drop connection in test env. | Container recovers and processes new messages. |
| **Ack-loss** | Commit business work then drop ACK in a dedicated test. | Redelivery produces no duplicate business effects. |
| **Bad topology** | Mismatched queue arguments in test broker. | Test fails loudly with a clear reason rather than silently skipping. |
| **Large payload** | Send payloads exceeding typical sizes. | Converters, headers, prefetch, and broker limits behave properly. |
| **Concurrent consumers** | Publish many events, raise concurrency. | No business data races; ordering only asserted within designed scope. |

For tests simulating broker shutdowns, manage lifecycles intentionally; if you call `stop()` mid-test on a `@Container`, the extension does not automatically restart it in time for subsequent tests. Consider an isolated test class or controlling the container via a Spring-managed bean in its own context.

## 15. CI and Docker Runtime

Testcontainers runs identical test logic locally and in CI, provided a **container runtime** is available.

### 15.1 CI Checklist

- A compatible Docker Engine/container runtime and socket/endpoint accessible to Testcontainers.
- Permissions to pull images, create containers, and map ports; never hardcode hostname `localhost`.
- Enough RAM/CPU to boot RabbitMQ and execute tests; cache images if CI pulls repeatedly.
- Never accidentally reuse RabbitMQ test containers across unrelated CI jobs.
- Separate Docker integration tests from unit tests for fast PR feedback while still gating merges/releases on integration tests.
- Ensure tests fail clearly when Docker is missing on a quality gate, rather than silently skipping and reporting green.
- Collect RabbitMQ/Testcontainers logs and application logs on CI failures.
- Restrict parallel execution for shared-queue tests, and avoid experimental reusable containers in CI without a strict isolation plan.

### 15.2 Why Does Hardcoding `localhost:5672` Often Fail in CI?

In CI, the Docker daemon may run on a different host from the test process, or tests themselves may run inside a container. Container port 5672 is not necessarily mapped to port 5672 on the test host.

**Right:** use `rabbit.getHost()` + `rabbit.getAmqpPort()` or `@ServiceConnection`. **Wrong:** force `spring.rabbitmq.host=localhost` and `spring.rabbitmq.port=5672` regardless of runtime.

When the test JVM itself runs inside another Docker container, pay attention to Docker-in-Docker/host networking, network aliases, `TESTCONTAINERS_HOST_OVERRIDE` if required, and how the Docker socket is mounted; do not assume the environment matches running directly on a laptop.

### 15.3 Security Notes

Test containers only need test-only credentials. Never put production secrets in `application-test.yml`, and never fall back to production broker addresses. Even when most tests use `guest` or a test user, create dedicated container users when testing permissions/vhosts. Never log passwords or URIs containing credentials. Keep test images updated according to your organization's security policy.

## 16. Other Spring AMQP Testing Tools and When to Use Them

Testcontainers **does not replace** the `spring-rabbit-test` library; each tool addresses a different layer.

| Tool | Real Broker? | Primary Focus |
| --- | --- | --- |
| Mockito + service unit tests | No | Business logic, exception paths, verifying `RabbitTemplate` calls. |
| `TestRabbitTemplate` | **No** | Invokes `MessageListener` directly on test thread by queue name; does not test broker routing/ACK/DLX. |
| `@RabbitListenerTest` / `RabbitListenerTestHarness` | Broker optional | Spies/captures listener invocations, counts calls, captures exceptions. |
| `@SpringRabbitTest` | Does not require broker itself | Creates Spring AMQP infrastructure in Spring test context; useful without Boot auto-config. |
| `@RabbitAvailable` | Uses pre-existing broker conditionally | Checks external broker availability; can purge/declare test queues. |
| **RabbitMQContainer + @SpringBootTest** | **Yes** | Verifies exchanges, bindings, real publish/consume, conversion, ACK, DLX/DLQ, and recovery. |

`spring-rabbit-test` has been part of Spring AMQP since **1.6**. With `@SpringBootTest`, Boot already auto-configures equivalent AMQP beans to `@SpringRabbitTest`, so do not add both just to get a `RabbitTemplate`.

Brokerless example:

If you want `TestRabbitTemplate` (unlike the `RabbitMQContainer` examples above), add `org.springframework.amqp:spring-rabbit-test` in test scope and register the bean with a `ConnectionFactory`:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.test.TestRabbitTemplate;
import org.springframework.context.annotation.Bean;

@Bean
TestRabbitTemplate testRabbitTemplate(ConnectionFactory connectionFactory) {
    return new TestRabbitTemplate(connectionFactory);
}
```

When registered in the Spring test context, it discovers listener containers and lets you call `convertAndSend("my-queue", "hello")` directly on the test thread by **queue name**. It **does not** prove exchange routing, broker durability, publisher confirms, ACKs, or DLQs. When the goal is testing real broker behavior, choose `RabbitMQContainer` over direct invocation.

## 17. Progressive Practice Exercises

### Exercise A — Moving from Fixed Address to Dynamic Port

Start with a `RabbitTemplate`/`@RabbitListener` Spring Boot project and a test hardcoded to `localhost:5672`. Switch to `RabbitMQContainer` + `@DynamicPropertySource`. Run it on two machines or CI jobs with different mapped ports and confirm the test still passes.

**Explain:** why can `getAmqpPort()` return `32789` while the RabbitMQ container still listens on `5672`?

### Exercise B — Using `@ServiceConnection`

Add `spring-boot-testcontainers`, switch to `@ServiceConnection`, and remove the dynamic properties. Verify `RabbitTemplate` actually connects to the container rather than any endpoint in your test config file.

**Explain:** how does Boot generate `RabbitConnectionDetails` and how does it take precedence over `spring.rabbitmq.host`?

### Exercise C — End-to-End Routing

Create the exchange, queue, and binding from section 8. Publish 10 distinct event IDs and wait for each ID to appear in the projection. Run with concurrency 1 and 3, measure total duration, and explain why higher listener concurrency does not guarantee completion order.

### Exercise D — DLQ

Have the listener throw `AmqpRejectAndDontRequeueException` when the payload starts with `poison:`. Observe the message appearing in the DLQ, inspecting the body and `x-death` header via `RabbitTemplate` as needed. Then remove the dead-letter binding and observe the test fail—proving the test catches real topology mistakes.

### Exercise E — Idempotency via a Real Database

Add `PostgreSQLContainer`. Create a table with `PRIMARY KEY (consumer_name, event_id)` and write both the marker and business update in the same transaction. Publish the same event multiple times and verify only one business effect occurs. Simulate a crash after COMMIT and before ACK in an isolated test to prove safe retry.

### Exercise F — Lifecycle / Caching

Have two test classes share a Spring context. Compare JUnit's static `@Container` with a Spring-managed `@Bean @ServiceConnection RabbitMQContainer`. Observe the cached `ApplicationContext` issue when the previous class's broker stopped, then migrate to context-scoped bean ownership.

### Exercise G — Upgrading Boot / Testcontainers

Create an experimental Boot 4.2 / Testcontainers 2.0.x branch, swap `spring-boot-starter-amqp` for `spring-boot-starter-rabbitmq`, and update the Testcontainers modules and imports. Verify `@ServiceConnection` still injects host, mapped port, and credentials properly, especially if AMQP 1.0 dependencies are also on the classpath.

## 18. Common Errors and Fixes

| Error | Likely Cause | Fix |
| --- | --- | --- |
| `Could not find a valid Docker environment` | Docker runtime not ready or unreachable by Testcontainers. | Check Docker/CI socket and permissions. |
| `Connection refused localhost:5672` | Spring is not using the mapped port or missed service connection. | Verify `@ServiceConnection`/`@DynamicPropertySource` and real connection factory. |
| Different port on every run | Normal Docker port mapping behavior. | Always use `getAmqpPort()`. |
| `ACCESS_REFUSED` | Credentials/vhost differ from `RabbitMQContainer` settings. | Use `getAdminUsername`/`getAdminPassword` or service connection. |
| `NOT_FOUND - no queue` | Queue not declared; topology beans not scanned/imported. | Check `RabbitAdmin` and topology beans. |
| `PRECONDITION_FAILED` | Same queue name with different durable/DLX arguments. | Align configs to one contract; never wipe production data. |
| Passes locally, fails in CI | Docker networking, image pull latency, slow runner, or tight timeouts. | Use mapped host/port, container logs, sensible timeouts, and CI resources. |
| Test hangs forever after publish | Listener not running, wrong routing, converter error, or ACK/retry bug. | Check consumer count, queue depth, exceptions, and DLQ. |
| Flaky test due to `Thread.sleep` | Race between JUnit and listener threads. | Use Awaitility/latch or durable state assertions. |
| Another test steals messages | Multiple listeners competing on the same queue/container. | Isolate queues, event IDs, and contexts; control parallel execution. |
| Cached context points to stopped broker | Static `@Container` stopped by JUnit while Spring context remained cached. | Use a Spring-managed container bean or isolate contexts explicitly. |
| `ClassNotFoundException RabbitMQContainer` | Mixing Testcontainers 1.x/2.x artifacts or imports. | Align modules/packages per the version table. |
| `@ServiceConnection` has no effect | Missing `spring-boot-testcontainers`, Boot too old, or custom `ConnectionFactory`. | Add dependency or use `@DynamicPropertySource`. |
| Missing DLQ message | Listener is requeuing or DLX/binding is wrong; another test consumed DLQ. | Reject without requeue and inspect topology/consumers. |
| Testing "exactly-once" with a single delivery | Missing duplicate/ACK-loss cases; in-memory state isn't durable. | Test unique constraints/inbox and transactions with a real DB. |

## 19. Pre-Completion Testing Checklist

- Verified **Spring Boot + Testcontainers major versions** and exact artifacts/packages.
- Testcontainers runs a real broker, without relying on a pre-existing local RabbitMQ.
- Spring connects via **`ServiceConnection`** or **dynamic host/port/credentials**, never hardcoding host 5672.
- Queues/exchanges/bindings are declared by the test/application with isolated names and clear lifecycles.
- Tests await consumers via **Awaitility** rather than fixed sleeps.
- Both happy path and at least one negative path (DLQ or converter failure) are covered.
- Distinct outcomes verified for **send**, **publisher confirm**, **consume**, **ACK**, and **business commit**.
- Data between tests is isolated; never purge while listeners or in-flight messages remain.
- Docker/CI has sufficient permissions and resources; tests fail explicitly if Docker is absent.
- When verifying idempotency, use a real DB, unique constraints, and redelivery scenarios—not just a listener spy.

## 20. Core Takeaways

- **`RabbitMQContainer` + Testcontainers** lets you test Spring AMQP against **real RabbitMQ**, without needing a pre-running broker on `localhost:5672`.
- On **Spring Boot 3.1+**, **`@ServiceConnection`** is the cleanest choice with Boot auto-configuration and supported containers; **`@DynamicPropertySource`** offers more flexibility for custom property control.
- **Always use `getHost()` and `getAmqpPort()`**: container port 5672 is not the mapped host port.
- **JUnit `@Container` and Spring `@Bean` containers have different lifecycles**. When sharing a cached `ApplicationContext` across test classes, a Spring-managed container bean is often safer.
- **Testcontainers 2.x moves `RabbitMQContainer` to `org.testcontainers.rabbitmq`** and renames artifacts; **Boot 4.2 renames the AMQP 0-9-1 starter to `spring-boot-starter-rabbitmq`**.
- **Assert asynchronous outcomes using Awaitility and business state**, not sleeps or mock invocation counts.
- **A passing broker test does not automatically prove exactly-once.** You still must test ACK/redelivery, idempotency, publisher confirms, retries, and DLQs at the appropriate layers.

## References

- [Testcontainers for Java — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/): RabbitMQ module artifact and usage.
- [Testcontainers for Java — JUnit 5 Quickstart](https://java.testcontainers.org/quickstart/junit_5_quickstart/): `@Testcontainers`, `@Container`, lifecycle, and dependencies.
- [Testcontainers for Java — Networking and Communicating with Containers](https://java.testcontainers.org/features/networking/): mapped ports and `getHost()`.
- [Spring Boot 3.5 — Testcontainers](https://docs.spring.io/spring-boot/3.5/reference/testing/testcontainers.html): `@ServiceConnection`, `@DynamicPropertySource`, JUnit extension, and Spring-managed container lifecycle.
- [Spring Boot 4.2 — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `RabbitConnectionDetails`, service connections, and Streams-specific opt-in.
- [Spring Boot 4.2 — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): differences between generic AMQP 1.0, RabbitMQ-specific AMQP 1.0, and RabbitMQ AMQP 0-9-1 starters.
- [Spring Boot 4.2 Release Notes](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.2.0-Release-Notes): renaming the AMQP 0-9-1 starter to `spring-boot-starter-rabbitmq`.
- [Testcontainers 2.0 Release Notes](https://github.com/testcontainers/testcontainers-java/releases/tag/2.0.0): module package relocations and artifact changes.
- [Spring AMQP — Testing Support](https://docs.spring.io/spring-amqp/reference/testing.html): `spring-rabbit-test`, `@RabbitListenerTest`, `TestRabbitTemplate`, and `@RabbitAvailable`.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): ACK/NACK, retry/requeue, and listener configuration.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter routing and dead-lettering conditions.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK, publisher confirms, redelivery, and lost confirmation conditions.
