# Testing Consumer ACK, NACK, Requeue, and Redelivery in RabbitMQ

## 1. Why Must Acknowledgements Be Tested as a Data Contract?

In the **Testing** chapter of the **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ** module, we do not merely verify that a publisher sends messages through exchanges, queues, bindings, and routing. Even more important is verifying **whether the broker retains, deletes, or routes messages as expected when the consumer succeeds or fails**.

A message might reach the consumer before the database commits; a consumer might commit to the DB and lose its connection before sending an ACK; or a handler might call `nack(requeue=true)` repeatedly and create a hot loop. These issues usually cannot be caught by unit tests calling a Java method once.

After this lesson, you will be able to:

1. Distinguish the behavior of `basicAck`, `basicNack`, `basicReject`, `requeue`, and `redelivered` in AMQP 0-9-1.
2. Design a **test matrix** covering success, transient errors, permanent errors, closed channels, lost connections, and consumer redelivery.
3. Use **JUnit 5 + Testcontainers + RabbitMQ Java Client** to run real integration tests, verifying the broker actually received ACKs/NACKs instead of just checking mock invocations.
4. Use Spring Boot/`@RabbitListener` with `AcknowledgeMode.AUTO` or `MANUAL` and verify corresponding requeue/DLQ policies.
5. Write **low-flakiness** tests using dedicated queues per test, bounded deadlines, clear stopping conditions, and no unintended listener contention.
6. Distinguish the **redelivery flag** from the number of times business processing occurred; use `eventId` and idempotency to verify data integrity.
7. Verify the impact of `prefetch`, multiple consumers, `multiple=true`, quorum delivery limits, and retry/DLX per broker version.
8. Establish acceptance criteria and monitoring metrics for systems using Java or Spring AMQP in production.

> **Scope:** This lesson tests **AMQP 0-9-1 consumer acknowledgements** (RabbitMQ Java Client and Spring AMQP). Publisher confirms also use `basic.ack`/`basic.nack`, but that is a **different** mechanism from consumer ACKs. RabbitMQ Streams uses its own offset tracking model rather than `Channel.basicAck(deliveryTag, ...)` as in AMQP 0-9-1.

## 2. Semantics to Understand Before Writing Tests

### 2.1. Delivery Tags Belong to a Channel, Not a Message ID

RabbitMQ assigns a monotonically increasing positive **delivery tag** for each delivery on **a specific channel**. The consumer uses the current delivery's tag to acknowledge on **the exact channel that received it**. When a message is redelivered over a different channel, the tag may differ.

```text
Queue orders.work
      |
      v
Channel A: deliveryTag=7, eventId=E-100
      |
      +-- DB commit succeeds --> basicAck(7,false) on Channel A

Or if Channel A drops before ACK:
      |
      v
Channel B: deliveryTag=3, eventId=E-100, redelivered=true
      |
      +-- idempotent check --> basicAck(3,false) on Channel B
```

Do **not** store `deliveryTag` as a deduplication key in the database; use a stable `eventId`/business operation ID. ACKing on the wrong channel, ACKing twice, or sending an invalid tag can make the broker return `PRECONDITION_FAILED - unknown delivery tag` and **close the channel**.

### 2.2. Commands to Test

| Command | Parameters | Expected broker outcome | Business condition |
| --- | --- | --- | --- |
| `basicAck(tag, false)` | `multiple=false` | Confirms **one delivery**; broker drops redelivery responsibility for it | Processing/commit succeeded |
| `basicAck(tag, true)` | `multiple=true` | Confirms **all unacked deliveries with tag ≤ tag on the same channel** | Certain all prior deliveries completed |
| `basicNack(tag, false, true)` | `multiple=false, requeue=true` | Returns message to queue so it can be redelivered | Transient error or deliberate work return |
| `basicNack(tag, false, false)` | `requeue=false` | Dead-lettered if suitable DLX exists; otherwise may be discarded | Stop processing on main queue |
| `basicReject(tag, true)` | `requeue=true` | Returns one delivery to queue; affects quorum delivery limit depending on version | Reject one delivery for retry |
| `basicReject(tag, false)` | `requeue=false` | Dead-lettered if configured, or discarded | Permanently invalid payload |
| Channel/connection closes while unacked | No ACK sent | Broker requeues unacknowledged deliveries (upon detecting failure) | Reprocessed by a healthy consumer |
| `basicConsume(queue, true, ...)` | `autoAck=true` | Broker considers delivery acknowledged upon dispatch; does not wait for handler | Only when message loss is acceptable if handler crashes |

**Note parameter names:** For `basicAck`, the second boolean is `multiple`, **not** `requeue`. For `basicNack`, the second boolean is `multiple` and the third boolean is `requeue`. `basicReject` has no `multiple`.

### 2.3. Assertions You Must Not Turn Into Test Assumptions

- `basicAck` **has no publisher-confirm-like response** for the consumer ACK itself. Tests should follow up with an RPC command such as `basicGet` on the same channel, or inspect queue state with a bounded wait; do not merely assert "the call threw no exception".
- `requeue=true` does not mean the message must be **redelivered immediately to the same consumer**. It may go to another consumer, and queue position may shift under contention.
- `Envelope.isRedeliver()` is normally **false** on first delivery and **true** after the message has been delivered and requeued; it is **not a counter**, nor does it prove business logic ran once.
- `x-death` is metadata for **dead-letter events**, not a default header incremented after every `nack(requeue=true)`. Use it to verify DLX, not as a global retry counter.
- Consumer errors do not automatically trigger dead-lettering if the application keeps requeueing; an explicit error policy is required.
- A test wanting to be sure a message was removed from a queue cannot look only at `Ready=0` when the message is **still Unacked** on another channel.

## 3. Delivery Lifecycle Seen from Integration Tests

```mermaid
flowchart TD
    Q["Message in queue: Ready"] --> D["Broker delivers to consumer"]
    D --> U["Unacknowledged"]
    U -->|"basicAck(tag,false)"| A["Delivery complete, no requeue"]
    U -->|"basicNack(tag,false,true)"| R["Requeue"]
    U -->|"basicReject(tag,true)"| R
    R --> Q
    U -->|"basicNack(tag,false,false)"| X["Dead-letter if DLX, else discard"]
    U -->|"basicReject(tag,false)"| X
    U -->|"Channel/connection closes"| R
    X --> L["DLQ or discarded"]
```

A good integration test checks **initial state → action → observable outcome → cleanup**. Tests should not merely verify `channel.basicAck(...)` via Mockito and claim the broker deleted the message.

### 3.1. Priority Scenarios

| ID | Setup | Action | Key assertion |
| --- | --- | --- | --- |
| ACK-01 | Fresh queue, 1 message | `basicGet(autoAck=false)`, `basicAck(tag,false)` | No remaining message to receive; no redelivery |
| ACK-02 | Fresh queue, 2 messages | ACK first tag, do not ACK second tag | Only first delivery completes; second stays unacked |
| NACK-01 | 1 message, no other consumer | `basicNack(tag,false,true)` | Same `eventId` received again, redelivered flag set |
| NACK-02 | Source queue has DLX and DLQ | `basicNack(tag,false,false)` | Message appears in DLQ, does not return to source |
| REJECT-01 | Source queue has DLX/DLQ | `basicReject(tag,false)` | DLQ receives message with death metadata |
| REJECT-02 | 1 message | `basicReject(tag,true)` | May redeliver, subject to queue policy/delivery limit |
| CLOSE-01 | Unacked message | Close **receiving channel** before ACK | Another channel receives the same eventId again |
| CLOSE-02 | Unacked message | Close connection or kill consumer | Broker can redeliver upon detecting lost connection |
| INVALID-01 | Message received on channel A | ACK A's tag on channel B | B does not ACK A's delivery; may fail with unknown delivery tag/close B |
| INVALID-02 | Already-acked delivery | ACK that tag again | Protocol exception, channel closes |
| BATCH-01 | Multiple messages on same channel | ACK last tag with `multiple=true` | All unacked deliveries with tag ≤ last tag are ACKed |
| BATCH-02 | Asynchronous/out-of-order processing | Batch ACK when a lower tag is still unfinished | Test exposes **unsafety**; never put this pattern in production |
| SPRING-01 | `AUTO` listener | Method returns after DB commit | Container ACKs after successful processing |
| SPRING-02 | Listener errors, `defaultRequeueRejected=false` | Throw exception | Message rejected without requeue and routed to DLQ if configured |
| QUORUM-01 | Quorum queue with delivery limit | Repeated `basic.reject`/failures | Classified per broker version; message can dead-letter when limit reached |
| RECOVERY-01 | Crash after DB commit before ACK | Restart consumer | Duplicate delivery, yet DB applies only once |
| LOAD-01 | Prefetch + multiple consumers | NACK/requeue under high load | No lost messages, no assumptions about returning to same consumer or original order |

## 4. Choosing Test Levels: Unit, Broker Integration, and Resilience

### 4.1. Unit Tests

Verify **business decisions** independently of RabbitMQ:

- Does the handler classify valid payloads, transient errors, and permanent errors properly?
- Does error classification choose `ACK`/`REQUEUE`/`DEAD_LETTER` properly?
- Does the idempotency service skip side effects on duplicate `eventId`?
- Does the retry state machine bound attempt counts and delays accurately?

With Mockito, you can verify code calls `basicAck` with the exact tag, but that is **not proof the broker executes the ACK**. Extract decision logic into unit-testable components so integration tests can focus on AMQP.

### 4.2. Integration Tests with a Real Broker

Use RabbitMQ via **Testcontainers**:

- Create a fresh/isolated queue per test.
- Publish a message with a unique ID.
- Fetch delivery via `basicGet(queue,false)` or register a real consumer.
- Call ack/nack/reject on the **originating channel**.
- Re-read the queue/DLQ or wait for redelivery with a bounded condition.
- Close connections/queues after the test to prevent cross-contamination.

Pros: tests genuinely traverse the AMQP protocol, broker routing, nack/requeue, and DLX.

### 4.3. Resilience / Chaos Tests

To verify production-readiness, add tests for lost connections, killed consumers, broker restarts, quorum queue leader failovers, and multi-consumer contention. These tests are heavy and belong in an isolated environment or separate CI group; do not make every unit test depend on non-deterministic network timing.

## 5. Setting Up JUnit 5 + Testcontainers RabbitMQ

### 5.1. Dependencies

Example Maven project using **JUnit Jupiter**, **Testcontainers**, and **RabbitMQ Java Client**. Exact versions should be managed by your project's dependency management/BOM:

```xml
<dependencies>
    <dependency>
        <groupId>com.rabbitmq</groupId>
        <artifactId>amqp-client</artifactId>
    </dependency>

    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>

    <!-- For Testcontainers 1.x line, artifacts/packages as below. -->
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
</dependencies>
```

If using **Spring Boot**, `spring-boot-starter-test` normally provides JUnit 5 and assertion libraries; `spring-boot-starter-amqp` provides Spring AMQP and the Java Client. You can add `spring-rabbit-test` for `@RabbitListenerTest`/listener test harness utilities.

**Version note:** Testcontainers **2.x** moved several container modules to new packages, e.g., `org.testcontainers.rabbitmq.RabbitMQContainer` instead of 1.x's `org.testcontainers.containers.RabbitMQContainer`. The test snippets below target the **Testcontainers 1.x** API; if your project is on 2.x, update imports/dependencies according to your version's guide. Do not mix 1.x and 2.x code in the same module.

### 5.2. Docker Image

Use a **pinned** RabbitMQ tag in CI, e.g., `rabbitmq:4.3-management` if available in your chosen registry. Avoid `latest` because broker upgrades can change behavior, especially **4.3 quorum delivery-limit**.

```text
Test JVM
  |
  +-- Testcontainers -> RabbitMQ Docker image (AMQP port mapping)
  |
  +-- JUnit test -> Java Client Connection -> channel -> test queue
```

Requires a Docker daemon or compatible runtime; tests cannot run if the CI environment lacks permission to launch containers. Pin the image digest if your organization requires stricter reproducibility, and verify results against the exact RabbitMQ version used in production.

## 6. Integration Test Code: ACK, NACK, DLX, and Redelivery

Here is a **fairly complete JUnit 5 class** for the RabbitMQ Java Client. Each test creates its own server-named queue (`queueDeclare("",...)`), isolated from active listeners. Test queues are **exclusive, auto-delete, non-durable**, suitable for lab experiments only—**never a substitute for durable/quorum topology in production**.

### 6.1. `ConsumerAcksIT` Class

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class ConsumerAcksIT {

    @Container
    static final RabbitMQContainer BROKER =
        new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:4.3-management"));

    private Connection newConnection() throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(BROKER.getHost());
        factory.setPort(BROKER.getAmqpPort());
        factory.setUsername(BROKER.getAdminUsername());
        factory.setPassword(BROKER.getAdminPassword());
        factory.setAutomaticRecoveryEnabled(false); // control test shutdown
        return factory.newConnection("consumer-acks-test");
    }

    private static String newQueue(Channel channel) throws Exception {
        return channel.queueDeclare(
            "", false, true, true, null).getQueue();
    }

    private static void publish(Channel channel, String queue, String body)
            throws Exception {
        channel.basicPublish(
            "", queue, null, body.getBytes(StandardCharsets.UTF_8));
    }

    /**
     * Bounded polling via basicGet. No competing consumers.
     * No auto-ack: test decides terminal ack/nack.
     */
    private static GetResponse getEventually(
            Channel channel, String queue, Duration timeout)
            throws Exception {

        long deadline = System.nanoTime() + timeout.toNanos();
        while (System.nanoTime() < deadline) {
            GetResponse response = channel.basicGet(queue, false);
            if (response != null) {
                return response;
            }
            Thread.sleep(25);
        }
        return null;
    }

    @Test
    void ack_singleDelivery_isRemoved() throws Exception {
        try (Connection connection = newConnection();
             Channel channel = connection.createChannel()) {

            String queue = newQueue(channel);
            publish(channel, queue, "event-ack-1");

            GetResponse received = getEventually(
                channel, queue, Duration.ofSeconds(5));
            assertNotNull(received);
            assertEquals("event-ack-1",
                new String(received.getBody(), StandardCharsets.UTF_8));

            long tag = received.getEnvelope().getDeliveryTag();
            channel.basicAck(tag, false);

            // basicGet is an RPC executed after ack on the SAME channel:
            // the prior command was already processed in channel order.
            assertNull(channel.basicGet(queue, false));
        }
    }

    @Test
    void nack_requeueTrue_causesRedelivery() throws Exception {
        try (Connection connection = newConnection();
             Channel channel = connection.createChannel()) {

            String queue = newQueue(channel);
            publish(channel, queue, "event-nack-1");

            GetResponse first = getEventually(
                channel, queue, Duration.ofSeconds(5));
            assertNotNull(first);
            assertFalse(first.getEnvelope().isRedeliver());

            channel.basicNack(
                first.getEnvelope().getDeliveryTag(), false, true);

            GetResponse again = getEventually(
                channel, queue, Duration.ofSeconds(5));
            assertNotNull(again);
            assertEquals("event-nack-1",
                new String(again.getBody(), StandardCharsets.UTF_8));
            assertTrue(again.getEnvelope().isRedeliver());

            // New delivery has a new tag; ack that exact new delivery.
            channel.basicAck(
                again.getEnvelope().getDeliveryTag(), false);
            assertNull(channel.basicGet(queue, false));
        }
    }

    @Test
    void nack_requeueFalse_deadLettersToDlq() throws Exception {
        try (Connection connection = newConnection();
             Channel channel = connection.createChannel()) {

            // Default exchange "" routes by queue NAME.
            String deadQueue = newQueue(channel);
            Map<String, Object> args = Map.of(
                "x-dead-letter-exchange", "",
                "x-dead-letter-routing-key", deadQueue
            );

            String source = channel.queueDeclare(
                "", false, true, true, args).getQueue();
            publish(channel, source, "event-dead-1");

            GetResponse original = getEventually(
                channel, source, Duration.ofSeconds(5));
            assertNotNull(original);

            channel.basicNack(
                original.getEnvelope().getDeliveryTag(), false, false);

            // Does not return to source.
            assertNull(channel.basicGet(source, false));

            // Routed via DLX to the declared dead-letter queue.
            GetResponse dead = getEventually(
                channel, deadQueue, Duration.ofSeconds(5));
            assertNotNull(dead);
            assertEquals("event-dead-1",
                new String(dead.getBody(), StandardCharsets.UTF_8));
            assertNotNull(dead.getProps().getHeaders());
            assertTrue(dead.getProps().getHeaders().containsKey("x-death"));

            channel.basicAck(
                dead.getEnvelope().getDeliveryTag(), false);
        }
    }

    @Test
    void unacked_delivery_returnsWhenReceivingChannelCloses()
            throws Exception {

        try (Connection connection = newConnection();
             Channel setup = connection.createChannel()) {

            String queue = newQueue(setup);
            publish(setup, queue, "event-channel-close-1");

            // Channel only receives the message and does NOT ACK.
            try (Channel receiving = connection.createChannel()) {
                GetResponse first = getEventually(
                    receiving, queue, Duration.ofSeconds(5));
                assertNotNull(first);
                assertFalse(first.getEnvelope().isRedeliver());
            } // Closing receiving -> broker requeues unacked delivery.

            // Still the same connection, but a DIFFERENT CHANNEL.
            try (Channel replacement = connection.createChannel()) {
                GetResponse again = getEventually(
                    replacement, queue, Duration.ofSeconds(5));
                assertNotNull(again);
                assertTrue(again.getEnvelope().isRedeliver());
                assertEquals("event-channel-close-1",
                    new String(again.getBody(), StandardCharsets.UTF_8));

                // Do not reuse the old delivery tag; use the new delivery's tag.
                replacement.basicAck(
                    again.getEnvelope().getDeliveryTag(), false);
            }
        }
    }
}
```

**Meaning of the four tests:**

- **ACK:** once the broker processes the ACK, the message is not received again.
- **NACK + requeue:** the same payload/event ID is redelivered with `redelivered=true`; it is a **new delivery**, requiring a new tag ACK.
- **NACK + no requeue:** the message is dead-lettered via the default exchange `""` to the target queue if DLX/routing is declared properly; the death header confirms the dead-letter event.
- **Channel close:** no `basicNack` is needed; closing a channel with an outstanding delivery lets RabbitMQ requeue it. ACK must run on the channel that received **the current delivery**.

### 6.2. Why Does the Example Use `basicGet` Instead of `@RabbitListener`?

`basicGet(queue, false)` gives the test explicit control over **the exact moment of receiving** a delivery and holding a message unacknowledged. That makes it easy to test ack/nack and channel close without callbacks running concurrently.

Do **not** treat `basicGet` as a typical production consumer design: rapid polling burdens the broker/RPCs, and callback models like `basicConsume` or `@RabbitListener` are normally better suited. To verify Spring listener integration, add a separate test group as in section 8.

### 6.3. Why Not Call `Thread.sleep(5_000)` and Assert the Queue?

Fixed waits slow tests down even when the broker responds in 20 ms, while remaining flaky on slow CI. `getEventually` above uses a **5-second deadline and short polling intervals**: the test stops as soon as the condition holds; if the deadline expires, it fails cleanly.

With `basicConsume` callbacks, use `CountDownLatch`/`BlockingQueue` with `await(timeout)` or Awaitility. Never write `while(true)` without a deadline.

**Polling warning:** `basicGet(..., false)` pulls a message out in an unacknowledged state. Each polling check should receive at most one real delivery and then **ack/nack explicitly**, without letting a helper silently consume multiple messages and skew assertions.

## 7. Additional Tests for `basicReject`, Double ACK, and `multiple`

### 7.1. What Does `basicReject(tag, false)` Mean?

With a source queue configured with a DLX, you can substitute in the third test:

```java
channel.basicReject(
    original.getEnvelope().getDeliveryTag(),
    false // do not requeue
);
```

The expected result is similar: dead-lettered to the DLQ if topology is right, or discarded if there is no DLX. If the test creates no DLX, **do not conclude the message is "safely stored somewhere"** simply because the source queue is empty.

With `basicReject(tag, true)`, the message can be redelivered, serving a similar retry intent. However, on newer quorum queue versions, `basicReject` may **increment the delivery count**, whereas `basicNack(requeue=true)` has different semantics since RabbitMQ 4.3; see section 10.

### 7.2. Double ACK Must Be Tested as a Protocol Error

```java
long tag = first.getEnvelope().getDeliveryTag();
channel.basicAck(tag, false);
channel.basicAck(tag, false); // INTENTIONALLY WRONG: double ack
```

`basicAck` is a one-way frame, so exceptions may be processed **asynchronously** after the second line. A test that simply wraps the second ACK in `assertThrows` may **miss the error**. A proper test should:

1. Use a **dedicated channel** in the destructive test, never shared with other tests.
2. Register a `ShutdownListener` on the channel or follow up with an AMQP RPC to detect the closed channel.
3. Wait with a bounded `CountDownLatch` and inspect the shutdown reason `PRECONDITION_FAILED` / `unknown delivery tag`.
4. Verify the test does not accidentally close the **suite's shared connection**; because this is a **channel-level** protocol exception.

Never run intentional double-ACK tests against a production broker or a channel processing real orders.

### 7.3. ACKing on the Wrong Channel

If channel A received tag `5` while channel B does not hold delivery tag `5`:

```java
channelB.basicAck(5L, false); // WRONG: delivery was received on A
```

this can trigger `PRECONDITION_FAILED` and close B. Worse, if B also happens to have an outstanding tag 5, it can **ACK the wrong delivery** on B. Tests must ensure consumer helpers always use **the channel obtained from the callback**, never `Connection.createChannel()` to "ACK on its behalf".

### 7.4. `multiple=true`: Only When All Prior Deliveries Are Done

```text
Channel A holds:
tag=10 -> DB commit OK
tag=11 -> DB still running
tag=12 -> DB commit OK

basicAck(12,true) => acks 10, 11, 12 on Channel A ITSELF
                       ^
                       | DANGER: tag 11 not committed yet
```

In tests, set up out-of-order task completion and verify the application only sends `basicAck(tag,false)` for completed tasks, never `basicAck(...,true)` when gaps exist.

**Never write a test that intentionally loses data and treat that as expected behavior.** Tests should flag `multiple=true` as unsafe under out-of-order processing and verify that the adapter/protocol coordinator prevents it.

## 8. Testing `@RabbitListener` in Spring AMQP

### 8.1. `AUTO` Differs from Broker `autoAck`

Spring AMQP has three `AcknowledgeMode` options:

| Mode | When does the broker treat a delivery as handled? | Test focus |
| --- | --- | --- |
| `AUTO` | Container normally ACKs after listener finishes successfully; errors handled by error handler | Assert DB commit/side effect + no redelivery |
| `MANUAL` | Listener calls `Channel.basicAck/basicNack/basicReject` | Assert each ack/nack branch and DLQ |
| `NONE` | Broker does not wait for consumer ACK (AMQP autoAck) | Crash tests can lose messages; do not use for at-least-once work |

**Spring's `AcknowledgeMode.AUTO` does not mean RabbitMQ's `autoAck=true`.** It means the container automatically acknowledges based on callback outcome. Learners must distinguish these to avoid writing wrong tests.

### 8.2. Test Factory Using Manual Acknowledgement

Example with Spring Boot and `spring-boot-starter-amqp`:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ManualAckTestConfig {

    @Bean
    SimpleRabbitListenerContainerFactory manualAckFactory(
            ConnectionFactory connectionFactory) {
        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(1);
        factory.setConcurrentConsumers(1);
        return factory;
    }
}
```

Listener simulating three branches **by payload**:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class DecisionListener {

    @RabbitListener(
        queues = "testing.decisions",
        containerFactory = "manualAckFactory"
    )
    public void consume(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();
        String body = new String(
            message.getBody(), java.nio.charset.StandardCharsets.UTF_8);

        if (body.startsWith("ACK:")) {
            // Production: wait until DB/side effect commit finishes.
            channel.basicAck(tag, false);
            return;
        }

        if (body.startsWith("REQUEUE:")) {
            // API demo. Production: bounded retry/backoff to avoid requeue loops.
            channel.basicNack(tag, false, true);
            return;
        }

        if (body.startsWith("DEAD:")) {
            // Only enters DLQ if the queue has a matching DLX binding.
            channel.basicReject(tag, false);
            return;
        }

        // Malformed data: treat as permanent failure.
        channel.basicReject(tag, false);
    }
}
```

**This is a fixture illustrating semantics**, not code to deploy verbatim in production: a `REQUEUE:...` message will continuously return to the queue and can saturate CPU/network. In integration tests, limit requeues with a test counter **and ensure the callback stops**, or use a stateful listener keyed by `eventId` that ACKs on the second delivery.

### 8.3. Never Compete with an Active Listener Using `basicGet`

Suppose a test enables `@RabbitListener(queues="testing.decisions")` and also calls `basicGet("testing.decisions", false)` to "peek if the message is still there". Both consumers **compete** on the same queue: the test can steal the message before the listener, or the listener can grab it so the test sees `null` even while unacked.

Better pattern:

- **Native acknowledgement tests:** do not start listeners on the same queue; use controlled `basicGet` as in section 6.
- **Spring listener tests:** publish with a unique `eventId`, wait for a **business observation** (DB row, in-memory test observer, latch, target DLQ), and never attach another polling consumer to the queue being processed.
- Use a dedicated queue per test (or per class) and clean up DLQ/state explicitly.
- If you must verify a listener received a message before ACKing, use a controlled test hook like `CountDownLatch` at callback start/end, combined with broker metrics or channel lifecycle, rather than guessing delays with `Thread.sleep`.

### 8.4. Testing Errors According to Container Policy

When a listener throws an exception under `AUTO`, the container delegates to its error handler:

- Default `defaultRequeueRejected=true` can requeue failing messages, creating a loop if the error is unresolved.
- `defaultRequeueRejected=false` instructs not requeueing rejected messages; with a DLX, messages can move to the DLQ.
- `AmqpRejectAndDontRequeueException` normally forces reject without requeue for that specific case.
- `ImmediateRequeueAmqpException` can request requeue even if the container default does not requeue.
- `ConditionalRejectingErrorHandler` can classify certain fatal errors before the listener method is invoked, such as payload conversion failures.

Tests must verify **container logic** against a real broker, because unit tests invoking the Java method directly bypass Spring's error handler, acknowledgement, and retry interceptor.

### 8.5. When to Use `spring-rabbit-test`

Spring AMQP provides `spring-rabbit-test` and `@RabbitListenerTest` to observe/test listeners via spies/captors. It is handy when verifying **what data a listener method receives** without manually writing all wiring.

However, `@RabbitListenerTest`/Mockito does not replace real-broker tests for:

- Whether queues and bindings are right.
- Whether messages actually requeue or dead-letter.
- Whether channels close on double ACK/invalid delivery tags.
- Redelivery after crashes/connection loss.

**Strategy:** use unit/spy tests for application code and RabbitMQ integration tests for broker semantics; finally run resilience tests for failover.

## 9. Verifying At-Least-Once via Crash After DB Commit, Before Consumer ACK

This is the most important test for assessing **business reliability**, distinct from testing raw `basicNack` calls.

### 9.1. Timeline That Creates a Legitimate Duplicate

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant A as Consumer A
    participant DB as Database
    participant B as Consumer B
    Q->>A: Deliver eventId=E-500 (tag=17)
    A->>DB: INSERT processed_event E-500 + update business state
    DB-->>A: COMMIT OK
    Note over A: A is killed before sending ACK
    Q-->>Q: Detects connection closed, requeues unacked
    Q->>B: Redeliver E-500 (tag=2)
    B->>DB: INSERT processed_event E-500 (unique)
    DB-->>B: Already processed, skip side effects
    B->>Q: basicAck(tag=2, false)
```

### 9.2. Criteria for a Resilience Test

The test must not assert "the listener was invoked only once"—**that is false under redelivery**. It should assert:

1. `eventId=E-500` may be **delivered ≥ 2 times** (when fault injection hits the right spot).
2. The `processed_events` table has **exactly one row** for that event ID.
3. Business side effects (balance increase, invoice insert, inventory update, etc.) occur **exactly once** in the DB.
4. The subsequent delivery is validly ACKed and the queue holds no outstanding delivery for that event.
5. Logs/metrics correlate attempts, delivery tag/channel, `eventId`, and the redelivered flag.

**Designing a test that controls the crash point:** place a hook immediately **after DB commit and before ACK**, using a latch or failpoint so the test kills the process/closes the channel deterministically. Do not use `Thread.sleep(3000)` and hope the crash hits the window.

### 9.3. Sample Idempotent Transaction

```sql
-- Illustrative schema:
CREATE TABLE processed_events (
    event_id VARCHAR(100) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);

-- Within the SAME business transaction:
-- 1. INSERT event_id into processed_events (unique).
-- 2. If event already exists, skip applying side effects.
-- 3. If new, update business tables.
-- 4. COMMIT.
-- 5. Only after commit, ACK the message.
```

With PostgreSQL you can use `INSERT ... ON CONFLICT DO NOTHING` to check idempotency, while protecting side effects in the same transaction and handling worker races. Do not put `processed_events` in a separate database and assume both DBs commit atomically.

## 10. Quorum Queues and Delivery Limits: Version-Dependent Tests

RabbitMQ quorum queues provide **poison message handling** and delivery limits. However, semantics **vary across versions**:

- RabbitMQ **4.0+** defaults to `delivery-limit=20` for quorum queues if unconfigured.
- Through **RabbitMQ 4.2**, `basic.nack(requeue=true)` could increment the counter used for delivery limits.
- **Starting in RabbitMQ 4.3**, delivery limits rely on `delivery-count` rather than `acquired-count`; returning a delivery via `basic.nack(requeue=true)` **does not increment delivery-count**. `basic.reject(requeue=true)` and channel/connection failures can increment delivery count under the updated rules.
- `x-delivery-count` and `x-acquired-count` are useful headers in matching quorum queue versions; `x-acquired-count` was introduced in RabbitMQ 4.3 to report how many times a message was assigned/acquired.
- Reaching the delivery limit dead-letters if a matching DLX is configured, or drops the message per configuration; **it does not automatically land safely in a DLQ**.

### 10.1. A Common Flawed Test

```text
for attempt = 1..20:
    consumer.basicNack(tag, false, true)
expect: after 20 nacks, message surely enters DLQ
```

This is **not** a stable expectation on RabbitMQ 4.3+. The test can fail because `basicNack` does not consume the delivery limit. If the business rule requires "retry at most 5 times then DLQ", you need an **application retry strategy** or to use the failure/dead-letter mechanism specifically supported by that broker version.

### 10.2. How to Write a Proper Quorum Integration Test

1. Create a **durable, non-exclusive, non-auto-delete** quorum queue with a suite-unique name. Run against a pinned broker version.
2. Declare a small `x-delivery-limit` (e.g., 3), DLX/DLQ, and clear routing.
3. Publish a message with a unique ID; test consumption using `basicGet` or `basicConsume`.
4. For **explicit rejection**, call `basicReject(tag,true)` to illustrate an unsuccessful delivery; verify against the broker version docs.
5. For **nack requeue**, call `basicNack(tag,false,true)` and assert redelivery can occur, **without asserting** it must dead-letter after N times on 4.3+.
6. Inspect death headers and delivery/acquired headers when present; avoid hardcoding exact counts or ordering if other redelivery sources exist.
7. ACK final deliveries or let DLX handle them, and clean up test queues/DLQs by their unique names.

When running on a cluster, a **single node** does not prove replication and quorum safety. Leader failover tests require a real cluster, fault injection, and quorum majority validation.

## 11. Prefetch, Multiple Consumers, and Test Determinism

### 11.1. Requeue Does Not Guarantee Returning to the Same Consumer

With competing consumers A and B:

```text
RabbitMQ queue
  |
  +-- delivery E-1 --> Consumer A
  |                    A nack(requeue=true)
  |
  +-- E-1 may reach Consumer B before A receives it again
```

Tests must therefore identify **messages by `eventId`**, rather than requiring `consumerTag` to remain unchanged. When multiple consumers run, delivery/completion order can also differ from publish order.

### 11.2. Observable Prefetch Testing

To verify `prefetchCount=1`:

1. Create a dedicated queue and a manual-ACK consumer with `basicQos(1)`.
2. Publish two messages `E-1`, `E-2`.
3. The E-1 callback holds the delivery unacked using a latch.
4. Assert E-2 **is not dispatched before E-1 is ACKed** within a bounded timeout window, with only one consumer on the queue.
5. Release the latch, ACK E-1, and observe E-2 arriving.
6. Clean up the latch in `finally` so the test does not hang if assertions fail.

Do **not** use a single `Thread.sleep` to conclude "E-2 never arrives"—negative assertions must always be bound to a **finite time window** and clear preconditions.

### 11.3. Strict Round-Robin Tests Are Usually Flaky

RabbitMQ dispatches messages based on prefetch, consumer credit, processing latency, and subscription timing. A test asserting "message 1 to A, 2 to B, 3 to A" is not a durable contract across all versions/configs.

Instead assert:

- Every `eventId` eventually has a valid outcome.
- No messages are lost across nack/requeue/failover.
- No duplicate side effects occur, even if delivery counts exceed one.
- Prefetch metrics/limits behave appropriately at the broker level under test control.

## 12. Avoiding Flaky Tests: Execution Principles

| Source of flakiness | Anti-pattern | Fix |
| --- | --- | --- |
| Leftover messages from previous test | Sharing `orders.work` across tests | Create dedicated/unique queue names, clean up |
| Listener competing with `basicGet` | Test polls queue while listener runs | Separate native tests from Spring listener tests |
| Waiting via fixed sleep | `sleep(1s)` then assert DLQ | Awaitility/latch or polling with deadline |
| Not waiting for topology creation | Publishing before binding exists | Declare/verify queue+binding before publishing |
| Asserting only `convertAndSend` didn't throw | Unroutable publish | Publisher confirms + mandatory/returns in routing-critical tests |
| Callback/ack race | Assert queue state right after async publish | Wait for specific result via bounded condition |
| Relying on `getMessageCount()` with unacked | Treating `Ready=0` as already ACKed | Inspect both delivery/channel and queue Unacked |
| Sharing connection/channel across tests | Intentional double ACK closes shared channel | Isolate tests; dedicated connection/channel |
| Automatic recovery enabled in kill-channel test | Client auto-recovers making test hard to measure | Disable recovery in controlled protocol/close tests |
| Quorum test without pinned broker version | Nack delivery-count shifts between CI and local | Pin RabbitMQ version, test version-specific semantics |
| Hot retry loop | Failing message continuously requeues in fixture | Limit attempts, delayed retry, latch to stop consumer |
| Asserting `deliveryTag` stays constant across redelivery | Tags are channel-scoped | Compare `eventId`, grab tag per delivery |
| End-to-end test checking too many conditions | One test mixing DB, DLX, network, 10 consumers | Split integration tests from resilience test groups |
| Fake container readiness | Port open before broker ready to declare | Rely on Testcontainers readiness and health/declare RPCs |

### 12.1. Cleanup Rules

```java
try (Connection c = factory.newConnection();
     Channel ch = c.createChannel()) {
    // declare queue, publish, consume, assert, ack/reject
} // channel and connection close safely in order
```

If a suite creates durable queues with fixed names, delete the owned test resources **after verification**; never delete queues in shared environments. Using a dedicated test vhost/cluster is best. Never run intentional protocol errors or network kills on production RabbitMQ.

### 12.2. Signs of Low-Value Tests

- Verifying a mock was called without asserting broker message state.
- Asserting `Ready=0` right after consumer receipt, ignoring `Unacked`.
- Requiring redelivery within 1 ms.
- Letting a helper return false without failing the test on timeout.
- Sending the same event code repeatedly with no correlation/eventId to distinguish deliveries.
- Omitting timeouts on `Future`, `Latch`, `getEventually`, or test APIs.
- Using `basicAck(tag,true)` in multi-worker tests without tracking outstanding tag ranges.
- Treating `redelivered=false` as proof a message was **never** processed elsewhere.

## 13. Outcomes to Observe in RabbitMQ Management

When verifying outside code:

| Metric/phenomenon | Meaning | Note |
| --- | --- | --- |
| `messages_ready` | Messages waiting to be delivered | Excludes unacked deliveries |
| `messages_unacknowledged` | Deliveries handed out by broker, not yet ACKed | Grows if handlers hang or tests forget to ACK |
| `messages_total` | Observed Ready + Unacked sum | Varies by sampling and timing |
| Delivery/ack rates | Rate of broker deliveries and ACKs received | Does not replace business assertions |
| Redelivery rate | Messages redelivered | Increases on nack/requeue or consumer crashes |
| DLQ depth | Failed messages dead-lettered to target queue | Depends on accurate DLX/binding |
| Consumer count | Registered consumers | Does not prove successful processing |
| Channel closures | Channels closed due to errors or intentionally | Diagnoses double ACK/unknown delivery tag |

Management metrics have update latency; unit/integration tests should not assert UI values changing **instantaneously**. Prefer AMQP RPCs/DB reconciliation, reserving metrics for operational monitoring and chaos tests.

Suggested log format:

```text
RECEIVED eventId=E-100 channel=5 tag=21 redelivered=false
PROCESSING_FAILED eventId=E-100 failure=TRANSIENT
NACK_SENT eventId=E-100 channel=5 tag=21 multiple=false requeue=true
RECEIVED eventId=E-100 channel=5 tag=22 redelivered=true
DB_COMMITTED eventId=E-100
ACK_SENT eventId=E-100 channel=5 tag=22 multiple=false
```

**`ACK_SENT` is not a synchronous broker acknowledgement of the ACK.** Consumer ACK is a one-way frame with no separate success reply; after network loss, the message can still be redelivered. Never log sensitive bodies, passwords, or tokens in test logs/CI artifacts.

## 14. Extended Practice Exercises

### Exercise A — Comparing `AUTO` and `MANUAL`

Create two Spring listeners running sequentially on dedicated test queues.

- With `AUTO`, the listener commits to the DB and returns. Assert DB state and no redelivery on success.
- With `MANUAL`, finish processing but **intentionally hold off on ACKing** in a latched test, observe Unacked; then ACK on the exact channel.
- Trigger errors in both listeners and check differing requeue policies.
- Stop the listener/close the channel while unacked, and verify the message is redelivered.

**Criteria:** explain why `AcknowledgeMode.AUTO` is not equivalent to broker `autoAck=true`.

### Exercise B — Testing Retry and DLQ

1. Create a source queue with `x-dead-letter-exchange`/routing to a DLQ.
2. Publish a message with a malformed body.
3. Consumer identifies a permanent failure and calls `basicReject(tag,false)`.
4. Assert the message is in the DLQ and death headers carry the right reason.
5. Replay in a controlled manner after fixing data, without infinitely republishing from the DLQ handler itself.
6. Verify the message is processed idempotently.

**Criteria:** do not rely on "the message vanished from source"—prove **the message reached the dead-letter destination**.

### Exercise C — Crash Between Commit and ACK

1. Use a test DB with a unique constraint on `eventId`.
2. Worker A receives the event, commits the transaction, and is killed/closes its channel before ACK.
3. Worker B receives the same `eventId` again.
4. Assert the DB side effect happens only once, and B ACKs the new delivery.
5. Count deliveries and log the redelivered flag.

**Criteria:** **at-least-once delivery** does not cause **double business effects**.

### Exercise D — Testing Concurrency and Prefetch

1. Configure 2 consumers with prefetch 1 then 10, and publish 100 events with IDs.
2. Intentionally delay one event on consumer A; let B continue processing.
3. Nack-requeue 1 message and observe which consumer receives it again.
4. Assert the full set of IDs completed successfully, without asserting fixed consumption order.
5. Measure processing time, Unacked count, and redelivery rate.

**Criteria:** demonstrate consumer contention and prefetch limits without relying on thread-scheduling assumptions.

### Exercise E — Quorum Queue Version 4.3

1. Create a quorum queue with `delivery-limit=3` and an explicit DLQ in a test environment.
2. Compare outcomes after multiple `basicNack(requeue=true)` calls versus `basicReject(requeue=true)`.
3. Inspect `x-delivery-count` and `x-acquired-count` where supported by the broker.
4. Compare against RabbitMQ 4.2 in another test profile if planning an upgrade.
5. Redesign application retries if relying on nack to consume the delivery limit.

**Criteria:** do not assume `nack(requeue=true)` automatically routes messages to the DLQ after N attempts on RabbitMQ 4.3+.

## 15. Self-Check Questions

1. **Why must `basicAck(tag,false)` be called on the channel that received the message?** — Delivery tags are scoped strictly to that channel; ACKing on the wrong channel can close the channel or affect another delivery.
2. **Does calling `channel.basicAck(...)` without throwing prove the broker processed the message?** — No. Consumer ACK is a one-way command; inspect state via the broker or business destination.
3. **Does `basicNack(tag,false,true)` mean retry after 5 seconds?** — No. It requeues immediately and can be redelivered right away; delayed retries need a different mechanism.
4. **Does `basicNack(tag,false,false)` guarantee the message reaches the DLQ?** — Only when DLX, bindings, target, and permissions are valid; otherwise it may be discarded.
5. **What happens when a channel with unacked messages closes?** — The broker requeues unacknowledged deliveries once the channel closure/loss is detected.
6. **Does `redelivered=true` indicate how many times processing ran before?** — No. It is a boolean flag showing the delivery was previously dispatched and requeued, not a business counter.
7. **Can `x-death` count every `nack(requeue=true)`?** — No, `x-death` reflects dead-letter events.
8. **Why does `Ready=0` not prove the queue has been fully processed?** — Messages can still sit Unacked with a consumer.
9. **Why shouldn't an integration test call both `basicGet` and `@RabbitListener` on the same queue?** — Both consumers compete; the test may steal messages from the listener.
10. **How does `basicAck(tag,true)` differ?** — Confirms all unacked deliveries with tag ≤ tag on the same channel, which is dangerous under out-of-order processing.
11. **How does Spring `AcknowledgeMode.AUTO` differ from broker `autoAck`?** — The Spring container ACKs after the listener succeeds; broker `autoAck` does not wait for listener results.
12. **How can Spring force no-requeue when a listener fails?** — `defaultRequeueRejected=false` or `AmqpRejectAndDontRequeueException` per error-handling rules.
13. **Why must a post-crash redelivery test assert the DB updated once rather than the listener ran once?** — At-least-once permits reprocessing; idempotency is required.
14. **Does `basicNack(requeue=true)` consume the quorum delivery limit on RabbitMQ 4.3+?** — No under the new semantics; distinguish `basicReject` and connection failures.
15. **Why does each test need a unique queue?** — Prevents leftover backlogs, consumers, and acknowledgements from other tests from skewing results.
16. **Is waiting with `Thread.sleep(3000)` before asserting a good approach?** — No; use bounded awaits until the condition holds for speed and stability.
17. **Does a single-node failover test prove quorum HA?** — No. Must test on a cluster with enough replicas/majority.
18. **Does a failed message entering the DLQ mean business handling is complete?** — No. A DLQ workflow, status/alerts, and controlled replay are needed.

## 16. Pre-Merge Checklist

- [ ] Tests use an isolated RabbitMQ instance (Testcontainers or test cluster), never production.
- [ ] Consumer ACKs are distinguished from publisher confirms.
- [ ] Each test has its own queue/`eventId`, with no unintended competing consumers.
- [ ] Success `basicAck(tag,false)` is tested and broker state verified.
- [ ] `basicNack(...,true)` redelivery is tested without assuming "same consumer".
- [ ] `basicNack(...,false)` and `basicReject(...,false)` routing to DLQ are tested with proper topology.
- [ ] Channel/connection loss with unacked messages is tested.
- [ ] Invalid tag/double ACK tests are isolated so they do not break shared channels.
- [ ] `basicAck(...,true)` is not used under out-of-order message processing.
- [ ] For Spring: `AUTO`/`MANUAL` and error handlers are tested in integration, not only mocked.
- [ ] Crash after DB commit before ACK is tested for idempotency.
- [ ] Bounded timeouts, guaranteed cleanup, and no fixed `sleep` dependencies.
- [ ] For quorum queues, broker version is pinned and exact delivery-limit semantics are tested.
- [ ] Metrics/logs capture `eventId`, channel, tag, redelivered, retry, and DLQ.
- [ ] Passing ACK tests are not treated as proof of system-wide exactly-once semantics.

## 17. Conclusion

Testing consumer reliability is not just checking "whether the callback ran", but **whether after each processing branch the broker retains delivery responsibility, returns the message, or routes it to an error handler**. Use unit tests to check business decisions; use Testcontainers/real RabbitMQ to test ack/nack/requeue/DLX; and finally use resilience tests to prove redelivery after crashes causes no duplicate side effects.

Most importantly: **a message can be redelivered by design**, even after business state committed. A system is only reliable when the consumer ACKs on the right channel, timeouts/retries are bounded, DLQs have verified paths, and business processing is **idempotent by a stable ID**.

## References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery tags, ack/nack/requeue, double ACK, and redelivery.
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack): `basic.nack`, `basic.reject`, `multiple`, and requeue.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, redelivered flag, ack timeout.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): delivery limits and `nack`/`reject` differences since RabbitMQ 4.3.
- [Spring AMQP — Testing Support](https://docs.spring.io/spring-amqp/reference/testing.html): `spring-rabbit-test`, `@RabbitListenerTest`, and listener test integration.
- [Spring AMQP — Resilience and Error Handling](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): retries, `defaultRequeueRejected`, and recoverers.
- [Spring AMQP — Handling Exceptions](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/error-handling.html): exception handling and container behavior.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@ServiceConnection` and `RabbitMQContainer`.
- [Testcontainers — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/): isolated broker in JUnit tests.
