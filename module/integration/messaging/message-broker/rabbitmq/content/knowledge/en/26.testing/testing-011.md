# Simulating Network Drops, Consumer Shutdowns, and Broker Restarts

## Learning Objectives

In a healthy RabbitMQ system, a publisher sends events through an exchange, the broker routes them to a queue, and a consumer processes and ACKs them. Yet when the system hits network drops, sudden consumer exits, or broker restarts, **which messages remain in the queue, which are redelivered, and which publishes have uncertain outcomes?** These questions cannot be thoroughly verified merely by mocking `RabbitTemplate` or calling `basicAck` in unit tests.

This lesson belongs to the **Testing** chapter of the RabbitMQ module, guiding controlled failure testing with **Java, Spring Boot, Testcontainers, and Toxiproxy**. It ties together topology (exchanges, queues, bindings), publisher confirms, consumer acknowledgements, retries, dead-lettering, durable queues, load limits, and operation when a component temporarily goes offline.

By the end, you will be able to:

1. Distinguish **application-side network loss**, **controlled listener stop**, **consumer crash**, **stopping the RabbitMQ application**, and **container recreation**.
2. Spin up a RabbitMQ test broker with Testcontainers and run Java/JUnit 5 tests on dynamic ports.
3. Explicitly `stop()` / `start()` a `@RabbitListener` via `RabbitListenerEndpointRegistry`.
4. Prove that **unacked** deliveries can be redelivered after a channel/connection closes.
5. Use Toxiproxy to disrupt TCP connections and verify connection recovery without mistaking timeouts for lost messages.
6. Use `rabbitmqctl stop_app` / `start_app` to test restarting the RabbitMQ application **inside the same container**, verifying previously broker-confirmed persistent messages survive.
7. Write tests with deadlines, cleanup, idempotency, and isolated data so they run stably in CI.

> **Scope:** RabbitMQ **AMQP 0-9-1**, Java Client, and Spring AMQP. On Spring Boot 3.x/4.0–4.1, use `spring-boot-starter-amqp`; starting in Spring Boot 4.2, use `spring-boot-starter-rabbitmq` for classic `RabbitTemplate` / `@RabbitListener`. Single-node tests do not prove multi-node quorum cluster failover.

## 1. Classify Failures Before Writing Tests

| Test | What is affected | What to observe | What not to extrapolate |
| --- | --- | --- | --- |
| Cut TCP path client ↔ RabbitMQ | Publisher/consumer loses connection or stalls on I/O | Timeouts, shutdown/recovery, unreceived confirms, redelivery | Timeout means the broker definitely never received the message |
| `RabbitListenerEndpointRegistry` stops a listener | Stops consuming from **one listener container** | Consumer count drops, backlog grows, resumes after `start()` | Controlled stop equals a process crash |
| Channel closes with unacked deliveries | Broker loses owning consumer/channel | Messages return to queue and can be redelivered | Redelivery means business state didn't commit |
| `rabbitmqctl stop_app` → `start_app` | RabbitMQ application stops/restarts in **same Erlang VM and container** | Connection loss, reconnect, durable/persistent data | Full Docker container recreation/volume disaster was tested |
| Docker container deleted/recreated | Process, filesystem, network identity may change | Provisioning/volume correctness, topology initialization | Data automatically survives without persistent volumes |
| Stop one node in a cluster | Leader election/quorum and routing to other nodes | Replication, availability, reconnect | A single-node Testcontainers broker suffices to prove HA |

Scenario flow diagram:

```mermaid
flowchart TD
    P["Publisher<br/>eventId=E1001"] --> X{{"Exchange"}}
    X --> Q[("Durable queue")]
    Q --> C["Consumer / @RabbitListener"]
    C --> DB[("Database")]
    C -.->|"basic.ack after commit"| Q
    N["Network fault"] -.-> P
    N -.-> C
    S["Stop listener / crash"] -.-> C
    R["Stop/start broker app"] -.-> X
    R -.-> Q
```

**Data safety principle:** the broker can **redeliver** unacked deliveries when a channel/connection closes. If a publisher loses connection before confirm, the publish outcome may be **UNKNOWN** because the broker accepted it yet the confirm never reached the publisher. Hence tests must include **event IDs**, **publisher confirms**, and **consumer idempotency**, rather than merely checking remaining queue counts.

## 2. Preparing Testcontainers Environment and Dependencies

Requirements:

- JDK compatible with Spring Boot, Maven or Gradle, JUnit Jupiter.
- Docker Engine or a container runtime supported by Testcontainers, accessible from test processes and CI.
- Ability to pull RabbitMQ/Toxiproxy images from an allowed registry.
- Use **host and mapped AMQP port** returned by Testcontainers; never hardcode `localhost:5672`.

The examples below illustrate **Spring Boot 4.2.0, Testcontainers Java 2.0.5, Java 17**. This is a reference version set for recognizing the APIs; real projects must choose versions approved by their organization and verify compatibility.

### Maven: Dependencies to Add

Assuming the project already uses `spring-boot-starter-parent` version `4.2.0`:

```xml
<dependencyManagement>
    <dependencies>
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
    <!-- Classic RabbitMQ AMQP 0-9-1 on Spring Boot 4.2+. -->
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
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>testcontainers-toxiproxy</artifactId>
        <scope>test</scope>
    </dependency>

    <!-- Wait for conditions in integration tests instead of fixed sleeps. -->
    <dependency>
        <groupId>org.awaitility</groupId>
        <artifactId>awaitility</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

The snippet above shows **parts to insert into a valid POM**, not a complete `pom.xml`. If the Spring Boot BOM already manages the exact Testcontainers version your project uses, you can use that BOM; verify the dependency tree. **Do not mix 1.x and 2.x modules**:

| Testcontainers 1.x | Testcontainers 2.x |
| --- | --- |
| `org.testcontainers:rabbitmq` | `org.testcontainers:testcontainers-rabbitmq` |
| `org.testcontainers:toxiproxy` | `org.testcontainers:testcontainers-toxiproxy` |
| `org.testcontainers:junit-jupiter` | `org.testcontainers:testcontainers-junit-jupiter` |
| `org.testcontainers.containers.RabbitMQContainer` | `org.testcontainers.rabbitmq.RabbitMQContainer` |
| `org.testcontainers.containers.ToxiproxyContainer` | `org.testcontainers.toxiproxy.ToxiproxyContainer` |

Spring Boot 3.x/4.0–4.1 uses `spring-boot-starter-amqp` for RabbitMQ AMQP 0-9-1. Testcontainers imports must follow **the resolved Testcontainers version**, not a guess from the Spring Boot starter name.

### Equivalent Gradle Configuration

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-rabbitmq'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'

    testImplementation platform(
        'org.testcontainers:testcontainers-bom:2.0.5')
    testImplementation 'org.testcontainers:testcontainers-junit-jupiter'
    testImplementation 'org.testcontainers:testcontainers-rabbitmq'
    testImplementation 'org.testcontainers:testcontainers-toxiproxy'
    testImplementation 'org.awaitility:awaitility'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

Gradle's `plugins` block must use a compatible Spring Boot plugin; the excerpt focuses on dependencies. When using the Spring Boot dependency-management plugin, avoid unintentionally conflicting Testcontainers BOM versions. Verify with:

```bash
./mvnw dependency:tree -Dincludes=org.testcontainers
./gradlew dependencyInsight --dependency testcontainers-rabbitmq \
    --configuration testRuntimeClasspath
```

Run the command matching your build tool; no need to run both Maven and Gradle. On Windows PowerShell, wrappers are usually `.\mvnw.cmd` or `.\gradlew.bat`.

## 3. Common Standard for a Failure Test

Each test should define:

1. **Starting point:** topology exists, queues are clean, connections are ready, and consumers belong strictly to the test.
2. **Unique data:** stable `eventId`, dedicated queue/test namespace, or intentional purge.
3. **Fault injection:** stop listener, close channel, disable proxy, or `stop_app`; specify **when** the fault is injected.
4. **Observation:** queue depth, `unacked`, ACK/NACK, confirm, listener callback, DB/inbox; use bounded polling.
5. **Expectation:** no loss of confirmed events under durability guarantees; redelivery may occur; side effects are not duplicated.
6. **Recovery:** `finally` reopens proxy/listener/broker, deletes test resources, and logs context on assertion failures.

Never use `Thread.sleep(5000)` to assert success. In asynchronous systems, use **bounded waits** (such as Awaitility or `BlockingQueue.poll(timeout)`) with explicit conditions. Wait until the condition holds, or fail cleanly at the deadline with informative messages.

### Sample Topology in the Labs

```text
Exchange:   it.failure.orders.events         (direct)
Routing:    order.created
Queue:      it.failure.orders.created.q      (durable)
Payload:    eventId=E1001, orderId=DH-1001

Producer:
  persistent message
  publisher confirm -> ACK/NACK/UNKNOWN

Consumer:
  idempotent database/inbox
  ACK after commit
  if connection drops before ACK -> redelivery may occur
```

A **durable queue** does not automatically make every message durable. Testing restart survival properly requires considering both **persistent message delivery mode** and **publisher confirms**, then verifying via consumer/broker. Never treat publisher ACK as proof the consumer processed the message.

## 4. Test 1: Stopping and Restarting `@RabbitListener`

This tests a **graceful stop**, not a crash. In Spring AMQP, listeners declared with `@RabbitListener` are managed by `RabbitListenerEndpointRegistry`; each endpoint has an `id` to look up and invoke `stop()`/`start()`.

### Spring Boot Integration Test with Dedicated Listener

Example in an isolated test source, using Testcontainers Java 2.x:

```java
package com.example.rabbit.testing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;

import java.util.UUID;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.AmqpAdmin;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.rabbitmq.RabbitMQContainer;

@Testcontainers
@SpringBootTest(classes = {
        ListenerPauseTest.TestApp.class,
        ListenerPauseTest.TestBeans.class})
class ListenerPauseTest {
    static final String QUEUE = "it.failure.listener.q";

    @Container
    @ServiceConnection
    static final RabbitMQContainer BROKER =
            new RabbitMQContainer("rabbitmq:4.1-management");

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @EnableRabbit
    static class TestApp {
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class TestBeans {
        @Bean
        Queue pauseTestQueue() {
            return QueueBuilder.durable(QUEUE).build();
        }

        @Bean
        ProbeListener probeListener() {
            return new ProbeListener();
        }
    }

    static class ProbeListener {
        private final BlockingQueue<String> seen =
                new LinkedBlockingQueue<>();

        @RabbitListener(
                id = "pause-test-listener",
                queues = ListenerPauseTest.QUEUE)
        public void onMessage(String payload) {
            seen.offer(payload);
        }

        String poll(long timeoutMs) throws InterruptedException {
            return seen.poll(timeoutMs, TimeUnit.MILLISECONDS);
        }
    }

    @Autowired
    RabbitTemplate template;

    @Autowired
    AmqpAdmin admin;

    @Autowired
    ProbeListener probe;

    @Autowired
    RabbitListenerEndpointRegistry registry;

    @Test
    void queuedMessageIsConsumedAfterListenerRestarts()
            throws Exception {

        // Ensure queue exists; test uses a single method.
        admin.declareQueue(QueueBuilder.durable(QUEUE).build());

        var listener = registry.getListenerContainer(
                "pause-test-listener");
        assertNotNull(listener);

        listener.stop(); // waits for graceful stop to complete
        try {
            String eventId = "event-" + UUID.randomUUID();

            // Default exchange routes by queue name.
            template.convertAndSend("", QUEUE, eventId);

            // While listener is stopped, probe receives nothing.
            assertNull(probe.poll(300));

            // Queue retains delivery until a consumer returns.
            listener.start();
            assertEquals(eventId, probe.poll(10_000));
        }
        finally {
            // Do not leave the listener stopped if assertions fail.
            if (!listener.isRunning()) {
                listener.start();
            }
        }
    }
}
```

**Reading the results properly:**

- When the listener is stopped (`stop()`), the broker retains messages in the queue (while the queue and messages persist), and no consumer from this listener receives more.
- When `start()` runs, the consumer re-registers and processes queued messages.
- The test proves **pause/resume and backlog behavior**, not ACK/requeue on consumer crash.

**Attention:** graceful stop normally allows the listener to finish already-prefetched deliveries before stopping. Do not call `stop()` and assume all unacked messages immediately requeue. `forceStop=true` on some listener containers can change behavior for prefetched deliveries, yet still is not equivalent to killing the process. <https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html>

In real multi-replica systems, stopping **one** listener does not stop other replicas from consuming the same queue. To prove backlog is not consumed, the test must ensure **no other consumers exist** on that queue.

## 5. Test 2: Consumer Receives Then Closes Channel Before ACK

A clearer **redelivery** test than graceful stop uses pure RabbitMQ Java Client:

1. Publish a persistent message to a durable queue.
2. Consumer fetches the message with `autoAck=false` and **does not call `basicAck`**.
3. Close the receiving channel; the broker detects the unacked delivery.
4. Open a new channel, receive the message again, and ACK on the new channel.

### JUnit 5 Testcontainers with Java Client

```java
package com.example.rabbit.testing;

import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.rabbitmq.RabbitMQContainer;

@Testcontainers
class UnackedRedeliveryTest {

    @Container
    static final RabbitMQContainer BROKER =
            new RabbitMQContainer("rabbitmq:4.1-management");

    private ConnectionFactory factory() {
        ConnectionFactory f = new ConnectionFactory();
        f.setHost(BROKER.getHost());
        f.setPort(BROKER.getAmqpPort());
        f.setUsername(BROKER.getAdminUsername());
        f.setPassword(BROKER.getAdminPassword());
        return f;
    }

    @Test
    void deliveryIsRedeliveredAfterChannelClosesWithoutAck()
            throws Exception {
        String queue = "it.unacked." + UUID.randomUUID();
        String eventId = "event-5001";

        try (Connection conn = factory().newConnection()) {
            try (Channel producer = conn.createChannel()) {
                producer.queueDeclare(
                        queue, true, false, false, null);
                producer.confirmSelect();
                producer.basicPublish(
                        "", queue, true,
                        MessageProperties.PERSISTENT_TEXT_PLAIN,
                        eventId.getBytes(StandardCharsets.UTF_8));
                producer.waitForConfirmsOrDie(10_000);
            }

            // Receive attempt 1 without ACKing.
            try (Channel firstConsumer = conn.createChannel()) {
                GetResponse first = firstConsumer.basicGet(queue, false);
                assertNotNull(first);
                assertEquals(
                        eventId,
                        new String(first.getBody(),
                                StandardCharsets.UTF_8));
                // Do not call basicAck: try-with-resources closes channel.
            }

            try (Channel secondConsumer = conn.createChannel()) {
                AtomicReference<GetResponse> redelivered =
                        new AtomicReference<>();

                // Avoid fixed sleep; wait for broker to requeue delivery.
                await().atMost(Duration.ofSeconds(10))
                        .pollInterval(Duration.ofMillis(100))
                        .until(() -> {
                            GetResponse candidate =
                                    secondConsumer.basicGet(queue, false);
                            if (candidate != null) {
                                redelivered.set(candidate);
                                return true;
                            }
                            return false;
                        });

                GetResponse second = redelivered.get();
                assertNotNull(second);
                assertTrue(second.getEnvelope().isRedeliver());
                assertEquals(
                        eventId,
                        new String(second.getBody(),
                                StandardCharsets.UTF_8));

                // Delivery tag of attempt 2 belongs to the second channel.
                secondConsumer.basicAck(
                        second.getEnvelope().getDeliveryTag(), false);
            }
        }
    }
}
```

**What was proved:** an unacked delivery is requeued by RabbitMQ upon channel close and can be redelivered. The `redelivered` flag is normally `true` in this scenario; it is solely a broker hint, **not an indicator of whether the database committed**. When the consumer handles the same business event ID a second time, the application must implement **idempotency**.

**Never reuse an old delivery tag to ACK a new delivery:** delivery tags belong to a **channel**. Calling `basicAck` on the wrong channel or ACKing twice can cause the broker to close the channel with `unknown delivery tag`.

## 6. Test 3: Simulating Network Drops with Toxiproxy

To test **network failures between client and broker** specifically, you do not need to stop RabbitMQ. Placing a TCP proxy in the middle allows controlled connection cuts and latency.

```mermaid
flowchart LR
    J["Java/Spring client"] -->|"Mapped host:port"| P["Toxiproxy<br/>toggle/impair link"]
    P -->|"Docker network"| R[("RabbitMQ broker")]
    T["JUnit test"] -. "fault injection" .-> P
```

**Testcontainers Java 2.x** provides `org.testcontainers.toxiproxy.ToxiproxyContainer`. To avoid version mismatches, use `org.testcontainers:testcontainers-toxiproxy` with the Testcontainers 2.x BOM. The `eu.rekawek.toxiproxy` library provides the control client and `Proxy`.

### Setting Up Both Containers on the Same Docker Network

```java
import eu.rekawek.toxiproxy.ToxiproxyClient;
import eu.rekawek.toxiproxy.model.Proxy;
import org.testcontainers.containers.Network;
import org.testcontainers.rabbitmq.RabbitMQContainer;
import org.testcontainers.toxiproxy.ToxiproxyContainer;

// Setup/cleanup pattern; place in @BeforeAll/@AfterAll
// or dedicated lifecycle helper, never copy into production.
Network network = Network.newNetwork();

RabbitMQContainer rabbit = new RabbitMQContainer(
        "rabbitmq:4.1-management")
        .withNetwork(network)
        .withNetworkAliases("rabbitmq-lab");

ToxiproxyContainer toxiproxy = new ToxiproxyContainer(
        "ghcr.io/shopify/toxiproxy:2.12.0")
        .withNetwork(network);

try {
    rabbit.start();
    toxiproxy.start();

    ToxiproxyClient admin = new ToxiproxyClient(
            toxiproxy.getHost(),
            toxiproxy.getControlPort());
    Proxy amqpProxy = admin.createProxy(
            "rabbitmq-amqp",
            "0.0.0.0:8666",
            "rabbitmq-lab:5672");

    String proxiedHost = toxiproxy.getHost();
    int proxiedPort = toxiproxy.getMappedPort(8666);

    // CONFIGURE client to use proxiedHost/proxiedPort,
    // DO NOT connect directly to rabbit.getAmqpPort().

    // After client connects:
    amqpProxy.setEnabled(false); // cut TCP path through proxy

    // Test observes timeouts/disconnects/recovery...
    // (assertions use their own deadlines).

    amqpProxy.setEnabled(true);  // restore link
}
finally {
    toxiproxy.stop();
    rabbit.stop();
    network.close();
}
```

This is a **setup/fault-injection snippet**, not a complete JUnit class. Container reuse and errors occurring after `setEnabled(false)` must be handled inside your test structure. In JUnit, place the **re-enable proxy command** inside `finally` within the test before stopping containers so subsequent tests do not inherit a blocked state.

### What to Verify When the TCP Link Is Cut

1. **Connected consumer:** the connection/channel may report errors after TCP drops or heartbeat timeouts; listener containers recover automatically when connectivity returns if Spring is configured accordingly.
2. **Publisher sending during fault:** calls may throw exceptions, block, or time out depending on timing and socket settings; do not assume one fixed result across every run.
3. **In-flight publisher confirms:** if ACK was not received, record `UNKNOWN`; the broker may have saved the message while the confirm was lost.
4. **Unacked messages:** once the broker detects the old connection is gone, deliveries can be requeued and redelivered; tests must allow time for the broker to detect the drop.
5. **After recovery:** confirm the application processes **new messages** and unfinished events; do not assume auto-recovery automatically retries all interrupted publishes.

**Do not assume `setEnabled(false)` instantly closes every connection:** depending on fault type and proxy behavior, it may take time for client/broker to detect the failure. For more nuanced blackholes or latencies, use `Toxics` (`timeout`, `latency`, `bandwidth`, etc.) and control deadlines separately. See [Testcontainers Toxiproxy module](https://java.testcontainers.org/modules/toxiproxy/).

### Configuring Spring Boot to Route Through the Proxy

With `@DynamicPropertySource`, no production files need edits:

```java
@DynamicPropertySource
static void rabbitProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.rabbitmq.host", toxiproxy::getHost);
    registry.add("spring.rabbitmq.port",
            () -> toxiproxy.getMappedPort(8666));
    registry.add("spring.rabbitmq.username",
            rabbit::getAdminUsername);
    registry.add("spring.rabbitmq.password",
            rabbit::getAdminPassword);
}
```

This snippet **assumes** `rabbit` and `toxiproxy` are initialized static test fields and proxy `8666` is created **before the Spring `ApplicationContext` connects**. If you merely attach `@ServiceConnection` to `RabbitMQContainer`, Spring Boot may connect **directly to RabbitMQ**, bypassing Toxiproxy and rendering proxy cuts ineffective. For network fault tests, always verify the client actually uses the **proxied endpoint**.

**Never test network faults against a production broker**. Toxiproxy is strictly for a controlled test connection; multi-node cluster partitions require specialized environments.

## 7. Test 4: Stopping and Starting the RabbitMQ Application Inside the Same Container

To simulate the broker temporarily stopping AMQP service while **preserving the data directory and container**, use:

```bash
rabbitmqctl stop_app
rabbitmqctl start_app
```

Per RabbitMQ documentation:

- `stop_app` stops the **RabbitMQ application**, keeping the Erlang VM running.
- `start_app` restarts the RabbitMQ application.
- `stop` or `shutdown` terminates the entire Erlang node, so **do not substitute them for `stop_app`** in tests that subsequently invoke `start_app` via `execInContainer`.

### Test Verifying Confirmed Persistent Messages Survive

```java
package com.example.rabbit.testing;

import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.rabbitmq.RabbitMQContainer;

@Testcontainers
class BrokerApplicationRestartTest {
    @Container
    static final RabbitMQContainer BROKER =
            new RabbitMQContainer("rabbitmq:4.1-management");

    private ConnectionFactory factory() {
        ConnectionFactory f = new ConnectionFactory();
        f.setHost(BROKER.getHost());
        f.setPort(BROKER.getAmqpPort());
        f.setUsername(BROKER.getAdminUsername());
        f.setPassword(BROKER.getAdminPassword());
        f.setConnectionTimeout(3_000);
        return f;
    }

    @Test
    void confirmedPersistentMessageSurvivesApplicationRestart()
            throws Exception {
        String queue = "it.restart." + UUID.randomUUID();
        String eventId = "event-R-42";

        try (Connection conn = factory().newConnection();
             Channel ch = conn.createChannel()) {
            ch.queueDeclare(queue, true, false, false, null);
            ch.confirmSelect();
            ch.basicPublish(
                    "", queue, true,
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    eventId.getBytes(StandardCharsets.UTF_8));
            ch.waitForConfirmsOrDie(10_000);
        }

        org.testcontainers.containers.Container.ExecResult stopped =
                BROKER.execInContainer("rabbitmqctl", "stop_app");
        assertEquals(0, stopped.getExitCode(), stopped.getStderr());

        try {
            // Broker is not serving AMQP; do not publish further
            // over the old connection and infer success.
        }
        finally {
            org.testcontainers.containers.Container.ExecResult started =
                    BROKER.execInContainer("rabbitmqctl", "start_app");
            assertEquals(0, started.getExitCode(), started.getStderr());
        }

        await().atMost(Duration.ofSeconds(45))
                .pollInterval(Duration.ofMillis(500))
                .until(() -> {
                    try (Connection c = factory().newConnection()) {
                        return c.isOpen();
                    }
                    catch (Exception notReadyYet) {
                        return false;
                    }
                });

        try (Connection conn = factory().newConnection();
             Channel ch = conn.createChannel()) {
            // Do not redeclare the queue and mask topology loss.
            GetResponse received = ch.basicGet(queue, false);
            assertNotNull(received,
                    "Confirmed message must remain after stop/start_app");
            assertEquals(
                    eventId,
                    new String(received.getBody(),
                            StandardCharsets.UTF_8));
            ch.basicAck(
                    received.getEnvelope().getDeliveryTag(), false);
        }
    }
}
```

**Note when copying the example:** `org.testcontainers.junit.jupiter.Container` is the JUnit lifecycle annotation, whereas `org.testcontainers.containers.Container` is the **interface** containing `ExecResult`. The Java code above intentionally uses the fully qualified `org.testcontainers.containers.Container.ExecResult` to avoid import collisions between identically named types. You do not need to import that interface if referencing `ExecResult` by full name.

**Distinguishing test levels:**

- This test **stops and restarts the RabbitMQ application inside the same container**; it verifies behavior across a broker app outage. It **does not** test replacing containers/volumes or changing node identity.
- `rabbit.stop(); rabbit.start();` in Testcontainers may recreate the Docker container with a different volume/configuration. **Do not treat data loss in a brand-new container as a RabbitMQ durability bug**, unless the test intentionally mounts a persistent volume with the same node identity and recovery procedure.
- Durable/persistent messages confirmed before the fault are the proper prerequisite for testing restart survival. **Unconfirmed** messages must still be treated as uncertain by the publisher.
- To test full process crashes/rescheduling or cluster failover, dedicated infrastructure tests with persistent storage, multiple nodes, and readiness checks are required.

### Checking Broker Readiness After Restart

Seeing container `isRunning()` is not enough: the Erlang VM may be up while the RabbitMQ application is not yet serving AMQP connections. Tests should wait by **opening a new AMQP connection and confirming it succeeds** as in the example, or via an appropriate health check.

## 8. Measuring Redelivery and Reliability via Idempotency

Suppose the consumer processes `OrderCreated(eventId=E1001)`, commits to the database, and loses the connection before ACKing. After recovery, RabbitMQ may resend **the same event ID** with a **new delivery tag**.

```mermaid
sequenceDiagram
    autonumber
    participant R as RabbitMQ
    participant L as Billing Listener
    participant DB as Billing DB + Inbox
    R->>L: Deliver eventId=E1001 / tag=5
    L->>DB: Commit invoice and inbox(E1001)
    L--xR: ACK lost on disconnect
    R->>L: Redelivery E1001 / tag=1 on new channel
    L->>DB: inbox(E1001) already exists, skip creating new invoice
    L->>R: ACK tag=1
```

**A testable data model**:

```sql
CREATE TABLE processed_events (
    event_id VARCHAR(150) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE invoices (
    invoice_id VARCHAR(150) PRIMARY KEY,
    event_id VARCHAR(150) NOT NULL UNIQUE,
    order_id VARCHAR(150) NOT NULL
);
```

Inside the **same DB transaction**, claim `eventId` via unique constraint and insert the invoice if not yet processed; if it already exists, treat the delivery as a duplicate and ACK safely. Never perform a separate `SELECT` then `INSERT` without a unique constraint, because two consumers can both read "not present".

| Scenario | What tests must assert | Must not be used as proof |
| --- | --- | --- |
| Consumer receives and ACKs normally | Invoices has one record, queue has no remaining delivery | A single `received` log line |
| Consumer committed DB yet ACK never arrived | Invoices still has one record after redelivery | `redelivered=true` guaranteeing any DB state |
| Publisher confirm lost | Event may be resent, consumer creates no duplicate | Publisher timeout meaning publish definitely failed |
| Replay after restart | Each eventId processed at most once in **side effects** | Total RabbitMQ deliveries equaling event count |

With consumers using `@RabbitListener`, never ACK before DB commit. With Spring `AcknowledgeMode.AUTO`, the container acknowledges based on listener return; with `MANUAL`, the application must ACK/NACK with the **exact delivery tag/channel** after processing. Tests must specify clearly which acknowledgement mode is active.

## 9. Testing Publisher Confirms on Connection Loss

If a producer sends `E1002` and the TCP link is cut before receiving confirm:

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher
    participant R as RabbitMQ
    P->>R: basic.publish(E1002)
    R->>R: May have written persistent message
    R--xP: confirm ACK lost during network fault
    Note over P: Deadline expires: UNKNOWN
    P->>P: Keep eventId in outbox
    P->>R: Retry E1002 after recovery
    Note over R: Two physical deliveries may exist
```

In Spring Boot, configure:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Create a **dedicated `CorrelationData` per attempt**, await `getFuture()` with a deadline, check `getReturn()` if confirm ACKs, and persist `eventId` durably in an outbox. In fault-injection tests:

1. Send an event while the connection is active.
2. Cut the link with Toxiproxy in the pre-confirm window (hard to time precisely in a simple test; can be repeated under controlled latency conditions).
3. If no confirm arrives by the deadline, mark `UNKNOWN`; **do not delete the outbox row**.
4. After recovery, retry the same `eventId` with a new `attemptId`.
5. Assert idempotent consumer logic produces no duplicate side effects even if RabbitMQ delivers twice.

**Never write a flaky test demanding "the confirm ACK must always be lost" on every run.** Socket-level network faults involve race conditions. To deterministically test "confirm lost" in a publisher state machine, use a **stub/fake confirm future** in unit tests; save broker integration tests for real properties like reconnects, routing, returns, and post-fault recovery.

## 10. Failure Test Matrix Needed in Projects

| Failure | How to inject fault | Appropriate expectation | Additional checks |
| --- | --- | --- | --- |
| Controlled listener stop | `registry.getListenerContainer(id).stop()` | New messages stay in queue; listener receives after `start()` | No other consumers; queue depth |
| Channel closed while unacked | `basicGet(..., false)` then `channel.close()` | Message redelivered on another channel | New tag, ACK on right channel |
| Consumer process dies between DB and ACK | Kill test process or simulate at service layer | Redelivery and duplicate physical deliveries possible | DB inbox/unique event ID |
| Client loses TCP | Toxiproxy disable proxy/timeout toxic | Connection errors, recovers after re-enable | Recovery latency, unacked, in-flight |
| Publisher confirm lost | Cut link during publish or fake confirm | Timeout **UNKNOWN**, event stays in outbox | Retry same event ID |
| Broker app stops then starts | `stop_app`/`start_app` | Client reconnects; confirmed persistent messages survive if broker data preserved | Health check, topology, consumers |
| Container deleted/recreated | Testcontainer lifecycle with explicit volume config | Depends on test storage/provisioning | Node identity and persistence |
| Quorum queue loses leader | Multi-node cluster test, stop leader | Continues serving only while majority/leader can be elected | Cannot conclude from one `RabbitMQContainer` |
| Queue has no DLX on NACK false | `basicNack(tag, false, false)` | Message may be dropped, does not auto-enter DLQ | DLX config, routing, alerts |
| Unbounded retries on broker outage | Worker retries without backoff | Risk of overload and many duplicates | Backoff, jitter, rate limit, circuit breaker |

### Metrics and Logs to Collect

- Disconnect counts, reconnect/recovery duration, heartbeat timeouts.
- `ready` and `unacked` message counts, publish/confirm/return rates, NACKs, redeliveries.
- Publisher confirm latency, count and oldest age of `UNKNOWN` outbox records.
- Consumer processing latency, duplicate business event ID hits, and DLQ rate.
- Queue depth before/after listener stop, broker restart, and backlog drain time.

Logs should include `eventId`, `attemptId`, queue/exchange names, timestamp, fault type, confirm status, and processing outcome. Never place sensitive payloads in logs and never use event ID as a **metric label** causing high cardinality.

## 11. Principles to Avoid Flaky CI Tests

1. **Use unique queue/event names:** use `UUID` or per-test namespaces. Never purge queues with active consumers from other tests.
2. **Keep lifecycles aligned:** Testcontainers `@Container static` shares a container across a test class; Spring `ApplicationContext` caching can outlive a container if configuration is inconsistent.
3. **Never mix direct and Toxiproxy host/ports:** every connection of the application under fault test must traverse the **configured proxy**.
4. **Wait on conditions:** verify a new AMQP connection succeeds, the event appears in a queue, or a probe receives the event; do not rely on a single `sleep`.
5. **Enforce maximum timeouts:** if the broker fails to recover, tests fail with diagnostic details instead of hanging forever.
6. **Restore inside `finally`:** re-enable proxies and restart listeners/brokers to minimize spillover to other tests.
7. **Do not parallelize tests mutating the same broker:** `stop_app` affects all clients in the container; isolate containers or run sequentially.
8. **Scope fault injection:** run network faults/broker outages strictly in isolated Testcontainers/lab environments. Never run `stop_app` on a production broker.
9. **Collect test artifacts:** broker logs, test reports, fault timestamps, queue metric snapshots, and recovery state.
10. **Separate testing tiers:** test state machine/UNKNOWN logic with deterministic fakes; broker integration tests use real faults while accepting non-deterministic outcomes within defined bounds.

### Running Integration Tests

```bash
# Maven: classes suffixed with Test.java (Surefire default)
./mvnw test
./mvnw -Dtest=ListenerPauseTest test
./mvnw -Dtest=UnackedRedeliveryTest test
./mvnw -Dtest=BrokerApplicationRestartTest test

# Gradle: if the project uses Gradle instead of Maven
./gradlew test --tests '*ListenerPauseTest'
```

On Windows PowerShell, use `.\mvnw.cmd` and `.\gradlew.bat`. Testcontainers requires a running Docker/container runtime; no external RabbitMQ broker running on a fixed port is required.

## 12. Hands-On Exercises

**Exercise 1 — Stop listener:** run `ListenerPauseTest`, record `consumer count` and `ready` message count while the listener is stopped, then verify the event is consumed after restarting.

**Exercise 2 — Unacked redelivery:** run `UnackedRedeliveryTest`, inspect the tag of the first and second deliveries; explain why the old tag cannot be ACKed on the new channel.

**Exercise 3 — Interrupted TCP link:** place Toxiproxy between Java Client and RabbitMQ; disable the proxy, record errors or timeouts, re-enable it, and verify a new connection can publish/consume.

**Exercise 4 — Latency/toxics:** add latency and jitter in Toxiproxy and measure publisher confirm latency; demonstrate that timeouts must reflect SLAs and do not imply lost messages.

**Exercise 5 — Broker app restart:** run `BrokerApplicationRestartTest`, verify the broker application stops, starts, and confirmed persistent messages persist.

**Exercise 6 — Container recreation:** use dedicated test containers with and without persistent volumes to distinguish data loss caused by test lifecycle from data loss caused by RabbitMQ; never treat this as a replacement for cluster failover testing.

**Exercise 7 — Crash after DB commit:** add a lab DB and unique `eventId` inbox, simulate consumer disconnect before ACK, and verify the side effect still occurs only once after redelivery.

**Exercise 8 — UNKNOWN confirms:** write a unit test with a fake expired confirm future verifying the event remains in the outbox; run an integration test cutting the network to record actual outcomes without asserting a single race outcome.

**Exercise 9 — DLQ:** create a queue with a dead-letter exchange, have the consumer call `basicNack(tag, false, false)`, and assert the message enters the DLQ; repeat without a DLX to distinguish configuration errors.

**Exercise 10 — CI scenario:** run two separate test classes with intentional parallel execution enabled; fix queue namespaces, test isolation, and Spring context lifecycles so both remain stable.

### Completion Checklist

- [ ] Distinguish graceful listener stop, channel close, TCP failure, RabbitMQ `stop_app`, and container recreation.
- [ ] Spin up RabbitMQ Testcontainers using dynamic host/mapped port.
- [ ] Pause/resume `@RabbitListener` via `RabbitListenerEndpointRegistry`.
- [ ] Verify unacked messages can redeliver after channel closure.
- [ ] Test network faults with Toxiproxy ensuring Spring/Java endpoints truly traverse the proxy.
- [ ] Test `stop_app/start_app` and **confirmed** persistent messages inside the same container.
- [ ] Never infer from publisher timeout that the broker definitely did not receive the message.
- [ ] Verify idempotent side effects using event IDs and unique constraints.
- [ ] Use deadlines, assertions on real state, and `finally` cleanup.
- [ ] Never affect production brokers or shared CI brokers outside test scope.

## Self-Check Questions

1. Why isn't `RabbitListenerEndpointRegistry.stop()` equivalent to killing the consumer process?
2. If you stop one listener while another replica shares the same queue, where do new messages go?
3. Why can unacked messages redeliver after a channel closes?
4. Do delivery tags before and after reconnect retain the same meaning?
5. Why must Toxiproxy sit **between** the Java/Spring client and RabbitMQ instead of merely running a proxy container while the client connects straight to the broker?
6. When network drops after publish but before confirm, why is the right state usually `UNKNOWN`?
7. How does `rabbitmqctl stop_app` differ from `rabbitmqctl stop` and `Docker container stop/start`?
8. What roles do durable queues, persistent messages, and publisher confirms play when testing broker restarts?
9. How do you prove an event can redeliver multiple times yet an invoice is created only once?
10. Why can't a single-node `RabbitMQContainer` verify Raft quorum failover?
11. Why shouldn't an integration test mandate "confirm ACK must be lost" at an imprecisely controlled race moment?
12. What must be cleaned up inside `finally` in a fault-injection test?

## References

- [RabbitMQ — Reliability Guide: network, confirms and redelivery](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — rabbitmqctl: stop_app, start_app and stop](https://www.rabbitmq.com/docs/man/rabbitmqctl.8)
- [Spring AMQP — Container Management: start/stop listener](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html)
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Testcontainers for Java — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/)
- [Testcontainers for Java — Toxiproxy Module](https://java.testcontainers.org/modules/toxiproxy/)
- [Testcontainers for Java — JUnit Jupiter Extension](https://java.testcontainers.org/test_framework_integration/junit_5/)
- [Spring Boot — Testcontainers and @ServiceConnection](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html)
- [Spring Boot — RabbitMQ AMQP 0-9-1 Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
