# Running RabbitMQ Testcontainers in Java and Spring Boot Tests

## Learning Objectives

An application using RabbitMQ can pass hundreds of unit tests and still fail in real execution: undeclared exchanges, wrong bindings, consumers not ACKing, returned messages, incompatible queue arguments, or Spring Boot connection config pointing to the wrong broker. These scenarios are difficult to verify completely by mocking `RabbitTemplate`.

**Testcontainers for Java** allows JUnit to start a real RabbitMQ broker in a container whose lifecycle is tied to the test. Spring Boot then connects to the container's dynamic host/port and performs publish, route, and consume operations just as in a real runtime environment.

After this lesson in the **Testing** chapter, you will know how to:

1. Set up a container runtime and Testcontainers dependencies for Java/JUnit 5.
2. Use `RabbitMQContainer` to create an ephemeral broker; obtain the correct host, mapped AMQP port, and credentials.
3. Test raw RabbitMQ Java Client with exchanges, queues, bindings, and publisher confirms.
4. Integrate Spring Boot using `@DynamicPropertySource` or `@ServiceConnection`.
5. Write integration tests verifying a message passes through `RabbitTemplate` and real RabbitMQ topology.
6. Extend testing to `@RabbitListener`, publisher returns, consumer ACK, retry, dead-lettering, and quorum queues.
7. Avoid flaky tests caused by wait times, shared state, startup ordering, and CI environments.

> **Scope:** RabbitMQ **AMQP 0-9-1** with Java Client and Spring AMQP. If using Spring Boot 4.2+, the classic RabbitMQ starter is `spring-boot-starter-rabbitmq`; on Spring Boot 3.x/4.0–4.1 it is `spring-boot-starter-amqp`. Do not confuse AMQP 0-9-1 APIs with the native RabbitMQ Streams client.

## 1. Why Not Rely Solely on Unit Tests?

| Test level | Typical tools | What can it detect? | Limitations |
| --- | --- | --- | --- |
| Unit test | JUnit + Mockito | Business decisions, payload mapping, exception classification, how `RabbitTemplate` is called | Mocks do not run real exchanges/queues/bindings |
| Integration test | **Testcontainers RabbitMQ** + JUnit | AMQP connection, routing, topology, publisher confirm/return, listener, DLQ | Slower than unit tests, requires container runtime |
| Component test | Spring Boot + RabbitMQ + DB containers | Transactions/outbox, idempotency, database and broker coordination | Resource-heavy and requires state control |
| End-to-end | Multi-service system in test environment | Contracts and overall workflow | Harder root-cause diagnosis, time-consuming |

For example, `verify(rabbitTemplate).convertAndSend(...)` only shows **Java called the method**. It does not prove `orders.events` exists, that the `orders.created` binding is correct, that the queue received the payload, or that the consumer ACKed. Integration tests with a real broker fill this gap.

```mermaid
flowchart LR
    T["JUnit 5 integration test"] --> TC["RabbitMQContainer<br/>Testcontainers"]
    TC --> R[("RabbitMQ broker<br/>in container")]
    T --> S["Spring Boot Context<br/>RabbitTemplate / RabbitListener"]
    S <-->|"AMQP 0-9-1"| R
    T --> A["Assert message / state<br/>on broker or application"]
```

Testcontainers provides a **more realistic environment than mocks**, but **does not prove a production cluster has the same properties**. A single RabbitMQ container does not fully simulate multi-node quorum queues, complex network partitions, TLS policies, resource limits, or cluster failover behavior.

## 2. Prerequisites for Running Testcontainers

Developer machines or CI need:

- **JDK compatible with the Spring Boot branch**, Maven/Gradle build tool, and JUnit Jupiter.
- **Docker Engine** or a container runtime supported by Testcontainers, running and accessible from the test process.
- Ability to pull the RabbitMQ image from an allowed registry; internal CI may use an approved registry mirror.
- Enough CPU, RAM, and disk space for RabbitMQ and other dependent containers.
- Network connectivity to the **host and mapped port** provided by Testcontainers; never assume `localhost:5672`.

Check Docker before running tests:

```bash
docker info
docker version
docker pull rabbitmq:4.1-management
```

The `rabbitmq:4.1-management` image is just an illustrative choice for the lab. In real projects, pin a **patch tag or image digest** that is tested and approved, so the CI environment does not unexpectedly change between runs. Do not use `rabbitmq:latest` in tests requiring reproducibility.

**Port mapping:** RabbitMQ inside the container listens on AMQP port `5672`. Testcontainers normally maps it to a **random host port**. Use:

```java
String host = rabbit.getHost();
int port = rabbit.getAmqpPort();
String username = rabbit.getAdminUsername();
String password = rabbit.getAdminPassword();
```

Do not hardcode `localhost:5672` or manually call `withFixedExposedPort(...)` just to make a test pass. Fixed ports easily conflict when two CI pipelines run concurrently. `getHost()` also does not necessarily return `localhost` in every Docker environment.

## 3. Choosing Compatible Testcontainers and Spring Boot Versions

### Important Changes in Testcontainers Java 2.x

Starting from Testcontainers Java **2.0**, module artifacts were renamed and several container classes moved packages:

| Testcontainers 1.x | Testcontainers 2.x |
| --- | --- |
| `org.testcontainers:rabbitmq` | **`org.testcontainers:testcontainers-rabbitmq`** |
| `org.testcontainers:junit-jupiter` | **`org.testcontainers:testcontainers-junit-jupiter`** |
| `org.testcontainers.containers.RabbitMQContainer` | **`org.testcontainers.rabbitmq.RabbitMQContainer`** |

If you copy a Testcontainers 1.x snippet into a 2.x build, you often hit `Cannot resolve symbol RabbitMQContainer` or fail to resolve the artifact. **The main examples in this lesson use Testcontainers Java 2.0.5 and the new package**; this version is only to pin the example, not a claim that it is the latest version at all times.

Official documentation: [Testcontainers Java RabbitMQ module](https://java.testcontainers.org/modules/rabbitmq/) and [Testcontainers 2.0 release notes](https://github.com/testcontainers/testcontainers-java/releases).

### Maven — Spring Boot 4.2.0 + Testcontainers 2.0.5 Example

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>4.2.0</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>rabbitmq-testing</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <properties>
        <java.version>17</java.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <!-- Use the same version for all Testcontainers 2.x modules. -->
            <dependency>
                <groupId>org.testcontainers</groupId>
                <artifactId>testcontainers-bom</artifactId>
                <version>2.0.5</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <!-- RabbitMQ AMQP 0-9-1: Boot 4.2+ -->
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-rabbitmq</artifactId>
        </dependency>

        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-testcontainers</artifactId>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.testcontainers</groupId>
            <artifactId>testcontainers-junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.testcontainers</groupId>
            <artifactId>testcontainers-rabbitmq</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

**Explanation:**

- `spring-boot-starter-rabbitmq` brings `RabbitTemplate`, Spring AMQP, and RabbitMQ Java Client into the test application.
- `spring-boot-starter-test` provides JUnit Jupiter and Spring Boot test support.
- `spring-boot-testcontainers` is only needed when using Spring Boot integration features like **`@ServiceConnection`**; if using only `@DynamicPropertySource`, this dependency can be omitted.
- `testcontainers-junit-jupiter` manages container lifecycle via `@Testcontainers` / `@Container`.
- `testcontainers-rabbitmq` provides the `RabbitMQContainer` class.
- BOM 2.0.5 ensures all Testcontainers modules share the same version. If the Spring Boot BOM already manages a suitable Testcontainers version and you choose to use that version, there is no need to import a separate BOM; **do not mix Testcontainers 1.x and 2.x modules**.

On Spring Boot **3.x or 4.0–4.1**, replace the starter with `spring-boot-starter-amqp` and select the Testcontainers set compatible with the BOM/branch in use. If using Testcontainers 1.x, both **artifact** and **package import** must follow the table above. Do not just change the version number while ignoring the package rename.

### Gradle Groovy DSL

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.2.0'
    id 'io.spring.dependency-management' version '1.1.7'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencyManagement {
    imports {
        mavenBom 'org.testcontainers:testcontainers-bom:2.0.5'
    }
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-rabbitmq'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:testcontainers-junit-jupiter'
    testImplementation 'org.testcontainers:testcontainers-rabbitmq'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

With Gradle's native BOM support, you can replace `dependencyManagement` with `testImplementation platform('org.testcontainers:testcontainers-bom:2.0.5')` and declare the appropriate Spring Boot version. Pick **one** dependency management mechanism and verify the actual dependency tree before running tests.

## 4. Testing RabbitMQ with Pure Java Client and JUnit 5

This example does not need a Spring Context. It proves that the Java Client can connect to the broker container, declare topology, publish, and receive a real message.

Create `src/test/java/com/example/RabbitJavaClientTest.java`:

```java
package com.example;

import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import org.junit.jupiter.api.Test;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.rabbitmq.RabbitMQContainer;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

@Testcontainers
class RabbitJavaClientTest {

    // static: one broker for the test methods of this class.
    @Container
    static final RabbitMQContainer RABBIT =
            new RabbitMQContainer("rabbitmq:4.1-management");

    @Test
    void sendsAndReceivesThroughDirectExchange() throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(RABBIT.getHost());
        factory.setPort(RABBIT.getAmqpPort());
        factory.setUsername(RABBIT.getAdminUsername());
        factory.setPassword(RABBIT.getAdminPassword());

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            String exchange = "it.orders.events";
            String key = "orders.created";

            channel.exchangeDeclare(
                    exchange, BuiltinExchangeType.DIRECT, false);

            // Server-named, exclusive, auto-delete queue:
            // leaves no shared state between tests.
            String queue = channel.queueDeclare(
                    "", false, true, true, null).getQueue();
            channel.queueBind(queue, exchange, key);

            String payload = "Order created: DH-42";
            channel.confirmSelect();
            channel.basicPublish(
                    exchange,
                    key,
                    true,
                    null,
                    payload.getBytes(StandardCharsets.UTF_8));

            // Confirm ACK is a publisher result;
            // the basicGet assertion checks that the queue has the message.
            channel.waitForConfirmsOrDie(5_000);

            GetResponse delivery = channel.basicGet(queue, true);
            assertNotNull(delivery);
            assertEquals(
                    payload,
                    new String(
                            delivery.getBody(), StandardCharsets.UTF_8));
        }
    }
}
```

### Lifecycle Explanation

`@Testcontainers` activates Testcontainers' JUnit 5 extension; `@Container` on a **static** field causes the broker to start once for all test methods in the class and stop after the class completes. If the field is non-static, the container starts/stops per test method. Do not additionally call `RABBIT.start()` inside a method when the extension already manages it.

`queueDeclare("", false, true, true, null)` creates a server-named, non-durable, connection-exclusive, auto-delete queue. This keeps tests isolated and prevents leaking state from other tests. `basicGet(queue, true)` uses broker auto-ack to fetch the message in this demo; this is **not** an example for testing manual consumer ACKs.

**Important assertion:** `waitForConfirmsOrDie` confirms on the publisher side; `basicGet` confirms the message actually routed to the destination queue. Publisher ACK alone **does not prove successful routing** when a mandatory publish fails to route.

## 5. Spring Boot + `@DynamicPropertySource`

`@DynamicPropertySource` supplies the host/port/credentials provided by Testcontainers right as Spring Boot creates the `ApplicationContext`. This is a clear choice and works across many Spring Boot versions that support this annotation.

### 5.1. Minimal Spring Boot Application

```java
package com.example.messaging;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class RabbitExampleApplication {
    public static void main(String[] args) {
        SpringApplication.run(RabbitExampleApplication.class, args);
    }
}
```

For testing only, use dedicated exchanges, queues, and bindings. Do not let tests declare production queue names on an external broker.

### 5.2. Spring Boot Test with Real Topology

Create `src/test/java/com/example/messaging/RabbitRoundTripTest.java`:

```java
package com.example.messaging;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.amqp.core.AmqpAdmin;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.rabbitmq.RabbitMQContainer;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest(classes = RabbitExampleApplication.class)
@Import(RabbitRoundTripTest.TestTopology.class)
@Testcontainers
class RabbitRoundTripTest {
    static final String EXCHANGE = "it.spring.orders";
    static final String QUEUE = "it.spring.orders.created";
    static final String ROUTING_KEY = "order.created";

    @Container
    static final RabbitMQContainer RABBIT =
            new RabbitMQContainer("rabbitmq:4.1-management");

    @DynamicPropertySource
    static void rabbitProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", RABBIT::getHost);
        registry.add("spring.rabbitmq.port", RABBIT::getAmqpPort);
        registry.add(
                "spring.rabbitmq.username", RABBIT::getAdminUsername);
        registry.add(
                "spring.rabbitmq.password", RABBIT::getAdminPassword);
    }

    @Autowired
    RabbitTemplate rabbitTemplate;

    @Autowired
    AmqpAdmin amqpAdmin;

    @Autowired
    DirectExchange itOrderExchange;

    @Autowired
    Queue itOrdersQueue;

    @Autowired
    Binding itOrdersBinding;

    @BeforeEach
    void declareAndPurge() {
        // Declare topology beans before assertions so the test does not depend
        // on RabbitAdmin auto-declaration timing.
        amqpAdmin.declareExchange(itOrderExchange);
        amqpAdmin.declareQueue(itOrdersQueue);
        amqpAdmin.declareBinding(itOrdersBinding);
        rabbitTemplate.execute(channel -> {
            channel.queuePurge(QUEUE);
            return null;
        });
    }

    @Test
    void routesPublishedPayloadToTheExpectedQueue() {
        String payload = "OrderCreated:DH-42";

        rabbitTemplate.convertAndSend(
                EXCHANGE, ROUTING_KEY, payload);

        // receiveAndConvert uses blocking receive up to 5 seconds,
        // without fixed sleep or hardcoded ports.
        Object result = rabbitTemplate.receiveAndConvert(
                QUEUE, 5_000);

        assertEquals(payload, result);
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class TestTopology {
        @Bean
        DirectExchange itOrderExchange() {
            return new DirectExchange(EXCHANGE, false, false);
        }

        @Bean
        Queue itOrdersQueue() {
            return QueueBuilder.nonDurable(QUEUE).build();
        }

        @Bean
        Binding itOrdersBinding(
                Queue itOrdersQueue,
                DirectExchange itOrderExchange) {
            return BindingBuilder.bind(itOrdersQueue)
                    .to(itOrderExchange).with(ROUTING_KEY);
        }
    }
}
```

**Why is this a good testing approach?** Spring creates `RabbitTemplate` and `AmqpAdmin` (typically implemented by `RabbitAdmin`) against the **real broker in the container**. `TestTopology` defines resources via Spring AMQP beans; `@BeforeEach` declares them explicitly in order exchange → queue → binding and then verifies a message traverses that exact topology. This approach also makes the test easier to analyze if the application changes auto-declaration settings.

`@DynamicPropertySource` runs before the `ApplicationContext` connects to RabbitMQ, supplying dynamic values **without modifying production `application.yml`**. The properties apply only to the test context, though if multiple test classes share the context cache while containers have differing lifecycles, you must watch out for reusing connections pointing to an old container.

### What Is Tested and What Is Not?

The test above proves:

- Spring Boot connects to the broker started by Testcontainers.
- Exchange, queue, binding, and AMQP routing work.
- `RabbitTemplate` publishes and reads the expected payload from the queue.

It **does not test** `@RabbitListener`, manual ACK, redelivery, DLX, quorum queues, or database consistency. Those require separate tests and cannot be inferred from one successful round-trip.

## 6. Spring Boot + `@ServiceConnection`

Since Spring Boot 3.1, **`@ServiceConnection`** lets Spring Boot automatically create connection-details beans matching the Testcontainer type. When using `RabbitMQContainer` and the `spring-boot-testcontainers` module, there is no need to manually register the four host, port, username, and password properties.

```java
package com.example.messaging;

import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.AmqpAdmin;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.rabbitmq.RabbitMQContainer;

import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest(classes = RabbitExampleApplication.class)
@Testcontainers
class RabbitServiceConnectionTest {

    @Container
    @ServiceConnection
    static final RabbitMQContainer RABBIT =
            new RabbitMQContainer("rabbitmq:4.1-management");

    @Autowired
    RabbitTemplate template;

    @Autowired
    AmqpAdmin admin;

    @Test
    void sendsViaServiceConnection() {
        String queue = "it.service.connection." + UUID.randomUUID();
        admin.declareQueue(QueueBuilder.nonDurable(queue).build());

        try {
            // Empty exchange = AMQP default direct exchange;
            // routing key = queue name.
            template.convertAndSend("", queue, "test-ok");
            assertEquals(
                    "test-ok",
                    template.receiveAndConvert(queue, 5_000));
        }
        finally {
            admin.deleteQueue(queue);
        }
    }
}
```

`@ServiceConnection` is processed by Spring Boot's `ContainerConnectionDetailsFactory` implementations, and **connection details from the container take precedence over corresponding properties**. You must declare `spring-boot-testcontainers` in test dependencies; the Testcontainers RabbitMQ module alone is not enough for Spring Boot to generate connection details automatically.

In Spring Boot 4.2, `RabbitMQContainer` can also serve as the source for other types of connection details, but **RabbitMQ Streams** must be explicitly selected when needed. This lesson uses `RabbitTemplate` classic AMQP 0-9-1 and does not switch to the stream protocol.

### Should You Choose `@ServiceConnection` or `@DynamicPropertySource`?

| Scenario | Appropriate choice |
| --- | --- |
| Spring Boot recognizes the container properly and you want concise configuration | `@ServiceConnection` |
| Need to map many custom properties or lack a connection details factory | `@DynamicPropertySource` |
| Older Spring Boot project without service connection support | `@DynamicPropertySource` |
| Custom-built multiple connection factories/routing beans | Inspect actual configuration, check connection details or provide properties manually |

**Do not declare both for the same connection**. If both are declared with different values, connection details taking precedence over properties can cause the test to point to a different broker than the author intended.

## 7. Deterministically Testing Asynchronous `@RabbitListener`

The `receiveAndConvert` test above uses a synchronous read operation. If production code uses `@RabbitListener`, test the actual listener, but **do not call `Thread.sleep(1000)` and hope the callback has already executed**.

One testing technique is using a `BlockingQueue` as a test-only probe, or using Awaitility to wait for a condition within a maximum timeout. For example:

```java
package com.example.messaging;

import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventProbe {
    // Demo test probe, not a business processing queue.
    private final BlockingQueue<String> observed =
            new LinkedBlockingQueue<>();

    @RabbitListener(queues = "it.listener.orders.q")
    public void onEvent(String event) {
        observed.offer(event);
    }

    public BlockingQueue<String> observations() {
        return observed;
    }
}
```

In the test, declare the queue `it.listener.orders.q` and binding or use the default exchange, and include the `OrderEventProbe` bean in the Spring test context. Then:

```java
template.convertAndSend(
        "", "it.listener.orders.q", "OrderCreated:DH-43");

String received = probe.observations().poll(
        5, java.util.concurrent.TimeUnit.SECONDS);
assertEquals("OrderCreated:DH-43", received);
```

**Note:** These are **two snippets combined into an integration test with topology configured**, not two standalone classes that run without declaring the queue. The probe should live in **test sources** or use `@TestConfiguration`; do not carry test `BlockingQueue` state into the production application.

`poll(timeout)` lets the test finish immediately when the callback arrives and gives a clear failure on timeout. Fixed `Thread.sleep` is both slow and flaky on heavily loaded CI machines.

### Listener Startup and Consumer Contention

If a test both uses `@RabbitListener` and calls `receiveAndConvert` on the **same queue**, two consumers will compete for messages; test results will be unstable. Create a **dedicated queue for the probe**, or disable auto-startup on other listeners during tests that inspect a queue with `basicGet`/`receiveAndConvert`.

Before asserting "the listener received", ensure the container is ready, topology has been declared, and the listener has started. You can check `RabbitListenerEndpointRegistry` state when needed, or write tests using polling/await rather than assuming a fixed delay is enough.

## 8. Reliability Tests That Need a Real Broker

Testcontainers is especially useful for testing features related to **routing, acknowledgement, retry, dead-lettering, quorum queues, and load limits**.

### 8.1. Publisher Confirms and Returns

With Spring Boot, enable in test configuration:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Tests should verify:

1. Valid routing key → publisher receives confirm **ACK** and the message actually enters the queue.
2. Unmatched routing key, `mandatory=true` → broker sends **`basic.return`** (e.g., `NO_ROUTE`); publisher may still receive confirm ACK.
3. Non-existent exchange → this is typically a channel/AMQP protocol error, **not** a `basic.return` due to a missing queue.
4. Confirm timeout → publish outcome state is **unknown**, do not assume the broker did not receive it.

Use `CorrelationData.getFuture()` and `getReturn()` to correlate per attempt. Do not use `confirm.isAck()` alone as proof the queue received the message. An integration test using only a mock `ConfirmCallback` cannot verify real routing.

### 8.2. Manual ACK and Redelivery

Create a test consumer with `AcknowledgeMode.MANUAL`, receive the `Channel` and delivery tag, **do not ACK**, and close the connection in the lab environment. After creating a new consumer, check that the message can be redelivered. For each delivery, ACK must use the **exact channel** and delivery tag of that delivery.

Do not use the delivery tag as a business ID, because it only exists within the scope of a channel; after reconnect, the tag may change. Verify idempotency with a **durable event ID** and a separate store, rather than inferring from `redelivered` whether the consumer processed it.

### 8.3. NACK → Dead-Letter Queue

```text
it.orders.q
   | basicNack(tag, false, false)
   v
it.orders.dlx
   | routing key=it.failed
   v
it.orders.dlq
```

The test must declare **both DLX, DLQ, and binding**, send a message, have the consumer `nack` with `requeue=false`, and then assert the message is in the DLQ. Without the proper DLX/binding, a rejected message can vanish, giving the false impression that "nack succeeded" without verifying business consequences.

If testing retries with `requeue=true`, limit the attempt count and deadline. Requeue can create a very fast redelivery loop; Testcontainers does not automatically stop retry loops.

### 8.4. Quorum Queues and Failover

You can use a RabbitMQ container to test **queue arguments** like `x-queue-type=quorum`, declaration capability, and ACK/reject. However, **a single-node `RabbitMQContainer` does not prove Raft/quorum failover on node loss**. A multi-broker-node environment with a configured cluster and dedicated failure scenarios is needed to test leader election, majority availability, or replication.

Do not take an existing classic queue and redeclare it as quorum in a test: the broker may return `PRECONDITION_FAILED` due to incompatible type. Use a new queue name or a clean environment for every immutable property change.

### 8.5. Outbox and Duplicate Handling

If the business flow uses DB + RabbitMQ, you can add a database Testcontainer to verify:

- One transaction writes the business record **and outbox** together on commit/rollback.
- The publisher worker reads the outbox, sends the message, and marks success after correlated confirms.
- When a publisher ACK is lost or a consumer ACK is dropped, the same event ID may appear again.
- The consumer uses a **unique constraint/inbox** so side effects do not happen a second time.

Do not use `Thread.sleep` to guess when the worker finishes; wait for a specific database/broker condition with a timeout and simulate faults explicitly.

## 9. Managing Container Lifecycle and Isolating Test Data

Testcontainers has two common lifecycles:

```text
@Container static RabbitMQContainer:
  - starts once per test class
  - shared across test methods in the class
  - stops when the test class finishes

@Container RabbitMQContainer (instance field):
  - starts/stops for each test method
  - better isolation but usually slower
```

**Do not assume a dedicated container means tests are always isolated.** Tests in the same class can share exchanges/queues and alter backlog. Solutions:

- Use dedicated test queue/consumer names or server-named queues.
- Intentionally delete/purge **before each test**, strictly inside test brokers.
- Do not run tests in parallel that mutate the same queue, especially when sharing one static container.
- Ensure queues are created before publishing and subscribers are bound before data must not be lost.
- Use `@AfterEach`/`finally` for manually created resources rather than relying solely on test execution order.

### Warning About Spring `ApplicationContext` Caching

Spring Test can **cache the `ApplicationContext`** across multiple test classes. With `@Container static`, JUnit stops the container when the test class ends, while a cached context may still hold a connection factory pointing to the stopped container. Subsequent tests may fail intermittently from reusing the stale context.

Spring Boot documentation recommends considering **containers managed as Spring beans** or using `@ImportTestcontainers` when container and `ApplicationContext` lifecycles should align. `@DirtiesContext` can also be used to explicitly evict the cache at test boundaries, though it increases context initialization cost; do not use it as a catch-all cure for every bug.

## 10. Running Tests with Maven, Gradle, and CI

For filenames ending in `Test.java`, Maven Surefire normally runs them during the `test` phase:

```bash
./mvnw test
./mvnw -Dtest=RabbitJavaClientTest test
./mvnw -Dtest=RabbitRoundTripTest test
```

With Gradle:

```bash
./gradlew test
./gradlew test --tests '*RabbitRoundTripTest'
```

On Windows PowerShell, use `.\mvnw.cmd` or `.\gradlew.bat`. If naming files `*IT.java` following the **Maven Failsafe** convention, configure Failsafe and run the `integration-test`/`verify` phases; do not be surprised when `mvn test` skips `*IT` classes under default settings.

### CI Pipeline Requirements

- Runners must have a container runtime supported by Testcontainers and permission to access the corresponding runtime socket/API.
- Allow pulling the pinned RabbitMQ image version; use a registry mirror when required by policy.
- Allocate enough disk space and time for broker startup, especially on cold-cache runners.
- Do not run all integration tests with shared queues or fixed host ports in parallel builds.
- Do not disable container cleanup just to make tests faster. Container reuse configuration is an intentional feature requiring an isolation assessment.
- Collect RabbitMQ/test logs on failure to distinguish "container failed to start" from business errors.
- Do not store passwords or sensitive payloads in CI logs; container default credentials are lab data, not production config.

Conceptual workflow example:

```text
CI runner
  1. Checkout source
  2. Set up JDK and Maven/Gradle cache
  3. Verify Docker/container runtime is ready
  4. Run unit tests
  5. Run RabbitMQ Testcontainers integration tests
  6. Collect test reports and broker logs on failure
  7. Clean up containers per Testcontainers lifecycle
```

There is no need to run `docker compose up` for a shared broker just to serve small individual integration tests; Testcontainers manages the environment per test run. For multi-node cluster tests or infrastructure-specific setups, Docker Compose or a dedicated CI environment may be needed.

## 11. Common Errors and Troubleshooting

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `Could not find a valid Docker environment` | Docker runtime not running, missing permissions, or CI lacks socket/API | Check `docker info`, runner permissions, and Testcontainers config |
| `Cannot resolve org.testcontainers.rabbitmq.RabbitMQContainer` | Using 1.x `rabbitmq` artifact or missing 2.x module | Use `testcontainers-rabbitmq` with Testcontainers 2.x BOM |
| Old import `org.testcontainers.containers.RabbitMQContainer` marked deprecated | Using 1.x class style in a 2.x project | Switch to `org.testcontainers.rabbitmq.RabbitMQContainer` |
| `Connection refused localhost:5672` | Hardcoded port or Spring config still pointing to external RabbitMQ | Read `getHost()`/`getAmqpPort()`; `@DynamicPropertySource` or `@ServiceConnection` |
| Flaky tests | Fixed `sleep`, shared queues, parallel tests, context cache | Wait for specific conditions, isolate queues, manage lifecycle |
| Spring Boot context lacks `RabbitTemplate` on Boot 4.2 | Mistakenly used generic AMQP 1.0 `spring-boot-starter-amqp` | Use `spring-boot-starter-rabbitmq` for AMQP 0-9-1 |
| `@ServiceConnection` not applied | Missing `spring-boot-testcontainers`, unrecognized container type | Add test dependency, check container class type, or use `@DynamicPropertySource` |
| `PRECONDITION_FAILED` when declaring queue | Test reuses old queue name with different immutable arguments | Use dedicated queue, clean environment, and do not change queue type by redeclare |
| Confirm ACK but test receives no message | Wrong routing key/binding or queue not declared | Assert real queue, check returns with mandatory |
| DLQ stays empty after NACK | Missing DLX/DLQ/binding, mistakenly used `requeue=true` | Check topology and reject/nack parameters |
| Second test fails after first test completes | Spring cached context still connects to stopped container | Align Spring-managed container/lifecycle or handle caching explicitly |
| CI timeouts or slow image pulls | No image cache, throttled registry, or insufficient resources | Pin image, use approved mirror, and measure startup time |

### Do Not Abuse Timeouts

If a test requires bumping timeout from 5 seconds to 120 seconds so it "occasionally passes", first check:

1. Is the broker container actually ready?
2. Were the queue/binding declared before publishing?
3. Is another consumer competing for messages?
4. Did the test produce an unroutable message that still received a publisher confirm ACK?
5. Are pending `unacked` deliveries saturating prefetch?
6. Is a cached context pointing to a stopped container?

Only increase timeouts after understanding the root cause and determining realistic CI SLAs.

## 12. Hands-On Exercises

**Exercise 1 — Java Client:** Use `RabbitJavaClientTest` from section 4, change the payload to Vietnamese text with diacritics, and verify UTF-8 bytes read back accurately.

**Exercise 2 — Port mapping:** Print `getHost()`, `getAmqpPort()`, and compare with container port `5672`. Explain why hardcoding `localhost:5672` causes CI failures.

**Exercise 3 — Spring Boot properties:** Run `RabbitRoundTripTest` with `@DynamicPropertySource`. Turn off property registration in a lab environment and observe connection errors or the app pointing to a different broker.

**Exercise 4 — Service connection:** Rewrite the test using `@ServiceConnection` and `spring-boot-testcontainers`. Verify host, port, username, and password need not be hardcoded.

**Exercise 5 — Routing failure:** Try publishing an unbound routing key with `mandatory=true` and publisher returns. Verify confirm ACK can arrive alongside a return.

**Exercise 6 — Asynchronous listener:** Attach `@RabbitListener` to a dedicated queue and use `BlockingQueue.poll(timeout)` to assert the callback instead of `Thread.sleep`.

**Exercise 7 — Dead-letter:** Declare DLX/DLQ inside the container, intentionally call `basicNack(tag, false, false)`, and verify the message content moves to the DLQ.

**Exercise 8 — Consumer ACK:** Simulate a consumer dying before ACK, create a new consumer, and check redelivery. Add an event ID to verify idempotent processing.

**Exercise 9 — Quorum configuration:** Declare a new quorum queue inside `RabbitMQContainer` and prove declaration succeeds; explain why this test does not yet prove cluster failover.

**Exercise 10 — CI and parallelism:** Have two test classes use the same queue name on a shared broker to observe test flakiness; fix using separate queue names or proper state cleanup, and note the limitations of the JUnit extension when running tests in parallel.

### Completion Checklist

- [ ] Container runtime meets requirements and JUnit 5 starts/stops `RabbitMQContainer` automatically.
- [ ] Testcontainers dependencies and package imports match 1.x or 2.x without mixing.
- [ ] Tests use container-provided host/port; never hardcode `localhost:5672`.
- [ ] Spring Boot connects via `@DynamicPropertySource` or `@ServiceConnection`.
- [ ] Integration tests assert messages actually routed to a real queue.
- [ ] Tested at least one routing failure or DLX scenario.
- [ ] Asynchronous assertions use deadlines/bounded waits, not fixed `Thread.sleep`.
- [ ] Tests do not interfere with production brokers, other tests' queues, or incompatible context caches.
- [ ] CI archives test reports/logs analyzable on failure.

## Self-Check Questions

1. Why can't Mockito unit tests replace RabbitMQ Testcontainers for testing routing?
2. What problem does `RabbitMQContainer.getAmqpPort()` solve compared to a fixed port `5672`?
3. How does Testcontainers Java 2.x change the artifact/module and `RabbitMQContainer` package compared to 1.x?
4. How do `@Container` on a static field versus an instance field differ in lifecycle?
5. When should `@ServiceConnection` be used instead of `@DynamicPropertySource`?
6. Why is publisher confirm ACK insufficient to affirm a message entered the expected queue?
7. If a consumer has `@RabbitListener`, why shouldn't a test simultaneously call `receiveAndConvert` on the same queue?
8. How do you verify dead-lettering actually occurred after `basicNack(..., requeue=false)`?
9. What error can Spring `ApplicationContext` caching cause when a container is stopped after each test class?
10. Is a single-node `RabbitMQContainer` sufficient to prove quorum failover and cluster HA? Why?

## References

- [Testcontainers for Java — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/)
- [Testcontainers for Java — JUnit 5 Integration](https://java.testcontainers.org/test_framework_integration/junit_5/)
- [Testcontainers for Java — Quickstart](https://java.testcontainers.org/quickstart/junit_5_quickstart/)
- [Testcontainers Java — Release Notes, 2.x module/package migration](https://github.com/testcontainers/testcontainers-java/releases)
- [Spring Boot — Testcontainers, @ServiceConnection and container lifecycle](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html)
- [Spring Framework — DynamicPropertySource](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/dynamic-property-sources.html)
- [Spring Boot — AMQP 0-9-1 Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
