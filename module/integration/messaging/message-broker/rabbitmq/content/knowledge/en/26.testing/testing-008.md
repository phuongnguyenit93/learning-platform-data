# Testing Confirms, Returns, and Unknown Wait Outcomes

In an asynchronous messaging system using **RabbitMQ**, a producer calls `RabbitTemplate.convertAndSend(...)` or `Channel.basicPublish(...)` and the program throws no exception. That **does not prove** the broker accepted responsibility to persist the message, routed it to the expected queue, or that the consumer processed it successfully. A message can be lost along the way due to a wrong routing key, rejected by the broker, or accepted by the broker while **the publisher never receives the confirmation** due to a dropped connection.

Therefore, testing publisher reliability requires checking three signals simultaneously:

- **Publisher confirms**: the broker sends `basic.ack` or `basic.nack` for the publish attempt.
- **Publisher returns**: the broker sends `basic.return` for a `mandatory=true` message that cannot route to any queue.
- **Unknown wait outcome**: the confirm deadline expires or the connection breaks before the client learns the outcome, making it impossible to deduce whether the message reached the broker.

This lesson belongs to the **Testing** chapter of the RabbitMQ module. We will build a test matrix, write **Spring Boot + Spring AMQP + Testcontainers** integration tests, write unit tests for timeout scenarios, and define retry/idempotency strategies. These techniques serve flows involving exchanges, queues, bindings, routing, publisher confirms, consumer ACKs, retries, dead-lettering, quorum queues, and cluster operations.

## 1. Learning Objectives

After studying this lesson, you will be able to:

1. Distinguish a **publisher confirm** ACK from a **consumer** ACK and a business-completion ACK.
2. Explain why an **unroutable** publish can still receive a `basic.ack` from the broker.
3. Configure Spring AMQP with `publisher-confirm-type: correlated`, `publisher-returns: true`, and `template.mandatory: true`.
4. Classify the four outcomes: **CONFIRMED_ROUTED**, **CONFIRMED_UNROUTABLE**, **NACK**, and **UNKNOWN** without conflating them.
5. Write integration tests confirming messages actually enter queues; write `NO_ROUTE` tests where confirm still ACKs.
6. Deterministically test `TimeoutException` using an incomplete future, independent of CI machine timing.
7. Plan fault injection to simulate lost confirms, lost connections, broker restarts, and late confirms.
8. Design outboxes, correlation IDs, message IDs, and consumer idempotency to retry safely after an **UNKNOWN** outcome.

## 2. Three Distinct Confirmation Layers

```mermaid
sequenceDiagram
    participant P as Spring Publisher
    participant X as RabbitMQ Exchange
    participant Q as RabbitMQ Queue
    participant C as Consumer
    P->>X: basic.publish(exchange, key, mandatory=true)
    X->>Q: Route to matching queue
    Q-->>X: Queue accepts message
    X-->>P: basic.ack (publisher confirm)
    Q->>C: basic.deliver
    C->>C: Execute business side effect
    C-->>Q: basic.ack (consumer acknowledgement)
```

In the diagram, two frames share the name `basic.ack` yet carry **different semantics** and travel in opposite directions:

| Signal | Sent by | What does it confirm? | What does it NOT confirm? |
|---|---|---|---|
| Publisher `basic.ack` | RabbitMQ → producer | Broker accepted responsibility for the publish according to the routed queues' semantics | Consumer finished processing, sent an email, or committed the database |
| Publisher `basic.nack` | RabbitMQ → producer | Broker could not accept responsibility for that publish | Cannot substitute for consumer business errors |
| `basic.return` | RabbitMQ → producer | `mandatory` publish had no matching queue under normal routing | Broker must NACK; in many cases it still confirms ACK |
| Consumer `basic.ack` | Consumer → RabbitMQ | Delivery on the queue was acknowledged by the consumer | Producer received a confirm or all subscribers processed it |

**Do not confuse sequence numbers.** Publisher confirms use the publish sequence number on the publisher's channel. Consumer acknowledgements use the delivery tag on the consumer's channel. Neither is a business `messageId`, and these numbers cannot be used as deduplication keys.

### When Is a Publisher Confirm ACK Sent?

For a persistent message routed to a durable queue, RabbitMQ confirms once the queue accepts the message per its storage guarantees. For a quorum queue, confirmation relates to acceptance by a quorum of replicas. There is **no hard SLA** that confirms always return within a fixed number of milliseconds; disk flushes, load, network, and failover can all introduce delays.

Confirms can arrive **out of publish order**. Multi-message tests must match outcomes by correlation/publish sequence number rather than assuming "the first confirm belongs to the first message" when callbacks lack identifiers.

## 3. Outcome Matrix That Must Be Distinguished

Suppose the publisher publishes to exchange `it.publisher.events`, targeting queue `it.publisher.orders`, with confirms/returns enabled and `mandatory=true`.

| Broker confirm | Returned? | Classification | Meaning for this publish |
|---|---|---|---|
| ACK | No | **CONFIRMED_ROUTED** | Broker accepted publish; no return under current routing |
| ACK | Yes, `NO_ROUTE` | **CONFIRMED_UNROUTABLE** | Broker handled publish, but delivered to no queue |
| NACK | No or related error | **NACK** | Broker/framework reported the publish was not accepted |
| No confirm before deadline | Undetermined | **UNKNOWN** | Broker may have received it and confirm is delayed/lost; or it never arrived |
| Channel/connection failed before conclusion | May lack reliable info | **UNKNOWN** or error determined by evidence | Never assume the message never reached the broker |

**Why is `ACK + NO_ROUTE` not a contradiction?** Publisher confirm ACK states that **the exchange processed the publish**. If the message routes to no queue and `mandatory=true`, the broker sends `basic.return` before confirming ACK. Thus writing only `assertThat(confirm.isAck()).isTrue()` **fails to test routing**.

**Limitation of mandatory:** returns only tell you **no queue at all matched**. If an event is expected to reach three queues and only one binding remains active, confirm may still ACK with **no return**. To prove arrival at **each individual queue**, inspect topology and each queue/consumer.

**Alternate exchange:** if the primary exchange configures an alternate exchange with a valid route, the message may be accepted by the alternate exchange without triggering a return. Set test expectations according to actual topology, rather than assuming a wrong routing key always triggers `NO_ROUTE`.

## 4. Critical Boundary: Timeout Means UNKNOWN

A dangerous scenario:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    participant Q as Queue
    P->>B: Publish message M, messageId=evt-42
    B->>Q: Queue receives M, writes/replicates
    B--xP: Publisher confirm ACK lost on network
    Note over P: Wait 5s then TimeoutException
    Note over P: Correct conclusion = UNKNOWN
    P->>B: Retry M, keeping messageId=evt-42
    B->>Q: Two copies of M may exist
    Note over Q: Consumer must be idempotent
```

If 5 seconds pass without receiving a confirm, **you cannot conclude the broker did not receive the message**. `TimeoutException` only proves **the application did not observe an outcome within the deadline**, not that the publish failed.

Three possibilities exist:

1. The message never left the client machine.
2. The message reached the broker, which has not accepted it yet while waiting on I/O or replication.
3. The broker accepted it and emitted ACK, but the ACK was lost or delayed on its way back.

Because the client cannot tell which case occurred, the safe action is to **record UNKNOWN**, neither marking success nor deleting the outbox record. Retries must keep a **stable message ID and idempotency key** so consumers can skip duplicate side effects.

**A short timeout does not make the broker send a NACK.** Never write `catch (TimeoutException e) { markFailedAndDrop(); }` or `assertFalse(received)` based solely on a timeout.

## 5. Test Pyramid for Publisher Reliability

We should not rely on integration tests for every failure scenario. Split into layers:

| Layer | Purpose | Test cases |
|---|---|---|
| **Unit tests** | Classification policy and retry/outbox logic | ACK, NACK, return, pending future → UNKNOWN, late confirm, stable event ID |
| **Integration tests (real broker)** | Verify AMQP semantics, topology, confirms/returns | Message enters real queue; ACK + NO_ROUTE; routing per binding; missing exchange |
| **Fault injection / resilience tests** | Observe behavior under timing and network failures | Drop connection before confirm, broker restart, partitions, reconnect, retry |
| **End-to-end tests** | Verify data and business side effects | Producer outbox → RabbitMQ → consumer dedup → DB commit |
| **Load/soak tests** | Confirm latency and capacity | Publish bursts, confirm p95/p99, unconfirmed count, backpressure |

**Rule:** integration tests with real RabbitMQ for broker semantics; unit tests with controlled futures for timeouts and state machines; dedicated fault injection for network failures whose packet ordering is inherently non-deterministic. Never rely on `Thread.sleep(...)` to guess whether the broker has finished ACKing.

## 6. Preparing Spring Boot and Testcontainers

Java examples use **Spring Boot 3.5**, **Java 17+**, Spring AMQP 3.2.x, and **Testcontainers 1.21.x** managed compatibly with the project's BOM. For Spring Boot 4 or Testcontainers 2.x, check exact dependency/package names for your version before copying examples.

### Maven Dependencies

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

    <!-- Testcontainers 1.21.x (version managed by Spring Boot BOM). -->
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
</dependencies>
```

In **Testcontainers 2.x**, the RabbitMQ module moved to artifact `org.testcontainers:testcontainers-rabbitmq` and package `org.testcontainers.rabbitmq.RabbitMQContainer`; the examples below intentionally pick **1.21.x**, where the class resides in `org.testcontainers.containers.RabbitMQContainer`.

### Configuring Publisher Confirmations

```yaml
# application-test.yml (or pass properties directly via @SpringBootTest)
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    cache:
      channel:
        size: 25
```

Distinguish each line:

- `publisher-confirm-type: correlated` lets each publish attach `CorrelationData` and retrieve confirms via `CompletableFuture`.
- `publisher-returns: true` enables handling messages returned by the broker.
- `template.mandatory: true` tells the broker to return unroutable publishes (when no alternate exchange absorbs them).
- `cache.channel.size` reduces excessive channel creation/closure, especially when awaiting confirms.

**Do not use `publisher-confirm-type: simple`** if tests rely on `CorrelationData.getFuture()` as shown here: `simple` suits waiting for confirms on dedicated channels rather than correlated confirms.

### Dedicated Exchange/Queue for Testing

The test creates:

```text
direct exchange: it.publisher.events
  binding key: order.created
       |
       v
durable queue: it.publisher.orders

Test publisher:
  route key order.created     -> reaches queue -> confirm ACK
  route key never.matches     -> NO_ROUTE + confirm ACK
  non-existent exchange       -> channel error, not NO_ROUTE
```

Do not attach `@RabbitListener` to this test's queue. An automatic consumer would consume messages before the test reads them directly, introducing race conditions.

## 7. Creating a Publisher Outcome Classifier

Before writing integration tests, create pure logic to interpret outcomes. This is where **UNKNOWN** must be clearly separated from **NACK**.

Create `PublishDecision.java`:

```java
package example.testing;

import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import org.springframework.amqp.rabbit.connection.CorrelationData;

public final class PublishDecision {
    public enum Outcome {
        CONFIRMED_ROUTED,
        CONFIRMED_UNROUTABLE,
        NACK,
        UNKNOWN
    }

    private PublishDecision() {}

    public static Outcome await(
            CorrelationData correlation, Duration timeout) {
        try {
            CorrelationData.Confirm confirm =
                    correlation.getFuture().get(
                            timeout.toMillis(), TimeUnit.MILLISECONDS);

            if (!confirm.isAck()) {
                return Outcome.NACK;
            }

            // When publisher returns + mandatory are properly configured,
            // Spring AMQP populates return before completing confirm future.
            return correlation.getReturned() == null
                    ? Outcome.CONFIRMED_ROUTED
                    : Outcome.CONFIRMED_UNROUTABLE;
        } catch (TimeoutException e) {
            return Outcome.UNKNOWN;
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return Outcome.UNKNOWN;
        } catch (ExecutionException e) {
            // Persist exception for investigation; no reliable ACK yet.
            return Outcome.UNKNOWN;
        }
    }
}
```

**Scope limitation:** `CONFIRMED_ROUTED` here means "broker confirmed ACK and no `basic.return`" with **returns+mandatory configured on the template/connection**. It **does not** prove the message entered a specific queue or that a consumer committed business state. If return callbacks are misconfigured, run too slowly, or the topology uses an alternate exchange, that conclusion must be reconsidered.

**Do not swallow exceptions silently:** in production, besides the enum, log the cause, request/correlation/message ID, exchange, routing key, timeout, and attempt; do not log secrets or sensitive full payloads.

### Why Does Spring Attach Returned Messages to `CorrelationData`?

With correlated confirms and returns enabled, Spring AMQP attaches the returned message to `CorrelationData` before completing the confirm future, provided the return callback completes promptly within framework limits (docs note roughly a **60-second** threshold for callbacks). Never run long blocking tasks inside `ReturnsCallback`; it is not the place to call slow APIs or await another confirm.

## 8. Unit Tests: Timeout Deterministically Yields UNKNOWN

Real networks do not provide a guaranteed "drop ACK right after broker commit" moment reproducible on every CI run. Instead, test **classification rules** by creating a `CorrelationData` with an uncompleted future.

Create `PublishDecisionTest.java`:

```java
package example.testing;

import static example.testing.PublishDecision.Outcome.*;
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.rabbit.connection.CorrelationData;

class PublishDecisionTest {
    @Test
    void noConfirmBeforeDeadlineIsUnknownNotNack() {
        CorrelationData correlation = new CorrelationData("evt-timeout-01");

        // Leave future incomplete: simulate confirm not yet observed.
        assertThat(PublishDecision.await(
                correlation, Duration.ofMillis(20)))
                .isEqualTo(UNKNOWN);
    }

    @Test
    void observedAckWithoutReturnIsConfirmedRouted() {
        CorrelationData correlation = new CorrelationData("evt-ack-01");
        correlation.getFuture().complete(
                new CorrelationData.Confirm(true, null));

        assertThat(PublishDecision.await(
                correlation, Duration.ofSeconds(1)))
                .isEqualTo(CONFIRMED_ROUTED);
    }

    @Test
    void observedNackIsDifferentFromUnknown() {
        CorrelationData correlation = new CorrelationData("evt-nack-01");
        correlation.getFuture().complete(
                new CorrelationData.Confirm(false, "simulated broker refusal"));

        assertThat(PublishDecision.await(
                correlation, Duration.ofSeconds(1)))
                .isEqualTo(NACK);
    }

    @Test
    void confirmMayArriveAfterTheOriginalDeadline() {
        CorrelationData correlation = new CorrelationData("evt-late-01");

        assertThat(PublishDecision.await(
                correlation, Duration.ofMillis(20)))
                .isEqualTo(UNKNOWN);

        // Simulates only a late future confirm, not a real broker.
        correlation.getFuture().complete(
                new CorrelationData.Confirm(true, null));

        assertThat(PublishDecision.await(
                correlation, Duration.ofSeconds(1)))
                .isEqualTo(CONFIRMED_ROUTED);
    }
}
```

**What does this test prove?** The classification policy does not confuse `TimeoutException` with NACK and can handle late-arriving outcomes. It **does not prove** a real RabbitMQ connection can drop after commit; that requires separate fault injection.

In a live outbox dispatcher, if a row was marked `UNKNOWN`, a late ACK callback should update state **conditionally**: never blindly overwrite a row that has already been replayed or resolved via another path.

## 9. Integration Test: Real RabbitMQ with Testcontainers

After testing pure logic, verify the **real protocol**. Testcontainers launches a dedicated RabbitMQ instance in Docker for the suite; tests do not rely on a local developer broker and cannot leak test messages into production data.

The example below uses **Testcontainers 1.21.x**. Create `PublisherConfirmReturnIT.java`:

```java
package example.testing;

import static org.assertj.core.api.Assertions.assertThat;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest(
        classes = PublisherConfirmReturnIT.TestApp.class,
        webEnvironment = SpringBootTest.WebEnvironment.NONE,
        properties = {
                "spring.rabbitmq.publisher-confirm-type=correlated",
                "spring.rabbitmq.publisher-returns=true",
                "spring.rabbitmq.template.mandatory=true"
        })
class PublisherConfirmReturnIT {
    static final String EXCHANGE = "it.publisher.events";
    static final String QUEUE = "it.publisher.orders";
    static final String GOOD_KEY = "order.created";

    // Test broker only. Testcontainers stops the container after the suite.
    @Container
    static final RabbitMQContainer RABBIT =
            new RabbitMQContainer(
                    DockerImageName.parse("rabbitmq:4.1-management"))
                    .withAdminUser("it_publisher")
                    .withAdminPassword("it_password");

    @DynamicPropertySource
    static void rabbitmqProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", RABBIT::getHost);
        registry.add("spring.rabbitmq.port", RABBIT::getAmqpPort);
        registry.add("spring.rabbitmq.username", RABBIT::getAdminUsername);
        registry.add("spring.rabbitmq.password", RABBIT::getAdminPassword);
        registry.add("spring.rabbitmq.virtual-host", () -> "/");
    }

    @SpringBootConfiguration
    @EnableAutoConfiguration
    static class TestApp {
        // Auto-configures RabbitTemplate/RabbitAdmin only; no competing
        // listener stealing messages under inspection.
    }

    @Autowired
    RabbitTemplate template;

    @Autowired
    RabbitAdmin admin;

    @BeforeEach
    void declareCleanTopology() {
        DirectExchange exchange = new DirectExchange(
                EXCHANGE, true, false);
        Queue queue = new Queue(QUEUE, true);

        admin.declareExchange(exchange);
        admin.declareQueue(queue);
        admin.declareBinding(
                BindingBuilder.bind(queue).to(exchange).with(GOOD_KEY));

        // Purge only the test's own queue inside an isolated container.
        admin.purgeQueue(QUEUE, false);
    }

    private CorrelationData publish(String key, String payload) {
        String id = UUID.randomUUID().toString();
        MessageProperties properties = new MessageProperties();
        properties.setMessageId(id);
        properties.setContentType(MessageProperties.CONTENT_TYPE_TEXT_PLAIN);
        properties.setContentEncoding(StandardCharsets.UTF_8.name());
        properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        Message message = new Message(
                payload.getBytes(StandardCharsets.UTF_8), properties);

        CorrelationData correlation = new CorrelationData(id);
        template.send(EXCHANGE, key, message, correlation);
        return correlation;
    }

    @Test
    void routedMessageReceivesConfirmAndReallyEntersQueue()
            throws Exception {
        CorrelationData correlation =
                publish(GOOD_KEY, "order-created:1001");

        CorrelationData.Confirm confirm =
                correlation.getFuture().get(15, TimeUnit.SECONDS);

        assertThat(confirm.isAck()).isTrue();
        assertThat(correlation.getReturned()).isNull();
        assertThat(PublishDecision.await(
                correlation, Duration.ofSeconds(1)))
                .isEqualTo(PublishDecision.Outcome.CONFIRMED_ROUTED);

        Message fromQueue = template.receive(QUEUE, 5_000);
        assertThat(fromQueue).isNotNull();
        assertThat(new String(
                fromQueue.getBody(), StandardCharsets.UTF_8))
                .isEqualTo("order-created:1001");
        assertThat(fromQueue.getMessageProperties().getMessageId())
                .isEqualTo(correlation.getId());
    }

    @Test
    void unroutableMandatoryPublishCanStillReceiveAck()
            throws Exception {
        CorrelationData correlation =
                publish("this.key.has.no.binding", "order-created:1002");

        CorrelationData.Confirm confirm =
                correlation.getFuture().get(15, TimeUnit.SECONDS);

        // CRITICAL property of confirms + returns.
        assertThat(confirm.isAck()).isTrue();
        assertThat(correlation.getReturned()).isNotNull();
        assertThat(correlation.getReturned().getReplyCode())
                .isEqualTo(312); // RabbitMQ NO_ROUTE
        assertThat(correlation.getReturned().getReplyText())
                .isEqualTo("NO_ROUTE");

        assertThat(PublishDecision.await(
                correlation, Duration.ofSeconds(1)))
                .isEqualTo(PublishDecision.Outcome.CONFIRMED_UNROUTABLE);

        assertThat(template.receive(QUEUE, 200)).isNull();
    }
}
```

**Test design explanation:**

1. Every suite run gets its own RabbitMQ broker; it cannot accidentally purge business queues.
2. `@DynamicPropertySource` supplies the host and **dynamically Docker-mapped port** to Spring Boot; never hardcode port 5672 on the host.
3. `RabbitAdmin` declares the exact **direct exchange, queue, and binding** before each test and purges any backlog.
4. No `@RabbitListener` steals messages, so `template.receive(...)` can verify the real payload was routed.
5. The `NO_ROUTE` test **asserts both**: publisher confirm ACK and publisher return exist; this differs from testing only `ack=true`.
6. `15 seconds` is the **confirm test** deadline so tests do not hang forever; timeouts under overloaded CI fail the integration test, yet **do not prove the broker never received the publish**.

**Running the tests** (in a Maven project with full dependencies, not a command executed by this lesson itself):

```bash
# If Maven Surefire is configured to run *IT classes:
./mvnw test -Dtest=PublisherConfirmReturnIT,PublishDecisionTest

# If using the Failsafe convention:
./mvnw verify
```

Under default Maven configuration, `*IT` classes are not automatically discovered by Surefire; use `-Dtest=...` or configure Failsafe properly. CI must have Docker/Testcontainers and image-pull permissions; if these are mandatory reliability checks, **never silently skip them when Docker is unavailable**.

## 10. Testing "Non-Existent Exchange" Differs from `NO_ROUTE`

An easy mistake is writing the wrong assertion when publishing to a non-existent exchange:

```java
CorrelationData correlation = new CorrelationData("evt-bad-exchange");
template.convertAndSend(
        "exchange.does.not.exist",
        "order.created",
        "some-body",
        correlation);
```

RabbitMQ cannot route because **the exchange does not exist**, which is **not** an existing exchange lacking a binding. The broker sends a channel error (typically `404 NOT_FOUND`) and **closes the channel**. Do not expect `basic.return(NO_ROUTE)`; Spring may report an exception or a framework-synthesized confirm NACK, depending on error timing.

An appropriate integration test therefore:

- Uses a **dedicated test broker and connection** so the closed channel does not impact other tests.
- Observes `ChannelListener`, broker logs, and `ShutdownSignalException` causes.
- Asserts no message reached the destination queue while capturing **evidence of the channel error**.
- Never asserts `CorrelationData.getReturned().getReplyCode()==312` for a missing exchange.

If you need to test the exact shutdown event, use a listener/latch and inspect the reply code inside the shutdown reason instead of trying to predict whether `convertAndSend` throws immediately or reports via callback later.

## 11. Adding Tests That Verify Routing When Multiple Queues Exist

A broker confirm ACK + no return only means the message has a valid path in the topology. With pub/sub, this **does not** guarantee every intended subscriber has a queue/binding.

For example:

```text
topic exchange: commerce.events
  routing key: orders.created.v1

Queue analytics.q        binding orders.#
Queue notification.q     binding orders.created.*
Queue audit.q            binding #

If the binding to notification.q disappears:
  - Analytics and Audit still receive the message.
  - Publisher confirm can still ACK.
  - Mandatory return does NOT occur.
  - Notification receives 0 copies.
```

Advanced tests need to **verify each queue individually**. Do not assert only the confirm; verify bindings via topology administration and/or read a copy from each queue in the test broker. With multiple concurrent consumers, measure business processed events per subscriber or use dedicated test queues to prevent races.

**Do not treat "how many consumers exist" as a mandatory condition.** RabbitMQ routes to **queues**, even when a queue has no consumers online.

## 12. Testing Publisher NACK: Where Should It Be Tested?

Broker-generated publisher NACKs are abnormal events that cannot be triggered **reliably** merely by sending a bad routing key. A wrong routing key produces **return + ACK**, not NACK.

To verify **the application handles NACK properly**, use unit tests like `observedNackIsDifferentFromUnknown()` in section 8 with `new CorrelationData.Confirm(false, ...)`. Expected outcomes:

- Do not mark the outbox record as confirmed.
- Record the NACK reason (if any), queue/exchange, correlation, and attempt.
- Apply bounded retries/backoff keeping the same idempotency key.
- Alert on frequent or sustained NACKs; do not infer that business side effects failed downstream.

**Do not try to force broker storage/cluster errors just to produce a NACK inside unit tests.** That is expensive operational fault injection that makes CI tests erratic; use a separate isolated resilience suite.

## 13. Fault Injection: How Should UNKNOWN Be Tested?

A thorough UNKNOWN test must prove **application policy stays safe under both possibilities—whether the broker received the message or not**. To inject faults, you can use:

- **Toxiproxy / network proxies** to cut traffic or add latency between publisher and broker.
- **Restarting/pausing RabbitMQ** on a test broker while publishes are outstanding.
- **Blocking the ACK path back to the publisher** via a fault proxy configured specifically by traffic direction; you cannot guarantee packet timing solely with thread sleeps.
- **Test doubles** for the confirm adapter to control the future and produce repeatable UNKNOWN outcomes.

Cases to cover:

| Injection point | What can happen | Proper assertion |
|---|---|---|
| Before publish is written to socket | Client may throw I/O error; broker never saw message | Log evidence from adapter/network; do not deduce from exception alone |
| After broker receives, before confirm reaches client | Producer times out or disconnects, broker has message | Local state UNKNOWN; retry same ID; consumer does not duplicate side effects |
| Before broker accepts publish | Publish not yet accepted by broker | Outbox stays pending/unknown, can retry after recovery |
| Broker ACKs, app receives ACK after deadline | Late confirm | May reconcile UNKNOWN to confirmed if no conflicting decision occurred |
| Broker restart with quorum queue | Recovery/failover, confirms may delay or drop | Preserve outbox, verify data and dedup after restart |
| Consumer committed DB, ACK lost | Redelivery of same message | Side effect runs only once thanks to idempotency |

**Expectations never to enforce:** "Cutting the network always throws `TimeoutException`" or "restarting the broker always yields publisher NACK". Depending on timing, the client may get an exception, confirm ACK, framework NACK, or timeout. Tests must verify **reliability invariants**, not guess one specific packet trajectory.

### Pseudocode for a Deterministic Fault Scenario

```text
given outbox row(eventId = evt-42, state = PENDING)
and a publisher adapter whose confirm future never completes

when relay publishes and deadline expires
then row state becomes UNKNOWN (or remains PENDING with unknown flag)
and row is NOT marked SENT
and business eventId is still evt-42

when relay safely retries with attemptId = evt-42:attempt-2
then business messageId remains evt-42
and consumer dedup key remains evt-42

when both original and retried publishes are delivered
then consumer commits business side effect only once
```

This pseudocode needs an adapter, outbox DB, and real consumer to become an end-to-end test. It clarifies output criteria far better than merely counting `RabbitTemplate.send()` calls.

## 14. When Outcomes Are UNKNOWN: Lossless Retry Strategy

Do not anchor business truth to an in-memory future. Critical publishers should persist publish intent in a **durable outbox**:

```text
PENDING
   |
   +-- publish command/event
   v
IN_FLIGHT
   +-- broker ACK, no return --> CONFIRMED_ROUTED
   +-- broker ACK + return -----> UNROUTABLE (fix routing)
   +-- broker NACK -------------> RETRYABLE_FAILURE / alert
   +-- timeout/disconnect ------> UNKNOWN

UNKNOWN
   +-- valid late confirm ------> CONFIRMED_ROUTED
   +-- still uncertain, due ----> retry with SAME event ID
                                      |
                                      v
                              Possible duplicate delivery
                                      |
                                      v
                              Consumer dedup + idempotency
```

**Distinguish two IDs:**

- `messageId / eventId`: **stable business identifier** across all retries, for consumer deduplication.
- `CorrelationData.id`: identifier for **one publish attempt** awaiting confirm; use distinct values like `evt-42:attempt-1`, `evt-42:attempt-2` to correlate callbacks.

Never assign one `CorrelationData` to multiple outstanding publishes or delete an outbox record merely because `RabbitTemplate.send(...)` returned.

### Outbox Relay Pseudocode Checking Both Confirm and Return

```java
public void dispatch(OutboxRow row) {
    int attempt = row.nextAttempt();
    String attemptId = row.eventId() + ":attempt-" + attempt;
    CorrelationData correlation = new CorrelationData(attemptId);

    Message message = buildPersistentMessage(
            row.payload(),
            row.eventId()); // MessageProperties.messageId = stable eventId.

    try {
        rabbitTemplate.send(
                row.exchange(),
                row.routingKey(),
                message,
                correlation);

        PublishDecision.Outcome outcome = PublishDecision.await(
                correlation, Duration.ofSeconds(10));

        switch (outcome) {
            case CONFIRMED_ROUTED -> outbox.markConfirmed(row.id(), attemptId);
            case CONFIRMED_UNROUTABLE ->
                    outbox.markRoutingFailure(row.id(), attemptId);
            case NACK -> outbox.scheduleRetry(row.id(), attemptId);
            case UNKNOWN -> outbox.markUnknown(row.id(), attemptId);
        }
    } catch (RuntimeException sendError) {
        // A client exception alone is not always sufficient proof
        // to conclude the broker never received the publish.
        outbox.markUnknown(row.id(), attemptId);
        logAndAlert(sendError, row, attemptId);
    }
}
```

**Intentionally pseudocode:** `OutboxRow`, `outbox`, `buildPersistentMessage`, and `logAndAlert` are abstractions to implement. In production, update states in a DB transaction with concurrency/lease control so another relay does not mark `SENT` or retry concurrently by accident.

### Why Even One ACK Still Does Not Mean Exactly-Once

The outbox relay can receive a confirm ACK and **crash before marking SENT** in the database. On restart, it republishes the same message. The consumer may receive two copies. One deduplication approach:

```sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

Within the consumer's same business transaction, insert `(consumer_name, event_id)` once and apply side effects only if the insert succeeded; commit before ACKing the delivery. A redelivered duplicate can be ACKed without running side effects a second time. For external APIs, pass a matching idempotency key or design separate outbox/reconciliation flows.

## 15. Never Use Overly Short Waits to "Stress Test" the Broker

If an integration test waits 30 ms for a confirm while the broker batches durable flushes, the test can fail sporadically even though the system is healthy. In integration tests:

- Set a **generous deadline**, e.g., 10–15 seconds in small examples; tune to real SLAs and CI environments.
- Measure confirm latency under real load: median, p95, p99, p99.9, and spikes during failover/disk pressure.
- To test the **timeout = UNKNOWN** rule, unit-test an uncompleted future with a short deadline rather than forcing a real broker to "receive in exactly 20 ms".
- Separate **broker confirm** timeouts from connection-open timeouts, socket timeouts, RabbitMQ RPC reply timeouts, and business workflow timeouts.
- Never use `Thread.sleep(1000)` followed by asserting queue size. Use publisher futures, consumer latches/awaits, and queue inspection tied to target conditions.

### Durable Assertion Strategy for Asynchronous Events

| What to affirm | Recommended approach |
|---|---|
| Publish confirmed by broker | Await `CorrelationData.getFuture()` with deadline |
| Unroutable | Check `CorrelationData.getReturned()`/returns callback |
| Correct queue received message | `RabbitTemplate.receive(queue, timeout)` on a test queue with no other consumer |
| Handler processed business work | Latch, DB state, or test-controlled event sink |
| Outbox did not lose message on timeout | Verify row remains pending/UNKNOWN |
| Duplicates cause no repeated side effect | Check unique key/business state after resend |

Do not assert merely on "no errors in logs"; callbacks can arrive asynchronously **after** the test method has already exited.

## 16. Testing Callbacks and Concurrency Issues

Spring AMQP allows:

```java
rabbitTemplate.setConfirmCallback((correlation, ack, reason) -> {
    // Runs asynchronously upon publisher confirm.
    System.out.printf(
            "attempt=%s ack=%s reason=%s%n",
            correlation == null ? "none" : correlation.getId(),
            ack, reason);
});

rabbitTemplate.setReturnsCallback(returned -> {
    System.err.printf(
            "returned exchange=%s key=%s code=%d reason=%s%n",
            returned.getExchange(),
            returned.getRoutingKey(),
            returned.getReplyCode(),
            returned.getReplyText());
});
```

Each `RabbitTemplate` supports **only one `ConfirmCallback` and one `ReturnsCallback`**. In production, configure callbacks centrally rather than letting multiple components overwrite each other via setters. In tests using `CorrelationData.getFuture()` and `getReturned()`, registering global callbacks is not mandatory to observe individual attempt outcomes.

Callbacks run on executors managed by the connection factory/framework; **do not execute slow or blocking work** inside callbacks. Blocking too long can delay other confirms/returns, skewing test verdicts and throughput. If persisting outbox state to DB, offload to a bounded executor/queue with error handling rather than relying solely on the callback to hold durable state.

### Out-of-Order Confirms

When publishing in batches:

```text
Publish A (eventId=A, attempt=A:1)
Publish B (eventId=B, attempt=B:1)
Publish C (eventId=C, attempt=C:1)

Confirm B, Confirm A, Confirm C (order may differ from publish)

Right: update by CorrelationData.id
Wrong: pop first element from pending ArrayDeque to match confirm B
```

When testing many messages, keep an `attemptId -> CorrelationData` map or corresponding outbox attempt, wait for all required futures, and inspect each outcome. Never assert callback order unless a business contract requires it.

## 17. Testing Across Queue Types and Clusters

Persistence and confirm timing depend on queue type:

| Context | What to test |
|---|---|
| Classic durable queue + persistent publish | Confirm after queue acceptance per semantics; restart, persistent messages, routing |
| Quorum queue | Broker confirm after quorum acceptance criteria; failover, load, recovery |
| Stream / super stream | **Stream protocol** publish/confirm mechanics differ from AMQP 0-9-1; must use the right tools/APIs |
| Topic exchange to multiple queues | Confirm is insufficient to ensure every desired group has a queue/binding |
| TTL/queue length/DLX | Confirm success does not mean messages stay forever; test retention and dead-lettering separately |
| Cluster node down | Confirms may delay or drop; publisher retries with stable ID and consumer deduplicates |

RabbitMQ **Streams** via the Java Stream Client do not use `RabbitTemplate` and `CorrelationData` as shown here; testing stream publisher confirmations requires the matching stream API. Do not copy AMQP 0-9-1 tests and claim stream offsets/retention have been tested.

## 18. Recommended Test Scenario Suite

| ID | Setup / trigger | Expected outcome | Test layer |
|---|---|---|---|
| P01 | Direct exchange + matching binding | ACK, no return, queue receives payload | Integration |
| P02 | Exchange exists, unmatched routing key | **Return NO_ROUTE + confirm ACK** | Integration |
| P03 | Non-existent exchange | Channel error (404), not return NO_ROUTE | Integration/diagnostic |
| P04 | Confirm future incomplete by deadline | **UNKNOWN**, not turned into NACK | Unit |
| P05 | Confirm future completes NACK | **NACK**, not marked confirmed | Unit |
| P06 | Confirm ACK arrives after deadline | UNKNOWN first, late ACK later, safe state transition | Unit/state-machine |
| P07 | Publish succeeds, relay crashes before mark SENT | Retry may duplicate; consumer side effect unique | End-to-end |
| P08 | Connection lost after broker receives publish | UNKNOWN, retry with same business ID | Fault injection |
| P09 | Multiple queues, one missing binding | ACK, no return, yet one subscriber misses message | Integration |
| P10 | Multiple concurrent publishes | Match confirms by attemptId, not callback order | Load/Integration |
| P11 | Quorum queue failover | Outbox preserved; eventual recovery and dedup | Resilience |
| P12 | Consumer commits DB, ACK lost | Broker redelivery, no duplicate business effect | End-to-end |
| P13 | Slow return callback | Confirms may delay; metrics catch overload | Performance |
| P14 | DLX or TTL expires message after publish | Publisher confirm still reflects publish; retention/consumer tested separately | Integration |

### Code Review Focus

If a test suite checks only P01, it is **insufficient** for a reliable-publisher claim. At least P01, P02, P04, P05, and P07 belong in core testing of critical systems. With multiple subscribers, add P09 to avoid misunderstanding `mandatory returns`.

## 19. Anti-Patterns to Eliminate

| Anti-pattern | Why it is wrong | Replacement |
|---|---|---|
| `send()` doesn't throw so `markSent()` immediately | Send is async, can be lost before confirm | Wait for confirm + return before updating |
| Asserting only `confirm.isAck()` | ACK still occurs on NO_ROUTE | Check returned message |
| Timeout = FAILED, delete message | Broker may have received the message | UNKNOWN + outbox + idempotent retry |
| Timeout = SUCCESS | Broker may never have received it | Never mark confirmed without evidence |
| New random messageId on each retry | Consumer cannot detect duplicate business event | Keep eventId stable, attemptId distinct |
| Testing NO_ROUTE with non-existent exchange | Missing exchange triggers channel error, not basic.return | Use an **existing** exchange with an unmatched routing key |
| Using publisher confirm to prove consumer ACK | Two independent mechanisms | Measure business state/consumer outcomes separately |
| Leaving `mandatory=false` and waiting for return | Broker is not asked to return unroutable messages | Enable mandatory and publisher returns |
| One RabbitTemplate with multiple callers overwriting callbacks | Confirm/return handlers get lost | Configure callbacks centrally |
| Testing async via fixed `Thread.sleep` | Flaky on CI and slow machines | Futures/latches/await conditions |
| Purging shared queue in integration tests | Can destroy messages of other tests/apps | Dedicated broker/queue, stable isolated names |
| Running fault injection against production broker | Risk of disconnects and real data loss | Dedicated test environment |
| Treating every send exception as broker NACK | Includes I/O errors and unclear states | Classify by evidence, UNKNOWN when inconclusive |
| Assuming FIFO confirms across channels | Async confirms can reorder | `CorrelationData` per attempt |
| Assuming durable queues keep messages forever | TTL/length policies or queue types can drop/move messages | Verify retention, DLQ, and SLA |

## 20. Comprehensive Practice and Exercises

### Exercise A — Confirm ACK Yet Queue Receives Nothing

Create direct exchange `it.publisher.events` and a queue bound only to `order.created`. Publish with `order.unknown` and `mandatory=true`. Explain why the test must assert **both `confirm.isAck()==true` and `getReturned()!=null`**; then verify the queue is empty.

### Exercise B — Timeout Yields Unknown Outcome

In a unit test, create a `CorrelationData` whose future never completes, wait 20 ms, and return `UNKNOWN`. Then complete with ACK and verify state can update. Design an optimistic-lock update so late confirms do not overwrite newer attempts.

### Exercise C — One of Three Subscribers Loses Its Binding

Create topic exchange `commerce.events` with Analytics, Notification, and Audit queues. Delete Notification's binding and publish an event still matching the other two queues. Verify the publisher receives **no** return while Notification has no message; add per-queue assertions.

### Exercise D — Duplicate from Outbox Retry

Persist event `evt-42` in the outbox, simulate broker confirm reaching the relay while the relay crashes before marking SENT. Let the relay resend `evt-42`, and verify the consumer writes only one business record via unique constraint.

### Exercise E — Failure While Broker Is Receiving Message

Use a dedicated proxy to cut the network while publishes are outstanding, observing that exceptions/timeouts vary by timing. The takeaway to test is **the outbox loses no messages and the consumer applies no duplicate side effects**, not "always throws one exact exception".

## 21. Self-Check Questions

1. What does publisher confirm `basic.ack` say and not say about the consumer?
2. When `mandatory=true` and the exchange exists without matching bindings, can the broker emit both `basic.return` and `basic.ack`?
3. Why can't `NO_ROUTE` be tested by publishing to a non-existent exchange?
4. If `CorrelationData.getFuture().get(5, SECONDS)` times out, is the message guaranteed lost?
5. What can happen if the broker received a message yet the confirm ACK was lost on the network?
6. When can `CorrelationData.getReturned()` be read relative to the confirm future in standard configuration?
7. Why do Testcontainers integration tests need isolated queues and no competing auto-listeners?
8. If two queues receive an event while a third queue lacks a binding, does `mandatory` emit a return?
9. Should `messageId` and `CorrelationData.id` be the same or different across multiple retries of the same event?
10. Why is `publisher-returns: true` insufficient if `template.mandatory=false`?
11. Should a client I/O error before receiving a confirm be treated as NACK or UNKNOWN in a conservative model?
12. How do you verify "consumer business processing completed" rather than only publisher broker ACK?
13. When running 1,000 concurrent publishes, why shouldn't confirms be matched to messages by arrival order?
14. What risk does an outbox relay crashing between broker ACK and database update create?
15. What durability does a publisher confirm ACK for a persistent message to a quorum queue provide, and does it replace consumer idempotency?

**Suggested answers:** (1) broker accepted publish responsibility, does not prove consumer handling; (2) yes, return before confirm; (3) broker closes channel with 404 instead of returning NO_ROUTE; (4) no; (5) retries can create duplicates; (6) returned is attached before the future completes when callbacks work properly; (7) prevents races and data corruption; (8) no, if at least one queue receives it; (9) eventId stable, attemptId distinct; (10) mandatory instructs the broker to return unroutable publishes; (11) UNKNOWN unless concrete evidence exists; (12) check DB/handler ACK and business state; (13) confirms are async and can reorder; (14) republishing requires deduplication; (15) accepted by quorum replicas per semantics, does not replace idempotency.

## 22. Takeaway

- **Publisher confirm ACK, publisher return, and consumer ACK are three distinct mechanisms.** No single boolean "sent successfully" suffices to describe every case.
- **ACK + NO_ROUTE** is a valid state: the broker handled the publish, yet no target queue matched. With Spring AMQP, inspect both `CorrelationData.getFuture()` and `getReturned()`.
- **Timeout before confirm is UNKNOWN, not automatic failure.** Retrying may create duplicates because the broker may have received the prior attempt.
- Test **real brokers** via Testcontainers for routing, confirms, and returns; test **timeout logic** with controllable futures; use dedicated fault injection for network drops/failovers.
- Never infer "no return" means **every** expected subscriber received the message. Mandatory checks routability to **at least one queue**.
- For a truly reliable publisher, combine **a durable outbox, correlated confirms, mandatory returns, bounded retries, and a stable business messageId**; consumers must be idempotent.

## References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): confirm timing, broker ACK/NACK, mandatory return before confirm, and asynchronicity.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): retransmitting when confirms are missed, duplicate risk, and idempotent consumers.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): unroutable publishes, mandatory, and alternate exchanges.
- [Spring AMQP — RabbitTemplate, Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): publisher confirms/returns configuration, `CorrelationData.getFuture()`, and `getReturned()`.
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, publisher confirms/returns, and channel caching.
- [Spring AMQP — CorrelationData API](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/connection/CorrelationData.html): confirm future, correlation ID, and returned message.
- [Spring Boot 3.5 — AMQP](https://docs.spring.io/spring-boot/3.5/reference/messaging/amqp.html): RabbitMQ AMQP 0-9-1 and publisher properties.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): testing with containers, dynamic properties, and service connections.
- [Testcontainers — RabbitMQ module](https://testcontainers.com/modules/rabbitmq/): launching RabbitMQ containers for integration tests.
