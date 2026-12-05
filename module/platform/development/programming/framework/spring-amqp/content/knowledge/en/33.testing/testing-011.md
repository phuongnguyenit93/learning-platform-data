# Simulating Duplicates, Connection Drops, and Consumer Restarts

> **Chapter:** Testing  
> **Module:** SPRING_AMQP — learn RabbitMQ integration with Spring AMQP via `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings; practice message routing, acknowledgements, retries, dead-lettering, transactions, and observability to build reliable asynchronous processing.
>
> **Hands-on goal:** Test the system under adverse conditions: producer publishes duplicate events; channel/connection closes while a consumer is mid-processing; the application stops and restarts a listener; and the database commits yet the broker never receives the ACK. Focus on **business outcomes**, not merely handler invocation counts.

## 1. What Must Be Proven

After this lesson, you will be able to:

1. Distinguish **duplicate publish**, **broker redelivery**, **in-listener retry**, and **DLQ replay**.
2. Design integration tests using **JUnit 5, Spring Boot Test, RabbitMQ Testcontainers, PostgreSQL Testcontainers, and Awaitility**.
3. Test idempotent consumers via an `eventId` key and database transactions; observe an event delivered multiple times producing **only one side effect**.
4. Stop and restart a `@RabbitListener` via `RabbitListenerEndpointRegistry` without shutting down the entire Spring context.
5. Simulate connection drops using `CachingConnectionFactory.resetConnection()` and distinguish it from a real broker outage.
6. Intentionally create the **DB commit succeeded, AMQP ACK lost** window, verify redelivery, and prevent duplicate processing.
7. Use retry/DLX/DLQ, publisher confirms, metrics, and fault injection to evaluate application recovery.
8. Write stable assertions for asynchronous applications, avoiding `Thread.sleep`, flaky tests, and false claims about exactly-once.

### 1.1. Difference Between "a Message" and "an Event"

| Concept | Example | Testing Implication |
|---|---|---|
| **Business event** | `OrderCreated(eventId=E100)` | Stable `eventId` key; one event can have multiple publish attempts |
| **Publish attempt** | Producer tries sending E100 attempt 1, attempt 2 | Two physical messages can carry the exact same `eventId` |
| **Delivery** | RabbitMQ delivers E100 to listener | Each delivery has a `deliveryTag` scoped to the **current channel** |
| **Redelivery** | Unacked message is re-delivered by broker | May have `redelivered=true`; tag and consumer can differ from first try |
| **Handler attempt** | Spring Retry re-invokes callback | Increases handler execution count **without** an extra broker delivery |
| **Business effect** | Insert one record or update balance | Outcome must match the business contract's exact count |

A strong test does not just assert "the listener ran"—it asks: **After duplicate messages and connection drops, are the DB state, outbox, downstream state, and remaining messages all accurate?**

## 2. At-Least-Once Nature and Failure Windows

With consumer acknowledgements after processing, RabbitMQ can redeliver a delivery if the channel/connection disappears before the broker records the ACK. RabbitMQ has no knowledge of whether an external database transaction committed.

```mermaid
sequenceDiagram
    participant P as Producer
    participant Q as RabbitMQ Queue
    participant C as Spring @RabbitListener
    participant D as PostgreSQL
    P->>Q: Publish E100
    Q->>C: Deliver E100 (tag=7)
    C->>D: BEGIN; apply E100; COMMIT
    D-->>C: Commit succeeded
    Note over C,Q: Connection cut before basic.ack
    Q-->>Q: Unacked delivery is requeued
    Q->>C: Redeliver E100 (new tag)
    C->>D: Check processed_events(E100)
    D-->>C: Already processed: skip duplicate side effect
    C-->>Q: ACK new delivery
```

### 2.1. Failure Timing Matrix

| Timing of Fault | DB State | Broker ACK State | What Can Happen After Recovery |
|---|---|---|---|
| Before listener starts processing | Unchanged | Delivery may not exist yet or is outstanding | Broker continues delivering/redelivering the message |
| Inside transaction before commit | Transaction rolls back cleanly on error | Not ACKed | Redelivery can reprocess cleanly from scratch |
| **After DB commit, before broker ACK** | **Committed** | **ACK not recorded** | **Redelivery: idempotency required** |
| After broker recorded ACK | Committed if app is designed properly | ACK succeeded | Broker won't redeliver that delivery; another producer may still republish the same event |
| During producer send before confirm | Source DB may have committed | Unrelated to consumer ACK | Publish outcome **UNKNOWN**; producer retry can create duplicates |

Conclusion: **Never verify exactly-once solely via RabbitMQ acknowledgements.** For side effects in a single database, **effectively-once** can be achieved via unique event IDs + transactions; for external APIs outside the DB, you need target-system idempotency keys, outbox/sagas, or reconciliation.

### 2.2. Three Tests Commonly Conflated into One

1. **Duplicate test:** deliberately publish the same `eventId` twice; verify the business effect equals one.
2. **Listener restart test:** stop/start listener; queue buffers messages while listener is stopped, then resumes delivery. Does not automatically produce redelivery if the message was **never delivered yet**.
3. **Connection/ACK-window test:** close the connection **while a delivery is unacked**, especially after DB commit; verify broker redelivery and consumer deduplication.

Run all three tests independently to know what each actually proves. Stopping a container only after all messages have already been ACKed **does not test redelivery**.

## 3. Testing Strategy: From Unit Tests to Failure Injection

| Level | Tools | Tests Well | Cannot Test Thoroughly |
|---|---|---|---|
| Unit | JUnit 5, Mockito | Idempotency keys, exception classification, retry/recoverer branches | Real acks, dropped connections, broker routing |
| Listener slice | `spring-rabbit-test`, `@RabbitListenerTest`, `TestRabbitTemplate` | Listener parameters/callbacks, spy/capture, handler logic | Real broker, networking, real DLX/confirms |
| Integration | Spring Boot Test + RabbitMQ + DB Testcontainers | Publish/routing, redelivery, transactions, consumer restarts | Cluster HA, production network, broker disk failure |
| Fault injection | Network proxy drops, connection aborts, dedicated broker restarts | Diverse failure windows and recovery | Does not simulate every infrastructure outage |
| Staging / resilience | Multiple replicas, broker cluster, bounded chaos engineering | Failover, network partitions, high load, queue replication | Does not replace application-level business contract tests |

**`TestRabbitTemplate`** invokes listeners directly without a broker. It is useful for logic tests, yet **cannot prove** how RabbitMQ requeues/redelivers, how durable queues behave, or how Spring containers reconnect. Therefore, core tests in this lesson use a **real broker in Testcontainers**.

### 3.1. Clear Passing Criteria

For example, a duplicate test passes when:

- The handler receives the same `eventId` at least **twice** per the designed scenario.
- The database stores exactly **one** processed marker for that `eventId`.
- The business side effect increments only **once**.
- No message remains "stuck" due to bad ACKs; the listener still processes fresh messages afterward.

If you assert `appliedCount == 1` immediately after publishing, the test can pass **before the second duplicate is even delivered**. Wait for signals confirming both deliveries were handled before concluding.

## 4. Setting Up Spring Boot and Testcontainers

The Java examples below use **Spring Boot 3.5.x, Spring AMQP 3.x, JUnit Jupiter**, a Boot-BOM-managed Testcontainers version, and PostgreSQL. They show a fixture layout you can assemble into a test project; place each class in its **own matching Java file, under an appropriate package/imports**. Do not mash classes with distinct roles into one file indiscriminately.

### 4.1. Maven Dependencies

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-jdbc</artifactId>
    </dependency>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>rabbitmq</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>postgresql</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.awaitility</groupId>
        <artifactId>awaitility</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Examples use Testcontainers **1.x** coordinates typically managed by Spring Boot 3.5; in Testcontainers 2.x, module/artifact names may differ. **Never mix major versions** or paste random Testcontainers versions into a BOM-managed project. A working Docker/container engine is required in CI.

### 4.2. Starting Isolated RabbitMQ and PostgreSQL for Tests

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
class OrderMessagingIntegrationTest {
    @Container
    static final RabbitMQContainer RABBIT =
        new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:4.1-management")
        );

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void testProperties(DynamicPropertyRegistry props) {
        props.add("spring.rabbitmq.host", RABBIT::getHost);
        props.add("spring.rabbitmq.port", RABBIT::getAmqpPort);
        props.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        props.add("spring.datasource.username", POSTGRES::getUsername);
        props.add("spring.datasource.password", POSTGRES::getPassword);
        props.add("spring.sql.init.mode", () -> "always");
        props.add("spring.rabbitmq.listener.simple.concurrency", () -> 1);
        props.add("spring.rabbitmq.listener.simple.prefetch", () -> 1);
    }

    @Test
    void contextLoads() {
        // Real tests will be added in sections 8–11.
    }
}
```

This is a **test skeleton**, not the complete final class. When assembling the example project, add the `@Autowired` fields and test methods from later sections **into this same test class** rather than duplicating identical static containers across many test classes unnecessarily.

`RabbitMQContainer` maps the AMQP port to a **dynamic host port**; read it via `getAmqpPort()`. Never hardcode `localhost:5672` because CI and Docker Desktop assign varying ports. PostgreSQL likewise uses `getJdbcUrl()` from its container.

**Environment note:** with newer images or test libraries, verify image compatibility with your Testcontainers version. Pin images for reproducible runs and upgrade intentionally. Never depend on a production broker or shared account/vhost for integration tests.

### 4.3. Sample Application and RabbitMQ Topology

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OrderTestingApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderTestingApplication.class, args);
    }
}
```

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

final class Routes {
    static final String EXCHANGE = "test.orders.x";
    static final String KEY = "order.created";
    static final String WORK = "test.orders.work.q";
    static final String DLX = "test.orders.dead.x";
    static final String DEAD_KEY = "order.failed";
    static final String DLQ = "test.orders.dead.q";
    private Routes() {}
}

@Configuration
class MessagingTopology {
    @Bean
    Declarables declaredTopology() {
        DirectExchange workX =
            new DirectExchange(Routes.EXCHANGE, true, false);
        DirectExchange deadX =
            new DirectExchange(Routes.DLX, true, false);
        Queue workQ = QueueBuilder.durable(Routes.WORK)
            .deadLetterExchange(Routes.DLX)
            .deadLetterRoutingKey(Routes.DEAD_KEY)
            .build();
        Queue deadQ = QueueBuilder.durable(Routes.DLQ).build();

        return new Declarables(
            workX, deadX, workQ, deadQ,
            BindingBuilder.bind(workQ).to(workX).with(Routes.KEY),
            BindingBuilder.bind(deadQ).to(deadX).with(Routes.DEAD_KEY)
        );
    }
}
```

Durable queues and persistent messages make broker restart/persistence tests meaningful, yet **do not make every configuration replicated/HA**. A single-node classic queue behaves differently from a clustered quorum queue. A Testcontainers broker verifies single-node behavior, not cluster failover.

### 4.4. Schema for the Idempotent Consumer

Create `src/test/resources/schema.sql` (PostgreSQL example):

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(80) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE order_effects (
    order_id VARCHAR(80) PRIMARY KEY,
    applied_count INTEGER NOT NULL DEFAULT 0
);
```

These two tables suffice to verify that `eventId=E100` is applied at most once by logical consumer `order-projection`. Never rely solely on an in-JVM `ConcurrentHashMap` or counter for deduplication: pod/consumer restarts wipe memory, and two replicas can process concurrently. A database unique constraint is a far more reliable barrier.

## 5. Idempotent Consumer: Side Effect and Marker in One Transaction

### 5.1. Event-Processing Service

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderProjectionService {
    private final JdbcTemplate jdbc;

    public OrderProjectionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void apply(String eventId, String orderId) {
        int inserted = jdbc.update(
            """
            INSERT INTO processed_events(consumer_name, event_id)
            VALUES (?, ?)
            ON CONFLICT DO NOTHING
            """,
            "order-projection", eventId
        );

        if (inserted == 0) {
            return; // Already committed this event earlier.
        }

        jdbc.update(
            """
            INSERT INTO order_effects(order_id, applied_count)
            VALUES (?, 1)
            ON CONFLICT (order_id)
              DO UPDATE SET applied_count =
                  order_effects.applied_count + 1
            """,
            orderId
        );
    }
}
```

This implements **single-database deduplication**. If the handler processes the same `eventId` a second time, the unique key makes `inserted=0` and skips incrementing `applied_count`. Both the marker and the `order_effects` update must commit/roll back inside the **same transaction**.

**Why separate the service from the listener?** Because `@Transactional` works via a Spring proxy: calling a separate service bean ensures the transaction commits **before** the listener returns to the container for ACK. Calling a `@Transactional` method on the same bean (`self-invocation`) bypasses the proxy.

### 5.2. Recording Delivery Attempts to Prevent Early Test Passes

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.stereotype.Component;

@Component
public class DeliveryRecorder {
    private final ConcurrentMap<String, AtomicInteger> attempts =
        new ConcurrentHashMap<>();
    private final ConcurrentMap<String, AtomicInteger> completed =
        new ConcurrentHashMap<>();
    private final ConcurrentMap<String, Boolean> redelivered =
        new ConcurrentHashMap<>();

    public void received(String eventId, boolean wasRedelivered) {
        attempts.computeIfAbsent(eventId, ignored -> new AtomicInteger())
            .incrementAndGet();
        if (wasRedelivered) {
            redelivered.put(eventId, true);
        }
    }

    public void completed(String eventId) {
        completed.computeIfAbsent(eventId, ignored -> new AtomicInteger())
            .incrementAndGet();
    }

    public int attempts(String id) {
        AtomicInteger counter = attempts.get(id);
        return counter == null ? 0 : counter.get();
    }

    public int completedAttempts(String id) {
        AtomicInteger counter = completed.get(id);
        return counter == null ? 0 : counter.get();
    }

    public boolean sawRedelivery(String id) {
        return Boolean.TRUE.equals(redelivered.get(id));
    }
}
```

In this exercise, `DeliveryRecorder` supports assertions within **one JVM** using randomized eventIds and sequential tests. In production, use Micrometer/structured logs and DB audits; never rely on JVM counters to prove data durability or perform idempotency.

### 5.3. Test-Only Fault-Injection Hook

We need to simulate a failure **after `OrderProjectionService.apply()` returns and the DB commits**, yet before the container sends AUTO-ACK. Define an extension interface so connection-breaking code never enters business logic:

```java
import com.rabbitmq.client.Channel;

@FunctionalInterface
public interface AfterCommitHook {
    void afterCommit(String eventId, Channel deliveryChannel);
}
```

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ProductionHookConfig {
    @Bean
    AfterCommitHook noopAfterCommitHook() {
        return (eventId, channel) -> { };
    }
}
```

The default bean is a no-op. In the section 11 integration test, `@TestConfiguration` supplies a `@Primary` bean to **cut the connection exactly once**. This creates a clean test seam, keeping randomness and `Thread.sleep` out of main code.

### 5.4. Listener Receiving Messages and Returning for Container ACK

```java
import com.rabbitmq.client.Channel;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.support.AmqpRejectAndDontRequeueException;
import org.springframework.stereotype.Component;

@Component
public class OrderEventsListener {
    private final OrderProjectionService service;
    private final DeliveryRecorder recorder;
    private final AfterCommitHook hook;

    public OrderEventsListener(
        OrderProjectionService service,
        DeliveryRecorder recorder,
        AfterCommitHook hook
    ) {
        this.service = service;
        this.recorder = recorder;
        this.hook = hook;
    }

    @RabbitListener(
        id = "order.events.listener",
        queues = Routes.WORK,
        containerFactory = "orderListenerFactory"
    )
    public void onMessage(Message raw, Channel channel) {
        String text = new String(raw.getBody(), StandardCharsets.UTF_8);
        String[] parts = text.split("\\|", 2); // "eventId|orderId"
        if (parts.length != 2 || parts[0].isBlank()
            || parts[1].isBlank()) {
            throw new AmqpRejectAndDontRequeueException(
                "Invalid eventId|orderId payload"
            );
        }

        String eventId = parts[0];
        String orderId = parts[1];
        recorder.received(
            eventId, raw.getMessageProperties().isRedelivered()
        );

        service.apply(eventId, orderId); // DB commits before return
        recorder.completed(eventId);

        // Test may close the connection here; AUTO-ACK runs after
        // the listener returns cleanly per container policy.
        hook.afterCommit(eventId, channel);
    }
}
```

This uses the listener container's `AcknowledgeMode.AUTO`: Spring ACKs on normal return and applies error policy when exceptions are thrown. It does **not** manually call `channel.basicAck`, avoiding double-acks.

When the test deliberately closes the channel/connection in the hook, the listener/container may log channel-shutdown or ACK errors; the broker then considers requeueing unacked deliveries. In-place retry is **not enabled** here so broker deliveries are easy to count.

### 5.5. One Consumer, `prefetch=1` for Reproducible Experiments

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderListenerConfiguration {
    @Bean("orderListenerFactory")
    SimpleRabbitListenerContainerFactory orderListenerFactory(
        ConnectionFactory connectionFactory
    ) {
        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(1);
        factory.setMaxConcurrentConsumers(1);
        factory.setPrefetchCount(1);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

Because we need to observe the relationship between deliveries and ACKs, this example deliberately uses **one consumer / `prefetch=1`**. That is not an optimal throughput setting for production. `defaultRequeueRejected(false)` keeps poison messages out of infinite requeue loops, and the topology's DLX/DLQ captures rejected messages. Connection/channel drops losing unacked deliveries can still cause redelivery **even with `defaultRequeueRejected=false`**.

## 6. Test Infrastructure: Observing DB and Publishing Events with Stable IDs

Add these dependencies and helpers to `OrderMessagingIntegrationTest`:

```java
@Autowired
RabbitTemplate rabbit;

@Autowired
JdbcTemplate jdbc;

@Autowired
DeliveryRecorder recorder;

@Autowired
RabbitListenerEndpointRegistry listenerRegistry;

@Autowired
CachingConnectionFactory connectionFactory;

@Autowired
AbortOnceHook abortOnceHook; // Bean exists only via @TestConfiguration.

private void publish(String eventId, String orderId) {
    rabbit.convertAndSend(
        Routes.EXCHANGE,
        Routes.KEY,
        eventId + "|" + orderId,
        message -> {
            message.getMessageProperties().setMessageId(eventId);
            message.getMessageProperties().setHeader("event-id", eventId);
            message.getMessageProperties().setDeliveryMode(
                MessageDeliveryMode.PERSISTENT
            );
            return message;
        }
    );
}

private int appliedCount(String orderId) {
    return jdbc.queryForObject(
        """
        SELECT COALESCE(
            (SELECT applied_count
             FROM order_effects WHERE order_id = ?),
            0
        )
        """,
        Integer.class,
        orderId
    );
}
```

This is a **fragment inside the test class** (not a standalone compilable file). Matching imports: `RabbitTemplate`, `JdbcTemplate`, `DeliveryRecorder`, `RabbitListenerEndpointRegistry`, `CachingConnectionFactory`, `MessageDeliveryMode`, and `@Autowired`.

Each test generates fresh `UUID`s for `eventId` and `orderId`. That avoids cleaning another test's rows and keeps assertions safe from leftover messages. For parallel execution, add queue/consumer isolation or give each test its own vhost/container.

## 7. Test-Only Fault Hook: Cutting the Connection After DB Commit

### 7.1. Controlled Single Connection Abort

```java
import com.rabbitmq.client.Channel;
import java.util.concurrent.atomic.AtomicReference;

public final class AbortOnceHook implements AfterCommitHook {
    private final AtomicReference<String> armedEvent =
        new AtomicReference<>();

    public void arm(String eventId) {
        armedEvent.set(eventId);
    }

    @Override
    public void afterCommit(String eventId, Channel channel) {
        if (armedEvent.compareAndSet(eventId, null)) {
            // TEST-ONLY. Aborts the connection owning the delivery
            // after the DB transaction commits, before container ACK.
            channel.getConnection().abort();
        }
    }
}
```

`Connection.abort()` on the RabbitMQ Java client drops the connection without waiting for a graceful close. This tears down all channels on that connection, including unacked deliveries. On subsequent redelivery, the hook has already disarmed itself via compare-and-set so the consumer ACKs cleanly.

**Simulation scope:** this simulates **one application connection failing**, not a real RabbitMQ node restart. In Spring AMQP, a single `CachingConnectionFactory` may be shared between publisher and consumer; aborting it affects other operations on that connection. Therefore, use it only inside isolated test fixtures—never alongside production workloads.

### 7.2. Overriding the Hook with `@TestConfiguration`

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration
class ChaosHookTestConfiguration {
    @Bean
    @Primary
    AbortOnceHook abortOnceHook() {
        return new AbortOnceHook();
    }
}
```

Add `@Import(ChaosHookTestConfiguration.class)` to `OrderMessagingIntegrationTest`. `AbortOnceHook` is `@Primary`, so the listener receives it instead of `noopAfterCommitHook`; tests `@Autowired AbortOnceHook` to arm the fault for a specific event.

### 7.3. Keep Fault Hooks Out of Production Initialization

Never write "randomly drop connections with probability X" inside production services just for testing. Fault-injection seams should be gated to test profiles, `@TestConfiguration`, or approved chaos environments. In production, the no-op bean keeps the listener running normally.

## 8. Test 1 — Duplicate Publish: Same eventId, Only One Side Effect

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;

@Test
void duplicatePublishIsIdempotent() {
    String eventId = "evt-" + UUID.randomUUID();
    String orderId = "order-" + UUID.randomUUID();

    publish(eventId, orderId);
    publish(eventId, orderId); // Same eventId: intentional duplicate.

    await().atMost(Duration.ofSeconds(20))
        .untilAsserted(() -> {
            assertThat(recorder.completedAttempts(eventId))
                .isGreaterThanOrEqualTo(2);
            assertThat(appliedCount(orderId)).isEqualTo(1);
        });
}
```

**Why is this test meaningful?** Two publish attempts occurred (for the same business event), the listener finished handling at least twice, yet the projection incremented only once. If you only asserted `appliedCount == 1` without waiting for `completedAttempts >= 2`, the test could pass while the second message was still sitting in the queue.

### 8.1. Variants to Test

- Same `eventId` with a **different `messageId`**: idempotency must still hold; never use `MessageProperties.messageId` as the key unless producers guarantee its stability.
- Second event sent from a different process/replica: unique constraints still block duplicate updates.
- Two consumers receiving duplicates concurrently: unique constraint + transaction must prevent races; enable concurrency in a dedicated test rather than mixing it with `prefetch=1` recovery tests.
- Same `orderId` with **two distinct valid `eventId`s**: both side effects may need to apply; never deduplicate solely by `orderId`.

If processing involves payments/emails outside the DB, tests must also simulate downstream API idempotency and assert **successful execution counts**, not merely outbound HTTP request counts.

## 9. Test 2 — Stopping and Restarting `@RabbitListener`

Spring AMQP manages containers created by `@RabbitListener` via `RabbitListenerEndpointRegistry`. Using ID `order.events.listener`, we can retrieve the container, stop consumption, and start it again.

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;

@Test
void queuedMessageIsProcessedAfterListenerRestart() throws Exception {
    MessageListenerContainer container =
        listenerRegistry.getListenerContainer("order.events.listener");
    assertThat(container).isNotNull();

    String eventId = "evt-" + UUID.randomUUID();
    String orderId = "order-" + UUID.randomUUID();

    CountDownLatch stopped = new CountDownLatch(1);
    container.stop(stopped::countDown);
    assertThat(stopped.await(10, TimeUnit.SECONDS)).isTrue();

    try {
        publish(eventId, orderId);
        // No active consumer for this listener: event stays queued.
        assertThat(appliedCount(orderId)).isZero();
    } finally {
        // Always restart, even if the assertion above fails.
        container.start();
    }

    await().atMost(Duration.ofSeconds(20))
        .untilAsserted(() -> {
            assertThat(recorder.completedAttempts(eventId)).isEqualTo(1);
            assertThat(appliedCount(orderId)).isEqualTo(1);
        });
}
```

**Important points:**

- `stop(Runnable)` waits until the container has actually stopped before publishing, reducing races compared to calling `stop()` and assuming consumers disconnected instantly.
- When a message is published **after the listener stopped**, it stays **ready** in the queue. After `start()`, this is normally a **first delivery**, not a redelivery.
- A graceful stop can let consumers finish in-flight deliveries and ACK them. Therefore, this is **not a lost-ACK test**; to verify redelivery, cut the connection inside the unacked window as in section 11.
- If another consumer from another service/test is reading the queue, it can consume the message instead. Use isolated queues/vhosts and control consumer counts for reproducibility.

### 9.1. Graceful Stop vs. Force Stop

`SimpleMessageListenerContainer` offers `forceStop` (in supported versions) to stop after the current message instead of draining all prefetched deliveries; unhandled prefetched messages are requeued. Tests measuring **graceful shutdown** and tests measuring **abrupt stop** should be kept separate.

Do not use `@DirtiesContext` for every stop/start case when you only need to control one listener; restarting the entire Spring context is slow and can obscure root causes. Conversely, when testing a **real process restart**, boot a fresh Spring application instance instead of merely stopping/starting the container.

## 10. Test 3 — Resetting the Connection and Waiting for Spring to Reconnect

Spring AMQP's `CachingConnectionFactory.resetConnection()` closes existing connections in the factory; the next operation opens a fresh connection. Listener containers handle lost connections per their recovery policy—unlike `destroy()`, which is for end-of-life factory shutdown.

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;

@Test
void listenerRecoversAfterConnectionReset() {
    String eventId = "evt-" + UUID.randomUUID();
    String orderId = "order-" + UUID.randomUUID();

    connectionFactory.resetConnection(); // Test-only usage.
    publish(eventId, orderId);

    await().atMost(Duration.ofSeconds(30))
        .untilAsserted(() -> {
            assertThat(recorder.completedAttempts(eventId))
                .isGreaterThanOrEqualTo(1);
            assertThat(appliedCount(orderId)).isEqualTo(1);
        });
}
```

This test proves the application **keeps processing after a client connection reset**. If `publish()` occurs while the consumer has not re-subscribed yet, the message remains in the durable queue and is delivered once the consumer recovers.

**What cannot be claimed:** this test does not prove a message already delivered before an outage gets redelivered; there may have been no unacked delivery at reset time. It is also **not equivalent to a broker restart**, since the RabbitMQ server stayed up throughout.

If the producer uses a separate publisher connection, `resetConnection()` on one factory may not affect auxiliary connections; when simulating outages, verify actual connection counts and factories in use.

## 11. Test 4 — DB Commit Followed by Connection Cut Before ACK

This is the single most important test for **at-least-once + idempotent consumer**.

1. The test calls `arm(eventId)` on the hook.
2. The consumer receives the message and increments `DeliveryRecorder.attempts`.
3. `OrderProjectionService.apply()` commits the transaction and increments `order_effects.applied_count`.
4. The listener invokes `AfterCommitHook` **before the container sends AUTO-ACK**; the hook aborts the AMQP connection once.
5. The broker requeues the unacked delivery and redelivers it after recovery.
6. The consumer re-enters `apply(eventId)`, sees the marker already in `processed_events`, and skips incrementing the side effect a second time.
7. On the second attempt, the hook no longer faults; the container sends ACK.

```mermaid
sequenceDiagram
    participant T as JUnit test
    participant Q as RabbitMQ
    participant C as Listener
    participant DB as PostgreSQL
    T->>C: Arm fault for E200
    T->>Q: Publish E200
    Q->>C: Deliver E200 (tag=1)
    C->>DB: Apply E200, commit
    C--xQ: Abort connection before AUTO-ACK
    Q-->>Q: Requeue unacked E200
    Q->>C: Redeliver E200 (new tag)
    C->>DB: Marker E200 exists: skip side effect
    C-->>Q: ACK
    T->>DB: applied_count == 1
```

### 11.1. Test Implementation

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;

@Test
void commitBeforeLostAckDoesNotDuplicateEffect() {
    String eventId = "evt-" + UUID.randomUUID();
    String orderId = "order-" + UUID.randomUUID();
    abortOnceHook.arm(eventId);

    publish(eventId, orderId);

    await().atMost(Duration.ofSeconds(30))
        .untilAsserted(() -> {
            assertThat(recorder.attempts(eventId)).isGreaterThanOrEqualTo(2);
            assertThat(recorder.completedAttempts(eventId))
                .isGreaterThanOrEqualTo(2);
            assertThat(recorder.sawRedelivery(eventId)).isTrue();
            assertThat(appliedCount(orderId)).isEqualTo(1);
        });
}
```

This test measures **at least two delivery attempts** and exactly one DB side effect. On heavily loaded CI machines, container recovery and broker scheduling may take longer; never use `Thread.sleep(100)` before asserting.

**Reliability note:** fault injection causes expected channel-closed or ACK-failure logs in the listener. However, if the test observes only one delivery and then times out, check whether the consumer re-registered, whether the hook aborted the right connection, whether an unacked message remains on the queue, and whether another policy dead-lettered the message.

### 11.2. Why Not Just Throw an Exception After DB Commit?

With `defaultRequeueRejected=false`, throwing an exception in the listener normally **rejects without requeue** (and dead-letters if a DLX exists). That **differs** from losing the connection after DB commit, where the broker automatically requeues unacked messages.

Testing redelivery from a lost ACK requires simulating a **channel/connection failure** inside the exact window. Never set `defaultRequeueRejected=true` and call it "simulating a network drop": that is an application-requested error requeue, not the broker unexpectedly losing a consumer.

### 11.3. Limits of In-Process Simulation

Using `abort()` hits the connection-loss window deterministically, yet does not simulate:

- A frozen JVM/process killed by an orchestrator.
- A broker restart dropping all node connections at once.
- Prolonged network partitions, heartbeat timeouts, and reconnect storms.
- Channels on separate connections, such as dedicated publisher connections.

For those scenarios, write chaos tests with an isolated broker/proxy as in section 12, and check external side effects outside PostgreSQL as well.

## 12. Test 5 — Real Broker Outage and Process Restart

### 12.1. Why Not Arbitrarily Call `container.stop()/start()`?

Testcontainers' `RabbitMQContainer` uses a **dynamically assigned Docker host port**. Stopping and recreating a container mid-`@SpringBootTest` can change the host port while Spring's `CachingConnectionFactory` still holds the old address. A test failing after `stop(); start()` may fail due to **connecting to a stale port**, not Spring AMQP's recovery logic.

Three more reliable options:

| Goal | How to Test | Notes |
|---|---|---|
| Cut a running client's connection | `connectionFactory.resetConnection()` or `abort()` hook | Broker stays alive; great for fast tests |
| Simulate network outage keeping a fixed endpoint | Network proxy like **Toxiproxy** between Spring and broker, toggling proxy connectivity | Requires container networking setup; measures reconnect & timeouts |
| Test **broker process/node restart** | Test broker with stable endpoint or orchestrated in-place restart | Preserve volumes/identity to test durability; avoid remapping host port |

In isolated tests, you can stop the RabbitMQ **process inside a running container** and restart it without changing the host port, though exact commands depend on the image/environment; ensure fixtures/CI restore node/queue health cleanly before continuing. Never run broker-restart commands against production brokers.

### 12.2. Toxiproxy Test Sketch for Network Failures

```text
Spring Application
  -> fixed proxy endpoint for AMQP 0-9-1
       -> RabbitMQ Container (live broker)

1. Start Spring and listener through the proxy.
2. Publish E300, confirm the queue is ready.
3. While E300 is unacked: disable proxy / cut sockets.
4. Wait for consumer disconnect (matching heartbeat/IO timeout).
5. Re-enable proxy and wait for listener recovery.
6. Assert E300 eventually completes, DB side effect exactly once.
7. Send E301 to prove the pipeline still runs after recovery.
```

Network-partition tests need timeouts large enough for heartbeats and recovery to trigger; do not pick `await(1 second)` and blame a bug. For producers, losing the connection between publish and confirm makes the outcome **UNKNOWN**: tests must preserve `eventId` for reconciliation rather than asserting "the message definitely wasn't sent".

### 12.3. Real Consumer Process Restart

Stopping/starting `RabbitListenerEndpointRegistry` only restarts the listener container **within the same JVM**. To test a real process restart:

- Run two sequential **Spring application contexts** or two separate test processes against the same persistent broker/DB test containers.
- Phase A receives the event, writes the DB marker, and simulates a crash or stops before ACK.
- Phase B starts a fresh application instance with the same logical consumer identity and existing DB.
- Assert the event can redeliver and the side effect still applies only once.
- Verify exchange/queue/binding redeclaration via `RabbitAdmin` if queues are not preserved across node restarts.

With Testcontainers, ensure the PostgreSQL container is not torn down between Phase A and Phase B; otherwise DB markers vanish and "idempotency across restart" becomes meaningless.

## 13. Testing Retries, Dead-Lettering, and Publisher Confirms in One Strategy

### 13.1. Do Not Equate In-Place Retries with Broker Redelivery

| Failure Mechanism | Can Listener Re-run? | Is Broker `redelivered` Necessarily True? | Does DLQ Grow Automatically? |
|---|---|---|---|
| Stateless Spring Retry inside handler call | Yes | **No**; can remain the same delivery | No, unless final recoverer/reject forwards the message |
| Consumer `basicNack(requeue=true)` | Yes | Usually on next delivery | No; message requeues to work queue |
| Channel/connection lost while unacked | Yes | Usually true when broker redelivers | Not from connection loss alone |
| Reject with `requeue=false` and valid DLX | Leaves work queue immediately | Not the focus | Can route to DLQ per binding |
| Replay from DLQ back to work exchange | Yes | New delivery may have `redelivered=false` | Depends on replay workflow |

Tests for retries must count **handler attempts** and exception causes; redelivery tests observe **broker deliveries** or the `redelivered` header. `x-death` only counts broker dead-lettering events, not in-memory retry interceptors.

### 13.2. Testing Malformed Payload → DLQ

With the section 4 topology and `defaultRequeueRejected=false`, the section 5 listener throws `AmqpRejectAndDontRequeueException` when the body does not match `eventId|orderId`.

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Message;

@Test
void malformedEventIsDeadLettered() {
    String badMessage = "invalid-" + UUID.randomUUID();
    rabbit.convertAndSend(Routes.EXCHANGE, Routes.KEY, badMessage);

    AtomicReference<Message> captured = new AtomicReference<>();
    await().atMost(Duration.ofSeconds(20))
        .until(() -> {
            Message fromDlq = rabbit.receive(Routes.DLQ);
            if (fromDlq == null) {
                return false;
            }
            captured.set(fromDlq);
            return true;
        });

    Message deadLetter = captured.get();
    assertThat(deadLetter).isNotNull();
    assertThat(deadLetter.getMessageProperties().getHeaders())
        .containsKey("x-death");
}
```

**Note:** `RabbitTemplate.receive(Routes.DLQ)` **consumes and ACKs** the message from the test DLQ; never run such an observer against a production DLQ without a durable quarantine store. In an isolated integration test queue, reading via template for assertions is appropriate.

If another listener automatically consumes the DLQ, a race can steal the message from the test; use a dedicated queue or disable the DLQ listener during the test. And if a rejection occurs yet the message never reaches the DLQ, inspect DLX/bindings and broker logs instead of just increasing timeouts.

### 13.3. Testing Publisher Confirms and Returns

The consumer tests above do not yet verify **publish accepted**. When producer outcomes matter, configure the test with:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

And assert with `CorrelationData`:

```java
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.connection.CorrelationData;

CorrelationData data = new CorrelationData(UUID.randomUUID().toString());
rabbit.convertAndSend(
    Routes.EXCHANGE,
    "no.binding.for.this.key",
    "test-return",
    data
);
CorrelationData.Confirm result =
    data.getFuture().get(10, TimeUnit.SECONDS);

// Broker may ACK the publish while returning it due to no route.
assertThat(result.isAck()).isTrue();
assertThat(data.getReturned()).isNotNull();
```

This is a **fragment inside a test method** (import `assertThat`, test method signature `throws Exception`). `Routes.EXCHANGE` exists yet the routing key matches no binding. `basic.return` and publisher confirm ACK can happen together; ACK does not mean the message entered a queue.

### 13.4. Timeout/Connection Drop Between Publish and Confirm

If the future times out, the publish outcome is **UNKNOWN** from the producer's view. The broker may already have persisted the message before the connection dropped. Tests must audit by `eventId` and verify zero duplicate side effects upon producer retry. Never assert "after timeout the queue is definitely empty".

## 14. Maximizing Integration Test Stability

### 14.1. Never Use Sleep to Synchronize Async Flows

**Wrong:**

```java
rabbit.convertAndSend(Routes.EXCHANGE, Routes.KEY, "E1|O1");
Thread.sleep(500);
assertThat(appliedCount("O1")).isEqualTo(1);
```

CI environments can be slower than a local laptop, making 500 ms insufficient. When the handler finishes faster, the test simply wastes time.

**Right:** use `Awaitility.await().atMost(...).untilAsserted(...)` to wait until observable business state satisfies the condition. Use bounded timeouts with rich diagnostics on timeout; never wait indefinitely.

### 14.2. Test Independence

- Use unique `eventId` and `orderId` per test, or isolated queues/vhosts.
- Never touch production queues; declare test topology via `RabbitAdmin` with proper permissions.
- Never run tests concurrently that call `resetConnection()` on a shared `CachingConnectionFactory`; they disrupt each other independently of assertions.
- Restore stopped listener containers in `finally` or `@AfterEach` so subsequent tests are unaffected.
- Avoid truncating DB tables for "cleanup" while consumers are still running; that creates races and spurious redeliveries.
- If using `@DirtiesContext`, weigh the cost of recreating contexts and its effect on static containers.

### 14.3. Controlling Timing and Broker Topology

| Source of Flakiness | Mitigation |
|---|---|
| Unsure whether container registered its consumer | Wait for container running and/or expected RabbitMQ consumer count |
| Publishing before listener stop completes | Await the `stop(Runnable)` callback |
| Multiple active consumers on same work queue | Use a dedicated queue and single consumer in the fixture |
| Prefetch too high with many in-flight messages | Set `prefetch=1` in ordering/ack-window tests |
| Changing Testcontainers ports | Use `@DynamicPropertySource` with mapped host/port |
| Checking logs instead of DB assertions | Assert committed database state, not just console logs |
| Checking "processed once" before duplicate arrives | Await recorder/markers for the full expected attempt count |
| Network outage + recovery exceeds timeout | Pick realistic timeouts and check whether broker/consumer recovered |
| Replay test fails because DLQ was already drained | Make consumer observation explicit; never silently auto-ACK DLQs |

### 14.4. Evidence to Capture When a Test Fails

```text
test name / test seed / eventId / orderId
RabbitMQ image, Spring Boot / Spring AMQP, Testcontainers version
publish attempts + confirms/returns
consumer ID, connection close reason, redelivered flag, delivery tag
handler attempts, completedAttempts, retry count
processed_events rows, order_effects.applied_count
queue ready, unacked, DLQ messages, x-death reason
timestamps of fault injection and recovery
```

Emit structured logs keyed by `eventId` to correlate messages across producer, broker, and consumer. Never use `eventId` as a Prometheus metric label due to unbounded cardinality; store it in logs/traces and database audits.

## 15. Comprehensive Project Test Matrix

| Test Case | Injected Fault | Core Assertion | What Not to Conclude |
|---|---|---|---|
| **A. Happy path** | None | Event received, DB count=1, ACKed, zero ready messages remain | "Duplicates never happen" |
| **B. Duplicate publish** | Two publishes with same `eventId` | At least 2 handler completions, DB count=1 | Broker deduplicates every event automatically |
| **C. Listener stop/start** | Stop listener before publish | Message processed after start, DB count=1 | That this exercised redelivery |
| **D. Connection reset while idle** | `resetConnection()` | Listener receives new event after reconnect | That lost-ACK window was tested |
| **E. Post-commit pre-ACK cut** | `abort()` after DB commit | Redelivery, 2 attempts, 1 side effect | Exactly-once delivery |
| **F. Broker/network outage** | Toxiproxy/broker restart test | Event eventually processed, clean recovery | All outages behave identically |
| **G. Process restart** | Kill/restart app with persistent DB | Dedup marker persists, no duplicate side effect | Container stop/start equals process restart |
| **H. Poison event** | Invalid payload | Message rejected to DLQ with `x-death` | Every handler failure creates one DLX hop |
| **I. Transient retry** | DB timeout then recovery | Retry budget/attempts and eventual success | Handler retry == broker redelivery |
| **J. Unroutable publish** | Wrong routing key with mandatory | Publisher return received; confirm ACK possible | Confirm ACK guarantees queue delivery |
| **K. Confirm timeout** | Cut connection between publish and confirm | UNKNOWN outcome reconciled | Broker definitely did not store it |
| **L. Concurrent duplicates** | Two consumers + same `eventId` | Unique constraint holds, DB count=1 | JVM locks protect multiple replicas |
| **M. DLQ replay** | Republish same `eventId` | No duplicate side effect; replay ID audited | Replay keeps original delivery tag |
| **N. Rolling restart** | Multiple replicas cycling | Zero lost processing; consumer/connection recovery | Single-node test proves HA cluster |

## 16. Common Test Design Mistakes

**1. Testing only a single publish:** misses producer retries, broker redeliveries, and DLQ replays.

**2. Misplacing the DB commit boundary:** if the service writes to the DB asynchronously and the hook cuts the connection before commit, the test exercises rollback/partial failure, **not** post-commit pre-ACK. Place the fault hook right after the transactional service returns.

**3. Simulating connection drops by throwing exceptions:** throwing in a listener goes through the error handler/requeue policy; it is not equivalent to a TCP drop after commit.

**4. Using `@MockBean` on `RabbitTemplate` and expecting broker coverage:** mocks only prove code invoked the template, not routing, durable queues, or redelivery.

**5. Relying on `redelivered=false` to assume never processed:** a producer can send a fresh publish with the same `eventId`; deduplication must rely on business identity.

**6. Checking DB count=1 without awaiting the duplicate:** tests pass prematurely and fail to catch listeners that crash on the second delivery.

**7. Stopping/starting the broker container mid-test without preserving the endpoint:** host mapped ports can change, causing false negatives when the app fails to reconnect to the old port.

**8. Reading DLQs with an AUTO-ACK observer in production:** consumes and erases failure evidence; tests must use dedicated queues and explicit observation goals.

**9. Not restoring state after fault injection:** a stopped listener or disabled proxy causes cascading failures across subsequent tests.

**10. Claiming "exactly-once" when only one PostgreSQL effect is covered:** if the handler also sends emails, calls HTTP APIs, or publishes elsewhere outside the transaction, each external effect needs its own idempotency/transactional outbox/compensation.

## 17. Extended Exercises

### Scenario A — Connection Drop After Payment

A consumer receives `PaymentCaptured(E500)`, deducts a voucher balance in the DB, and loses the connection before ACK. After reconnecting, the broker redelivers E500. Write a test with a post-transaction fault hook and assert:

- The voucher balance is deducted only once.
- At least two delivery attempts and at least one `redelivered` flag occur.
- The consumer continues processing E501 after recovery.
- Republishing E500 from a new producer produces no second effect, even with `redelivered=false`.

### Scenario B — Sending Email Outside the DB Transaction

A consumer saves a processed marker and then calls an email API. The connection drops before ACK. Is asserting only the DB marker safe enough? **No**: if the email was sent yet ACK was lost, or conversely if the DB marker committed before the API failed, the system can send duplicate emails or drop emails.

Required improvement: persist an **email outbox** in the same transaction as the marker/order; the email worker uses an idempotency key, records delivery state, and retries with a bounded budget. Write crash tests between each step to prove the exact outcome.

### Scenario C — Multi-Consumer Failover Test

Two instances read from a quorum queue. Consumer 1 processes A slowly, consumer 2 processes B quickly, and then instance 1 is killed. Distinguish the order of **delivery**, **DB commit**, **broker ACK**, and **redelivery**. For events sharing an `aggregateId`, add version/sequence checks so B is not applied before A when business rules forbid it.

### Self-Check Questions

1. Why should duplicate publishes reuse the same `eventId` while potentially having different `publishAttemptId` values?
2. When a consumer has already ACKed a message before restarting, does RabbitMQ have to redeliver it?
3. How does `RabbitListenerEndpointRegistry.stop()/start()` differ from killing the JVM?
4. How does `CachingConnectionFactory.resetConnection()` differ from a real broker outage?
5. Why is cutting the connection **after DB commit, before ACK** such a critical scenario?
6. Is checking DB count=1 immediately after publishing two messages sufficient? What assertion is missing?
7. Does `redelivered=true` prove the business logic succeeded on the previous delivery?
8. Why doesn't `defaultRequeueRejected=false` prevent redelivery when a connection drops unexpectedly?
9. Why must publisher confirm ACK never be treated as the consumer having committed to the DB?
10. When a Testcontainers host port changes after a restart, how must the test harness be adapted?

## 18. Takeaways and Official References

**What you must verify in Spring AMQP is not "a message arrives only once", but "business state stays correct when messages arrive multiple times or connections drop".** Start by testing duplicate publishes with a stable `eventId`, then test listener stop/start, connection resets, and finally **post-commit pre-ACK** faults. Combine PostgreSQL unique constraints + transactions with idempotent consumers to avoid duplicate side effects.

Testcontainers provides real RabbitMQ/DB instances; `RabbitListenerEndpointRegistry` controls annotated consumer lifecycles; `CachingConnectionFactory.resetConnection()` simulates client reconnects; the `abort()` fault hook opens the redelivery window. Use Awaitility and assertions on DB/delivery counts so tests never rely on lucky timing. For network partitions, broker restarts, and cluster failovers, add dedicated infrastructure tests. Publisher confirms, retries, dead-lettering, and auditing remain indispensable parts of any reliable asynchronous system.

**Official Documentation:**

- Spring AMQP — Testing Support (`spring-rabbit-test`, `@RabbitListenerTest`, `TestRabbitTemplate`): https://docs.spring.io/spring-amqp/reference/testing.html
- Spring AMQP — Container Management (`RabbitListenerEndpointRegistry`): https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html
- Spring AMQP — Connection and Resource Management: https://docs.spring.io/spring-amqp/reference/amqp/connections.html
- Spring AMQP — Error Handling and Retry: https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html
- Spring AMQP — Publisher Confirms and Returns: https://docs.spring.io/spring-amqp/reference/amqp/template.html
- RabbitMQ — Consumer Acknowledgements and Publisher Confirms: https://www.rabbitmq.com/docs/confirms
- RabbitMQ — Dead Letter Exchanges: https://www.rabbitmq.com/docs/dlx
- Testcontainers — RabbitMQ Module: https://java.testcontainers.org/modules/rabbitmq/
- Testcontainers — JUnit 5 Integration: https://java.testcontainers.org/test_framework_integration/junit_5/
- Awaitility — Documentation: https://github.com/awaitility/awaitility/wiki/Usage
