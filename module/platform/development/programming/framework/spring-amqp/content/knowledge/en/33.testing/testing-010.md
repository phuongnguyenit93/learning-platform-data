# Testing Ack, Requeue, Retry, and DLQ with a Real RabbitMQ Broker

## 1. Why Are Mocks Insufficient for Testing Delivery Reliability?

In the **SPRING_AMQP** module, a producer calls `RabbitTemplate` to publish messages, exchanges and bindings route them to queues, and `@RabbitListener` consumers process them and respond with **ack** or **nack/reject**. When combining retries, dead-letter exchanges (DLX), transactions, and connection recovery, the system must behave properly even when handlers fail or the broker redelivers messages.

Mockito unit tests are great for testing business rules—for instance, verifying a service invokes a repository with the right parameters. However, mocking `Channel.basicAck(...)` does not prove:

- That the broker removed the delivery from its **unacked** list after ack.
- That `basicNack(requeue=true)` actually makes the message redeliverable.
- That `basicReject(requeue=false)` routes the message through the **DLX and binding** into the right DLQ.
- That a message dead-lettered into a **TTL retry queue** routes back into the work queue.
- That the listener container, converter, queue arguments, authorization, and connection factory are wired properly.

These behaviors belong to the **protocol and broker**, so at least one layer of **integration tests using real RabbitMQ** is required. This lesson uses **Testcontainers + JUnit 5 + Spring Boot Test** to start RabbitMQ inside a container, interact via `RabbitTemplate`, and assert broker outcomes.

### Expected Outcomes

| Scenario | Signal to Observe |
| --- | --- |
| **Ack** | Listener succeeds and sends `basicAck`; no pending message remains in the queue. |
| **Requeue** | First attempt sends `basicNack(requeue=true)`; broker redelivers, next attempt sends `basicAck`. |
| **Delayed retry** | Nack/reject without requeue; DLX moves message to retry queue; after TTL expires, message returns to work queue. |
| **DLQ** | Poison message is rejected without requeue; broker dead-letters to DLQ; payload and `x-death` trail are preserved. |

The exercise scope is **RabbitMQ AMQP 0-9-1 with classic/quorum queues**. For RabbitMQ Streams, consumption progress is offset-based and cannot directly use queue `basicAck`/`basicNack` semantics.

## 2. Delivery Model and Ack Modes to Remember

```mermaid
flowchart TD
    P["RabbitTemplate publish"] --> E["Exchange"]
    E --> Q["Work queue"]
    Q -->|"deliver"| C["@RabbitListener / Channel"]
    C -->|"basicAck"| OK["Delivery completed"]
    C -->|"basicNack(requeue=true)"| Q
    C -->|"basicReject(requeue=false)"| DLX["Dead-letter exchange"]
    DLX --> D["DLQ or retry queue"]
    D -->|"TTL + DLX back to work"| Q
```

### 2.1. Three Acknowledgement Modes in Spring AMQP

| `AcknowledgeMode` | Who Sends Ack? | Suitable For |
| --- | --- | --- |
| `AUTO` | Spring listener container **after the listener returns cleanly**; exceptions trigger reject/nack per config. | Most synchronous handlers. |
| `MANUAL` | Application explicitly calls `Channel.basicAck`, `basicNack`, or `basicReject`. | When exact per-delivery control is needed; **used in this lesson's tests**. |
| `NONE` | Broker uses no-ack, without waiting for consumer ack. | Only when at-most-once semantics are acceptable; never use to test unacked/requeue. |

**`AUTO` is not broker auto-ack.** With `AUTO`, unhandled exceptions can requeue messages by default and create loops unless retries are designed. With `MANUAL`, if the listener sends neither ack nor nack while the channel remains open, deliveries stay **unacked**.

### 2.2. Delivery Tags and the Redelivered Flag

Every delivery carries a `deliveryTag` scoped to the **current channel**. For example:

```java
long tag = message.getMessageProperties().getDeliveryTag();
channel.basicAck(tag, false);
```

Setting `multiple=false` acks only that delivery; `multiple=true` acks a batch of deliveries on the **same channel**. Using an old tag on a new channel or double-acking causes channel exceptions, so tests must track ack/nack calls accurately.

The `message.getMessageProperties().isRedelivered()` flag is normally `true` when the broker **redelivers the same message after a requeue**. It is **not** a business deduplication key: a producer might republish a logical event as a fresh delivery with `redelivered=false`. After dead-lettering to another queue and republishing, do not rely on this flag to count retries; track `x-death`/retry metadata and event IDs under an explicit contract.

## 3. Why Use Testcontainers?

Testcontainers starts a **real RabbitMQ server** inside an isolated Docker container:

1. The test declares exchanges, queues, and bindings via Spring AMQP.
2. The listener container connects to the broker over a real AMQP connection.
3. The test publishes messages with `RabbitTemplate`.
4. The broker executes real ack, requeue, dead-lettering, and TTL behavior.
5. The test inspects signals from listeners and the DLQ to reconcile outcomes.

This is an **integration test**, not a unit test; it requires a working Docker/container runtime locally and on CI runners. Never mock `RabbitTemplate`, `Channel`, `RabbitAdmin`, or `ConnectionFactory` in tests designed to verify broker behavior.

### 3.1. Dependencies

In a Spring Boot project with BOM version management, add:

```xml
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
    <groupId>org.testcontainers</groupId>
    <artifactId>rabbitmq</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>
```

Pick a Testcontainers version compatible with your Spring Boot/BOM release. The examples below use Spring Boot 3.x, JUnit Jupiter, Java 17+, and illustrative image `rabbitmq:4.1-management`. In CI, pin an image tag/digest per your organization's policy instead of `latest`.

### 3.2. Four Isolated Work Queues

So tests never corrupt each other's state, the example uses **four dedicated queues**:

```text
it.ack.q                 -> listener ACKs
it.requeue.q             -> listener NACKs first time, ACKs second time

it.poison.q
   DLX it.poison.dlx -> it.poison.dlq

it.retry.work.q
   reject -> DLX it.retry.wait.x -> it.retry.wait.q (TTL 750 ms)
   expire -> DLX it.retry.back.x -> it.retry.work.q
```

There is no listener on `it.poison.dlq` or `it.retry.wait.q`: the test reads the DLQ directly, while the retry queue only holds messages until TTL expires. Fixed names are safe here because Testcontainers launches a **fresh broker** for the test class; if sharing a broker or running multiple classes concurrently, add unique prefixes or dedicated namespaces/vhosts.

## 4. Integration Test Suite: Testcontainers + Spring AMQP

Create `src/test/java/example/amqp/AckRequeueRetryDlqTest.java`. This is a **complete single-class test example**; messages use simple UTF-8 payloads to focus on delivery semantics.

### 4.1. Initializing the Spring Boot Test Context and RabbitMQContainer

```java
package example.amqp;

import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(classes = AckRequeueRetryDlqTest.TestApp.class)
class AckRequeueRetryDlqTest {
    static final String ACK_Q = "it.ack.q";
    static final String REQUEUE_Q = "it.requeue.q";
    static final String POISON_Q = "it.poison.q";
    static final String POISON_DLQ = "it.poison.dlq";
    static final String POISON_DLX = "it.poison.dlx";
    static final String RETRY_WORK_Q = "it.retry.work.q";
    static final String RETRY_WAIT_Q = "it.retry.wait.q";
    static final String RETRY_WAIT_X = "it.retry.wait.x";
    static final String RETRY_BACK_X = "it.retry.back.x";

    @Container
    static final RabbitMQContainer RABBIT =
            new RabbitMQContainer(
                    DockerImageName.parse("rabbitmq:4.1-management"))
                    .withEnv("RABBITMQ_DEFAULT_USER", "it")
                    .withEnv("RABBITMQ_DEFAULT_PASS", "itpass");

    @DynamicPropertySource
    static void rabbitProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", RABBIT::getHost);
        registry.add("spring.rabbitmq.port", RABBIT::getAmqpPort);
        registry.add("spring.rabbitmq.username", () -> "it");
        registry.add("spring.rabbitmq.password", () -> "itpass");
        registry.add("spring.rabbitmq.dynamic", () -> "true");
    }

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @EnableRabbit
    @Import({Topology.class, Consumers.class})
    static class TestApp { }

    @Autowired RabbitTemplate rabbitTemplate;
    @Autowired Consumers consumers;

    // Topology, listeners, and test methods appear in the next sections
    // inside the SAME AckRequeueRetryDlqTest class.
}
```

`@Container` lets Testcontainers start and stop the broker with the test class lifecycle. `@DynamicPropertySource` injects the dynamic host and mapped AMQP port into the Spring context; **never hardcode port 5672 on the host** because Testcontainers maps to a random host port. Credentials `it/itpass` are strictly for the test container—never use them in production.

`spring.rabbitmq.dynamic=true` lets Spring Boot create `RabbitAdmin` when standard auto-configuration is active. `RabbitAdmin` auto-declares the `Declarables` beans before/during container connection. If your project customizes AMQP auto-configuration, verify a proper `RabbitAdmin` and declaration permissions exist.

### 4.2. Real Topology for ACK, Requeue, Retry, and DLQ

Place this nested class **inside `AckRequeueRetryDlqTest`**:

```java
@TestConfiguration
static class Topology {
    @Bean
    Declarables integrationTestDeclarables() {
        Queue ack = QueueBuilder.durable(ACK_Q).build();
        Queue requeue = QueueBuilder.durable(REQUEUE_Q).build();

        DirectExchange poisonDlx = new DirectExchange(POISON_DLX);
        Queue poisonWork = QueueBuilder.durable(POISON_Q)
                .deadLetterExchange(POISON_DLX)
                .deadLetterRoutingKey("dead")
                .build();
        Queue poisonDead = QueueBuilder.durable(POISON_DLQ).build();

        DirectExchange retryWaitX = new DirectExchange(RETRY_WAIT_X);
        DirectExchange retryBackX = new DirectExchange(RETRY_BACK_X);
        Queue retryWork = QueueBuilder.durable(RETRY_WORK_Q)
                .deadLetterExchange(RETRY_WAIT_X)
                .deadLetterRoutingKey("wait")
                .build();
        Queue retryWait = QueueBuilder.durable(RETRY_WAIT_Q)
                .ttl(750)
                .deadLetterExchange(RETRY_BACK_X)
                .deadLetterRoutingKey("back")
                .build();

        return new Declarables(
                ack, requeue, poisonDlx, poisonWork, poisonDead,
                retryWaitX, retryBackX, retryWork, retryWait,
                BindingBuilder.bind(poisonDead).to(poisonDlx)
                        .with("dead"),
                BindingBuilder.bind(retryWait).to(retryWaitX)
                        .with("wait"),
                BindingBuilder.bind(retryWork).to(retryBackX)
                        .with("back")
        );
    }
}
```

All queues are durable so declarations match production usage. However, this is a **fresh test broker** that does not preserve messages once the test stops. `QueueBuilder.ttl(750)` sets `x-message-ttl=750` **on the retry waiting queue**. With no consumer draining that queue, the broker dead-letters expired messages back to the work queue via `it.retry.back.x`.

**Note:** Never attach a listener to `RETRY_WAIT_Q`; otherwise messages get consumed before TTL expires and never return to the work queue. If a main queue already exists with differing arguments, the broker returns `PRECONDITION_FAILED`; isolating brokers/test topologies prevents stale-resource errors.

### 4.3. Four Listeners Using Manual Ack/Nack

Place this nested class **inside `AckRequeueRetryDlqTest`**:

```java
static class Consumers {
    final BlockingQueue<String> acked = new LinkedBlockingQueue<>();
    final BlockingQueue<Boolean> redelivered = new LinkedBlockingQueue<>();
    final BlockingQueue<String> rejected = new LinkedBlockingQueue<>();
    final BlockingQueue<Integer> retried = new LinkedBlockingQueue<>();
    final AtomicInteger requeueAttempts = new AtomicInteger();
    final AtomicInteger retryAttempts = new AtomicInteger();

    private static String payload(Message message) {
        return new String(message.getBody(), StandardCharsets.UTF_8);
    }

    private static long tag(Message message) {
        return message.getMessageProperties().getDeliveryTag();
    }

    @RabbitListener(queues = ACK_Q, ackMode = "MANUAL")
    public void onAck(Message message, Channel channel) throws IOException {
        // In a real application: commit business changes BEFORE acking.
        String body = payload(message);
        channel.basicAck(tag(message), false);
        acked.offer(body);
    }

    @RabbitListener(queues = REQUEUE_Q, ackMode = "MANUAL")
    public void onRequeue(Message message, Channel channel)
            throws IOException {
        int attempt = requeueAttempts.incrementAndGet();
        if (attempt == 1) {
            // Do not ack on the first attempt. Broker allows redelivering the message.
            channel.basicNack(tag(message), false, true);
            return;
        }
        // On the second attempt, redelivered=true can be observed.
        boolean wasRedelivered =
                message.getMessageProperties().isRedelivered();
        channel.basicAck(tag(message), false);
        redelivered.offer(wasRedelivered);
    }

    @RabbitListener(queues = POISON_Q, ackMode = "MANUAL")
    public void onPoison(Message message, Channel channel)
            throws IOException {
        channel.basicReject(tag(message), false);
        rejected.offer(payload(message));
    }

    @RabbitListener(queues = RETRY_WORK_Q, ackMode = "MANUAL")
    public void onRetry(Message message, Channel channel)
            throws IOException {
        int attempt = retryAttempts.incrementAndGet();
        if (attempt == 1) {
            // Main queue DLX -> retry.wait.q -> TTL -> main queue.
            channel.basicReject(tag(message), false);
            return;
        }
        channel.basicAck(tag(message), false);
        retried.offer(attempt);
    }
}
```

The retry path uses `basicReject(requeue=false)` on the first attempt, yet the message is not lost because the **main queue has a DLX pointing to the retry queue**. The poison path also calls `requeue=false`, yet a different topology routes it to the **final DLQ**. Queue/DLX configuration determines the destination, not the Java exception type.

In this demo, `onRetry` succeeds on the second attempt. **Never copy this exact logic into production**: when a handler always fails, the TTL → main → TTL cycle loops infinitely. Production requires a retry budget, backoff, and a terminal DLQ/parking queue per application contract.

## 5. Testing ACK Against a Real Broker

Add this test method to `AckRequeueRetryDlqTest`:

```java
@Test
void ackAfterHandling() throws Exception {
    rabbitTemplate.convertAndSend("", ACK_Q, "ack-001");

    String processed = consumers.acked.poll(20, TimeUnit.SECONDS);
    assertThat(processed).isEqualTo("ack-001");

    // This is only an extra check on the ready queue; because a listener is running,
    // receive() == null does NOT by itself prove unacked dropped to 0.
    assertThat(rabbitTemplate.receive(ACK_Q, 100)).isNull();
}
```

This test confirms the real listener received the message and **invoked `basicAck` cleanly on the channel** before signaling `acked`. The broker processes the ack frame asynchronously after the call; if you need to prove **unacked == 0 on the broker**, query the Management API/Prometheus and poll for convergence rather than relying solely on `receive(...)` returning null.

In some CI environments, `@RabbitListener` might still be registering when the producer fires. With `Declarables` beans and the test broker, the message stays queued and gets delivered as soon as the consumer is ready. If you want fast failure when a listener hasn't started, assert container state/consumer count in test setup.

## 6. Testing `basicNack(requeue=true)`

Add this test:

```java
@Test
void nackWithRequeueCausesAnotherDelivery() throws Exception {
    rabbitTemplate.convertAndSend("", REQUEUE_Q, "requeue-001");

    Boolean redelivered = consumers.redelivered.poll(
            20, TimeUnit.SECONDS);

    assertThat(consumers.requeueAttempts.get()).isEqualTo(2);
    assertThat(redelivered).isTrue();
}
```

**Actual flow:**

```text
broker delivers attempt 1
    -> channel.basicNack(tag, multiple=false, requeue=true)
    -> broker returns message to deliverable state
broker delivers attempt 2
    -> redelivered flag is normally true
    -> channel.basicAck(tag, multiple=false)
    -> test receives signal
```

Because the test has only **one listener** on `it.requeue.q`, both deliveries go to the same listener. With multiple consumers, the broker can redeliver to a **different** consumer; never write assertions requiring the same JVM or channel unless the topology/test explicitly guarantees it.

`basicNack(..., true)` introduces zero delay. If the handler keeps throwing/nacking repeatedly, the system enters a **hot requeue loop**: CPU and broker traffic spike with zero business progress. Nack requeue is **not a backoff retry strategy**.

## 7. Testing Poison Messages Routed to DLQ

Add this test:

```java
@Test
void rejectWithoutRequeueRoutesToDlq() throws Exception {
    rabbitTemplate.convertAndSend("", POISON_Q, "poison-001");

    assertThat(consumers.rejected.poll(
            20, TimeUnit.SECONDS)).isEqualTo("poison-001");

    Message deadLetter = rabbitTemplate.receive(POISON_DLQ, 20_000);
    assertThat(deadLetter).isNotNull();
    assertThat(new String(
            deadLetter.getBody(), StandardCharsets.UTF_8))
            .isEqualTo("poison-001");

    // Broker adds dead-letter metadata.
    assertThat(deadLetter.getMessageProperties().getHeaders())
            .containsKey("x-death");
}
```

RabbitMQ dead-letters a message when a consumer rejects/nacks with `requeue=false` **and** the source queue has a valid DLX configuration. Verify:

1. `it.poison.q` has `x-dead-letter-exchange=it.poison.dlx`.
2. The dead-letter routing key is `dead`.
3. DLX `it.poison.dlx` binds to `it.poison.dlq`.
4. No other consumer drains the DLQ before the assertion.

`rabbitTemplate.receive(POISON_DLQ, 20_000)` is an active **test consumption**; once `RabbitTemplate` receives it, the message is acked and removed from the DLQ. In production, protect DLQs from test/inspection tools that remove messages. To inspect a DLQ **without consuming**, use the Management API to read `messages_ready`/`messages_unacknowledged` and headers via a safe observer or scoped credentials.

`x-death` records dead-lettering history (exchange, queue, reason, count, timestamp depending on broker). Exact header structure can vary across RabbitMQ versions; assert only stable fields required by your contract. Never mistake `x-death` for an automatic retry budget: implement explicit retry counting rules.

## 8. Testing Retries via TTL + DLX

Add this test:

```java
@Test
void delayedRetryReturnsToWorkQueue() throws Exception {
    rabbitTemplate.convertAndSend("", RETRY_WORK_Q, "retry-001");

    Integer attempts = consumers.retried.poll(
            20, TimeUnit.SECONDS);

    assertThat(attempts).isEqualTo(2);
    assertThat(consumers.retryAttempts.get()).isEqualTo(2);
}
```

With the topology from section 4.2, the retry flow is:

```mermaid
sequenceDiagram
    participant P as Test / RabbitTemplate
    participant W as it.retry.work.q
    participant L as @RabbitListener
    participant R as it.retry.wait.q
    P->>W: retry-001
    W->>L: Delivery 1
    L->>W: basicReject(requeue=false)
    W->>R: DLX it.retry.wait.x
    Note over R: Wait TTL 750 ms, no consumer
    R->>W: TTL expired → it.retry.back.x
    W->>L: Delivery 2
    L->>W: basicAck
    L-->>P: signal attempts = 2
```

The strength of this test is that it uses a **real broker** to verify the TTL policy and two dead-letter routing hops, rather than simulating delays with `Thread.sleep` inside the listener.

**Important points to understand:**

- `x-message-ttl=750` is the message TTL inside the waiting queue, **not a guarantee of retry at exactly 750 ms**. Scheduling and broker load cause redelivery timing to vary.
- With TTL + DLX, the message returning to the work queue is an **internal broker dead-letter publish**; the `redelivered` flag on the new delivery is not a reliable retry indicator.
- If a poison message fails forever, a two-queue bounce loop cycles endlessly. Production needs a **maximum attempt limit** and a **terminal DLQ** or parking queue.
- RabbitMQ has dead-letter cycle detection, queue policies, and quorum delivery limits that differ across versions; never assume a cyclic DLX chain imposes a retry limit automatically. Monitor and explicitly test on your target broker/version.
- For high-reliability retries, design an appropriate dead-letter strategy (especially with quorum queues and at-least-once dead-lettering requirements). Never assume every DLX hop is lossless under all failures.

## 9. Differences Between Broker Retries and Spring Retry Interceptors

Not every "retry" means the same thing.

| Mechanism | Where Is the Message While Waiting? | Strengths | Watch Out For |
| --- | --- | --- | --- |
| `basicNack(requeue=true)` | Returns to the queue almost immediately. | Simple for testing redelivery. | Easy to cause hot loops; no delay. |
| Spring Retry interceptor | Listener re-invokes the handler within the same delivery. | Fast retries for transient errors, with backoff and recoverer. | Worker thread stays busy; not a broker-level delayed retry. |
| Retry queue TTL + DLX | Message sits in a waiting queue; broker returns it to work queue on TTL expiry. | Frees listener threads while waiting. | Needs DLX/bindings, retry budget, and poison-message handling. |
| Delayed-message mechanism | Message waits via matching broker/plugin/producer mechanism. | Flexible per-message delays. | Depends on broker/plugin capabilities and policies. |
| Quorum queue delivery limit | Broker caps deliveries per quorum queue setting. | Prevents infinite poison requeue loops. | Differs from TTL retry; version and DLX semantics require separate testing. |

### 9.1. Spring Retry Example for `AUTO` Acknowledgement

Another approach uses `AcknowledgeMode.AUTO` with an advice chain instead of `MANUAL` as above:

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.context.annotation.Bean;

@Bean
SimpleRabbitListenerContainerFactory retryingListenerFactory(
        ConnectionFactory connectionFactory) {
    SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
    factory.setConnectionFactory(connectionFactory);
    factory.setAdviceChain(
            RetryInterceptorBuilder.stateless()
                    .maxAttempts(3)  // Includes the initial attempt.
                    .backOffOptions(200, 2.0, 2000)
                    .recoverer(new RejectAndDontRequeueRecoverer())
                    .build());
    return factory;
}
```

When `@RabbitListener(containerFactory="retryingListenerFactory")` fails:

1. The interceptor retries the handler within the same delivery, up to 3 attempts total.
2. After exhausting retries, `RejectAndDontRequeueRecoverer` rejects without requeue.
3. **The DLQ only receives the message if the source queue has a valid DLX/binding**.

This is a **different implementation** from the TTL retry in section 8. Never attach this retry interceptor to a `MANUAL` listener test expecting it to manage ack/nack automatically, because under `MANUAL` mode the application owns acknowledgement and exception settlement.

If the goal is testing Spring Retry attempt counts, have the handler increment an `AtomicInteger` and throw, then assert 3 invocations and that the broker dead-letters the message once the recoverer finishes; create a separate test with an `AUTO` container factory if real bean wiring is needed.

## 10. Accurately Verifying Queue Ready and Unacked Counts

`RabbitTemplate.receive(...) == null` only tells you **no ready message was pulled at that instant**. It **does not prove**:

- That zero deliveries remain **unacked**.
- That the message succeeded in the DB.
- That the message wasn't routed to another queue/DLQ.

### 10.1. Passive Queue Declare for Ready Count

RabbitMQ Java Client provides:

```java
long ready = rabbitTemplate.execute(channel ->
        channel.queueDeclarePassive(ACK_Q).getMessageCount());
```

`getMessageCount()` returns the **ready** message count, not `ready + unacked`. Never use it as your sole assertion for successful ack. Passive declare also closes the channel if the queue does not exist; on misconfigured topology tests, inspect the root cause.

### 10.2. Management HTTP API for Both Ready and Unacked

With `rabbitmq:4.1-management` and an exposed/configured Management API port, query:

```text
GET /api/queues/%2F/it.ack.q
```

Returned fields:

```json
{
  "messages": 0,
  "messages_ready": 0,
  "messages_unacknowledged": 0,
  "consumers": 1
}
```

**This is an illustrative expected response**, not an instantaneous guarantee. In integration tests, **poll with a timeout** until `messages_ready == 0 && messages_unacknowledged == 0` instead of asserting a single snapshot that may lag. Management API access requires appropriate permissions/credentials, and `RabbitMQContainer.getHttpPort()` supplies the mapped HTTP port when using a Management-enabled container. RabbitMQ Management statistics update periodically; when precise timing matters, combine listener signals with broker metrics.

**Recommendation:** verify transport semantics with listener signals + real DLQ messages; use Management API/Prometheus in operational or deeper integration tests. Never require every unit test to boot the Management plugin.

## 11. Testing Ack After Transaction and Duplicate Prevention

Tests in sections 5–8 verify the **protocol**. They do not yet prove business transaction safety. For end-to-end reliability, add a real database (e.g., Testcontainers PostgreSQL) and a `@Transactional` service:

```sql
CREATE TABLE processed_events (
    event_id VARCHAR(128) PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE order_stats (
    id BIGINT PRIMARY KEY,
    event_count BIGINT NOT NULL
);

INSERT INTO order_stats (id, event_count) VALUES (1, 0);
```

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class IdempotentOrderService {
    private final JdbcTemplate jdbc;

    public IdempotentOrderService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void apply(String eventId) {
        int inserted = jdbc.update("""
            INSERT INTO processed_events(event_id)
            VALUES (?)
            ON CONFLICT (event_id) DO NOTHING
            """, eventId);
        if (inserted == 0) {
            return; // A prior delivery already committed this event.
        }
        jdbc.update("""
            UPDATE order_stats
            SET event_count = event_count + 1
            WHERE id = 1
            """);
    }
}
```

The `MANUAL` listener must invoke the service **through the Spring proxy**, wait for the DB transaction to commit, and only then ack:

```java
@RabbitListener(queues = "orders.business.q", ackMode = "MANUAL")
public void onBusinessEvent(
        String eventId, com.rabbitmq.client.Channel channel,
        @org.springframework.messaging.handler.annotation.Header(
            org.springframework.amqp.support.AmqpHeaders.DELIVERY_TAG)
        long deliveryTag) throws java.io.IOException {
    orderService.apply(eventId); // Returns after transaction commits.
    channel.basicAck(deliveryTag, false);
}
```

This assumes `orderService` is an injected bean and `orders.business.q` is declared in an additional test setup; **do not assume it is part of the four-queue test class in section 4**.

Test scenario:

1. Send `event-101`; verify `order_stats.event_count = 1` and ack is sent.
2. Intentionally drop the channel/connection **after DB commit and before ack** via controlled fault injection.
3. When the message is redelivered, the service sees `processed_events.event_id` already exists and does not increment the count a second time.
4. Assert total business effect remains **1**, even though the listener ran more than once.

A PostgreSQL transaction **does not atomically commit alongside a RabbitMQ ack**. Therefore, redelivery after DB commit is normal under at-least-once delivery; idempotency is the primary safeguard. Tests forcing crashes at a razor-thin timing window can be hard to stabilize; use a latch/hook between commit and ack, or test idempotency by replaying the same event ID alongside connection-loss tests.

## 12. Avoiding Flaky Tests When Broker and Listeners Run Asynchronously

### 12.1. Do Not Rely on `Thread.sleep` for Assertions

This code fails intermittently in CI:

```java
rabbitTemplate.convertAndSend("", ACK_Q, "ack-001");
Thread.sleep(200);
assertThat(someCounter.get()).isEqualTo(1);
```

Busy CI runners, slow Docker startup, network latency, or unready listener containers all make `200 ms` unreliable. In the main example, `BlockingQueue.poll(timeout)` awaits the **signal emitted by the listener after ack/nack**. You can use Awaitility with `await().atMost(...).untilAsserted(...)` for metrics or eventually consistent DB state.

### 12.2. Ensuring Test Independence

- Each scenario uses its own queue; **never** let two tests accidentally compete for one message.
- Each test sends a distinct event ID; never rely on data left behind by another test as a precondition.
- For large suites, use isolated brokers/containers per class or separate vhosts/prefixes. Never `purge` a queue holding messages from concurrent tests.
- Avoid running test methods in the **same class** in parallel if they share `AtomicInteger`/probe state; or key probes by per-test `eventId`.
- If stopping a `@RabbitListener` container in a test, restart it in `finally` or use an isolated context.
- Never slap `@DirtiesContext` onto every method to "fix flakiness": recreating Spring contexts and containers is expensive; fix synchronization and state isolation first.

### 12.3. Synchronize After Ack, Not Before Ack

In the ACK test, `acked.offer(body)` comes **after `channel.basicAck(...)`**; placing `offer` before `basicAck` lets assertions finish before the ack is even sent. Even so, the Java client returning only means the frame was dispatched client-side; to prove broker processing, also assert `unacked` eventually drops to 0 or inspect queue behavior via broker metrics.

### 12.4. Avoid Accidental "False Positives"

- When testing DLQs, assert the exact payload/event ID and route—not merely `messages_ready > 0` (which could be leftover messages from an older test).
- When testing requeue, count handler invocations and verify the `redelivered` flag **when meaningful for that queue**, rather than just waiting for "a message arrived".
- When testing TTL retries, observe **at least two processing attempts** and the hop through the waiting queue, not just that the handler finished.
- When testing acks, do not check only "ready count == 0", because messages can still be unacked.
- With bounded retry policies, be clear whether the **initial attempt** counts toward `maxAttempts`.

## 13. Pre-Production Verification Matrix

| Scenario | Input / Fault Injection | Expectation | Measurement Point |
| --- | --- | --- | --- |
| Successful processing | Valid event | DB commits then ack; zero pending deliveries remain. | Handler signal, DB state, unacked. |
| Single handler failure | Transient exception | Requeue or retry per policy, then succeed. | Attempt counter, retry metadata, ack. |
| Poison message | Invalid schema payload | Reject without requeue; DLQ receives message. | DLQ payload, `x-death`, logs. |
| TTL retry queue | First attempt fails, next passes | Waiting queue holds message then routes back. | 2 attempts, TTL/DLX config, timeline. |
| Retries exhausted | Handler always fails | Stops retrying and lands in terminal DLQ; no infinite loop. | Retry budget, DLQ. |
| Consumer crashes before ack | Kill channel/connection | Message may redeliver; business logic is idempotent. | Event ID, DB count, redelivered, ack. |
| DB failure | SQL transaction rolls back | Not acked as success; retried per policy. | DB state, handler exception, queue/DLQ. |
| Producer loses confirm | Publish succeeds or unknown outcome | Retries with stable event ID; no duplicate side effects. | Confirms, returns, outbox. |
| Wrong routing key | Unroutable publish | Publisher returns/alerts; never silently marked delivered. | Mandatory returns, topology. |
| Missing DLX/binding | Reject poison message | Visible error/drop observed; topology alert triggered. | DLX/binding, DLQ count. |
| Broker restart | Stop/start container or network proxy | Listener recovers; unacked messages can redeliver. | Connection logs, consumer count, DB/idempotency. |

For quorum queues, add tests for **delivery limits**, DLX strategy, and delivery-count behavior for your RabbitMQ version. For classic queues, do not rely on quorum-specific redelivery limits. For both queue types, never treat a passing test on a local broker as guaranteeing production HA, disk alarms, network partitions, or heavy load.

## 14. Running the Test Suite and Troubleshooting Failures

With Maven Surefire properly configured for JUnit 5:

```bash
./mvnw -Dtest=AckRequeueRetryDlqTest test
```

With Gradle/JUnit Platform:

```bash
./gradlew test --tests 'example.amqp.AckRequeueRetryDlqTest'
```

These are **reference commands** not executed while authoring this guide. The machine must have a Testcontainers-compatible container runtime. Never force tests green by deleting assertions or bumping timeouts indefinitely when CI fails.

| Symptom | Troubleshooting Hints |
| --- | --- |
| Testcontainers fails to start RabbitMQ | Check Docker daemon, container permissions, image pull, and resource limits. |
| `ACCESS_REFUSED` from broker | Check user/vhost/`configure`/`write`/`read` permissions; verify test credentials were provisioned. |
| `PRECONDITION_FAILED` declaring queue | Queue name already exists with different arguments/DLX/TTL; test broker isn't isolated or declared twice. |
| Listener receives no messages | Check queue/binding, container state, vhost, startup, listener annotation, and Spring bean imports. |
| `basicAck` throws channel exception | Double-ack, wrong delivery tag, or tag used from a different channel. |
| Requeue test sees >2 attempts | Parallel tests/shared queue, infinite nack loop in code, or unrelated listener error. |
| DLQ test times out | Missing DLX, wrong binding routing key, dead-lettering failed, or another consumer drained DLQ. |
| TTL retry never returns | Consumer attached to waiting queue, wrong `x-message-ttl`, missing back DLX/binding, or queue declare error. |
| "Empty queue" test passes while unacked > 0 | Checked only `receive() == null` or `queueDeclarePassive().getMessageCount()`. |
| Flaky in CI | Race conditions, shared state, `sleep`-based waits, missing timeouts/diagnostics. |

When inspecting the test broker directly:

```bash
# If rabbitmqctl is available and running inside the test broker/container:
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers
```

Or query the RabbitMQ Management API `/api/queues/%2F/<queue-name>` on the Management port mapped by Testcontainers. Never hardcode host port 15672 because Testcontainers maps it dynamically.

## 15. Self-Assessment Questions

1. Why can mocking `RabbitTemplate` and `Channel` never confirm that a real queue dead-lettered a message?
2. In `Channel.basicNack(tag, false, true)`, what does the `true` argument mean? Why can it create a hot loop?
3. The `basicReject(tag, false)` call in the poison listener and retry listener looks identical—why do the messages go to different destinations?
4. Why should a DLQ test read back the exact payload and `x-death` instead of just checking that DLQ depth increased?
5. In TTL retry, why is `Thread.sleep(750)` unnecessary inside the listener?
6. Does `@RabbitListener(ackMode="MANUAL")` get auto-acked by the framework when the method returns?
7. Why does `receive(queue) == null` not prove the broker received an ack?
8. When the database committed yet the broker has not received the ack, what can a new consumer do, and how must we protect against it?
9. How does `RetryInterceptorBuilder.stateless().maxAttempts(3)` differ from three broker requeues?
10. To prevent flaky integration tests, which synchronization signals should replace a fixed sleep duration?

**Suggested answers:** (1) Mocks execute neither real protocol nor topology; (2) requests requeue, allowing immediate continuous redelivery; (3) the source queues have different DLX/bindings; (4) verifies the exact event and route rather than stale data; (5) the broker enforces TTL inside the waiting queue; (6) no, the application must ack/nack; (7) the message may already be delivered and sitting unacked; (8) redeliver; protect with event ID + idempotent DB transaction; (9) interceptor retries the handler within the same delivery including the first attempt, without telling the broker to requeue per attempt; (10) `BlockingQueue`, `CountDownLatch`, Awaitility, and eventually consistent broker/DB metrics.

## 16. Summary

**Testing ack, requeue, retry, and DLQ with a real broker** verifies protocol semantics that mocks cannot adequately test:

- **Ack:** listener completes and sends `basicAck`; the broker no longer holds the delivery as pending.
- **Requeue:** `basicNack(requeue=true)` makes the message redeliverable, but provides neither delay nor retry budget.
- **Retry:** TTL + DLX moves messages between work and waiting queues via real topology; production requires capped attempts and a terminal DLQ.
- **DLQ:** rejecting without requeue dead-letters only when exchanges/bindings/policies match; tests must assert the actual payload and headers.

Combining Testcontainers, Spring AMQP listeners, sleep-free synchronization, idempotency, database transactions, and broker metrics ensures asynchronous processing is reliable before production rollout. **An integration test is evidence of behavior under the tested configuration, not an automatic cross-RabbitMQ-and-database exactly-once guarantee.**

## References

- [Spring AMQP — Testing Support](https://docs.spring.io/spring-amqp/reference/testing.html): `spring-rabbit-test`, `RabbitListenerTestHarness`, `TestRabbitTemplate`, and listener testing strategies.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): ack modes, prefetch, requeue, and recovery.
- [Spring AMQP — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): `AmqpRejectAndDontRequeueException`, retry interceptors, and recoverers.
- [Testcontainers — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/): `RabbitMQContainer` and dynamic endpoints.
- [Testcontainers — JUnit 5 Quickstart](https://java.testcontainers.org/test_framework_integration/junit_5/): `@Testcontainers`, `@Container`, and lifecycle.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basicAck`, `basicNack`, `basicReject`, and redelivery.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): DLX, routing, `x-death`, and dead-lettering conditions.
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): message TTL, expired messages, and retry queues.
