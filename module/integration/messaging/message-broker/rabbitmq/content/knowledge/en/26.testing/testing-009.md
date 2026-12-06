# Testing TTL, DLX, Retry, and Paths to Quarantine Queues

## Lesson Objectives

After completing this lesson, you will be able to:

1. Distinguish between **message TTL**, **queue expiration**, **dead-letter exchange (DLX)**, **retry queue**, and **quarantine queue (parking/quarantine queue)**.
2. Design a message path from a business queue, through a TTL delay queue, back to the business queue, and finally into a quarantine queue after the allowed number of attempts.
3. Write integration tests against a **real RabbitMQ** broker using Testcontainers, verifying routing, `basic.reject(requeue=false)`, `x-death`, and terminal parking.
4. Use bounded-timeout polling instead of fixed `Thread.sleep`; avoid flakiness from expiration jitter, CI scheduling delays, and competing consumers.
5. Understand when to use Spring Retry inside a listener, when to use broker-delayed retries, and why loops cannot be bounded by `basic.nack(requeue=true)` alone.
6. Write negative tests: missing DLX, wrong bindings, wrong routing keys, exhausted retries, duplicate replays, and failures when publishing to the quarantine queue.

This lesson belongs to the **Testing** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module, targeting asynchronous messaging systems using exchanges, queues, bindings, and routing with Java or Spring AMQP. Mechanisms like publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, and load limits are only trustworthy when verified on a **broker**, not solely through Mockito.

## 1. Four Concepts Easily Confused

| Mechanism | Controlled by | Effect | Limitations |
| --- | --- | --- | --- |
| **Message TTL** | Broker per `x-message-ttl`/policy or per-message `expiration` | Message expires in queue, may be dead-lettered | Not a millisecond-accurate timer. |
| **DLX** | Broker per **source queue** policy/arguments | Re-routes messages upon reject without requeue, expiry, or length/delivery limit exceeded | Does not automatically guarantee destination queue exists or receives durably. |
| **Retry** | Listener, retry interceptor, broker-delayed flow, or application | Reprocesses messages after recoverable errors | Without bounds, can create a hot loop. |
| **Quarantine queue** | Application architecture/operations team | Holds messages past recovery limits for investigation, fixing, and replay | Not a special queue type; needs retention, alerting, and a replay process. |

**Key distinctions:**

- `x-message-ttl=800`: a message in the queue endures a TTL of at most roughly 800 ms before the broker removes or dead-letters it per queue semantics; the broker does not promise a callback runs at exactly 800 ms.
- `x-expires=800`: **the queue itself** expires after being unused; when the whole queue is deleted due to expiration, messages inside it are **not dead-lettered**.
- `basic.reject(tag, false)`/`basic.nack(tag, false, false)`: negative acknowledgement **without requeue**; if the source queue has a valid DLX, the message is republished per DLX settings.
- `basic.nack(tag, false, true)`: returns the message to the source queue, **without automatically adding a delay**.
- `AmqpRejectAndDontRequeueException` inside an `AUTO` listener tells the Spring container to reject without requeue; the subsequent outcome depends on the DLX, not automatically "goes to DLQ".

RabbitMQ can dead-letter due to `rejected`, `expired`, `maxlen`, or `delivery_limit` (quorum queues). Therefore, inspect the **reason** in `x-death`, not merely that a message showed up in some queue.

## 2. Lab Architecture: Delayed Retry Then Quarantine

Design three direct exchanges and three queues:

~~~mermaid
flowchart LR
    P["Publisher"] --> WX{"test.retry.work.x"}
    WX -->|"work"| WQ[("test.retry.work.q<br/>business queue")]
    WQ --> C{"Consumer<br/>classifies errors"}
    C -->|OK| A["ACK"]
    C -->|Transient error<br/>reject requeue=false| WQ
    WQ -->|"DLX: retry.x / retry"| RX{"test.retry.delay.x"}
    RX --> DQ[("test.retry.delay.q<br/>x-message-ttl=800 ms")]
    DQ -->|"expire → DLX work.x / work"| WX
    C -->|Retries exhausted or<br/>permanent error| PARK["Republish with confirm<br/>then ACK source"]
    PARK --> PX{"test.retry.parking.x"}
    PX -->|"park"| PQ[("test.retry.parking.q<br/>quarantine queue")]
~~~

Resources in the example:

| Role | Name | Key configuration |
| --- | --- | --- |
| Work exchange | `test.retry.work.x` | Direct, key `work` |
| Work queue | `test.retry.work.q` | Durable; DLX `test.retry.delay.x`, dead-letter key `retry` |
| Delay exchange | `test.retry.delay.x` | Direct, key `retry` |
| Delay queue | `test.retry.delay.q` | Durable; `x-message-ttl=800`; DLX `test.retry.work.x`, dead-letter key `work`; **no consumers** |
| Parking exchange | `test.retry.parking.x` | Direct, key `park` |
| Parking queue | `test.retry.parking.q` | Durable; no TTL, never auto-routes back to work |

### What Steps Does a Transiently Failing Message Take?

1. Producer publishes `evt-42` to the work exchange; the broker routes it to the work queue.
2. Consumer hits a transient error and **rejects without requeue**; the broker dead-letters from the work queue to the delay exchange with key `retry`.
3. The delay queue holds the message with **no consumers**. When TTL expires, the broker dead-letters it back to the work exchange with key `work`.
4. The broker routes it back to the work queue. The consumer gets another attempt; `x-death` records `rejected` on the work queue and `expired` on the delay queue.
5. If the failure persists past the threshold, the consumer **cannot simply reject again** to reach parking, because the work queue's DLX always points only to the delay exchange. The application must have a **dedicated terminal routing mechanism**, such as a confirmed republish to the parking exchange, followed by ACKing the source delivery.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant W as Work queue
    participant C as Consumer
    participant D as Delay queue
    participant Q as Parking queue
    P->>W: evt-42
    W->>C: attempt 1
    C-->>W: basic.reject(requeue=false)
    W->>D: DLX, x-death: rejected
    Note over D: TTL expires; no consumer
    D->>W: DLX, x-death: expired
    W->>C: attempt 2
    C-->>W: basic.reject(requeue=false)
    W->>D: DLX second time
    Note over D: TTL expires
    D->>W: DLX second time
    W->>C: attempt 3, threshold exceeded
    C->>Q: Publish with confirms + mandatory returns
    Q-->>C: Broker confirms publish
    C-->>W: ACK source delivery
~~~

**Reliability note:** Publishing to parking and ACKing the source **is not an atomic transaction across both messages**. If publishing to parking succeeds yet the consumer disconnects before ACKing the source, the work message may be redelivered and pushed to parking a second time. Keep `eventId` stable and design idempotency/deduplication for the consumer/parking processor.

## 3. Understand TTL Precisely Before Writing Assertions

### 3.1. Message TTL Differs from Queue TTL

~~~java
// TTL for messages stored inside a queue
Queue delay = QueueBuilder.durable("delay.q")
    .ttl(800)
    .deadLetterExchange("work.x")
    .deadLetterRoutingKey("work")
    .build();
~~~

`QueueBuilder.ttl(800)` sets `x-message-ttl=800` in milliseconds. When a message in `delay.q` expires, RabbitMQ can forward it to the DLX. Conversely, `expires(800)`/`x-expires` deletes an **unused queue** and **does not** send remaining messages in the queue to the DLX.

### 3.2. Do Not Assert "Exactly 800 ms"

TTL governs queue residency lifetime; purging expired messages and dead-lettering can incur delay. On classic queues, expired messages are typically removed when reaching the **head of the queue**; expired messages behind unexpired ones can still appear in counts until eligible for cleanup. On quorum queues, TTL scanning semantics and priorities can vary by version.

**Wrong** to write:

~~~java
Thread.sleep(800);
assertEquals(1, rabbitAdmin.getQueueProperties("work.q")
    .get("QUEUE_MESSAGE_COUNT"));
~~~

This snippet illustrates an anti-pattern: queue counts may lag, CI may run slowly, another consumer might grab the message, and the test sleeps a fixed duration even when the message arrives sooner.

**Better:** wait for an observable condition with a bounded timeout:

~~~java
// No competing consumers on work.q:
Message returned = rabbitTemplate.receive("work.q", 10_000);
assertNotNull(returned);
// Verify x-death.reason=expired in the actual received message.
~~~

If timing must be checked, assert only that it **is not delivered before a reasonable threshold** and **eventually arrives within a generous deadline**, rather than asserting an exact 800 ms delay. Avoid polling the **delay queue** to "peek": an early `basic.get` can pull the message out, leaving it **no longer** there to expire naturally.

### 3.3. Per-Message TTL and Per-Queue TTL

AMQP 0-9-1 allows producers to set `MessageProperties.expiration` (millisecond string) per message; the queue can also apply `x-message-ttl`. When both exist, the effective limit is the shorter value. When dead-lettered, the message **drops its original expiration property** so it does not expire immediately in the next queue; RabbitMQ may record `original-expiration` inside `x-death`.

Example testing per-message TTL:

~~~java
rabbitTemplate.convertAndSend(
    "test.retry.delay.x", "retry", "evt-expire-fast",
    message -> {
        message.getMessageProperties().setExpiration("150");
        message.getMessageProperties().setMessageId("evt-expire-fast");
        return message;
    }
);
~~~

Do not assert "queue TTL is 800 so the message must wait a full 800": here per-message TTL of 150 ms makes the message eligible to expire sooner. Never forge a fake `x-death` header in a publisher to simulate retry counts: RabbitMQ 4.x does not treat self-declared dead-letter history as authoritative.

## 4. Required Test Matrix

| Case | Action | Primary assertion | Test layer |
| --- | --- | --- | --- |
| T01 | Send directly to delay queue, no consumers | After TTL, message appears in work queue, `x-death.reason=expired` | Broker integration |
| T02 | Send to work then `basic.reject(requeue=false)` | Message traverses delay, returns to work after TTL; both `rejected` and `expired` present | Broker integration |
| T03 | Transient failure recovers after 1–2 tries | Consumer succeeds and ACKs, never enters parking | Listener + broker |
| T04 | Failure persists past threshold | Takes exact terminal path to parking; retry loop stops | Listener + broker |
| T05 | Permanently invalid payload | No infinite retries; goes to parking per policy | Unit + broker |
| T06 | Unintended consumer on delay queue | Message consumed before expiring → fails to return to work as expected | Negative integration |
| T07 | Missing DLX / missing binding | Message may be lost; test detects missing route | Negative integration, dedicated vhost |
| T08 | Wrong parking routing key | Mandatory return and/or failure detected; **does not ACK source as success** | Broker integration |
| T09 | Parking publish succeeds, source ACK lost | Duplicate possible; parking processor idempotent by event ID | Failure injection |
| T10 | `x-death` header across multiple cycles | Count aggregated per queue/reason, not a new entry per death | Broker integration |
| T11 | Dynamic TTL policy change | Messages not delivered after expiry, without millisecond precision assumptions | Broker integration |
| T12 | Quorum delivery limit / native delayed retry | Correct result on **real broker and cluster version** | Cluster/failure test |

For T07/T08, never break bindings or delete exchanges used by other tests. Create a **dedicated** topology in a lab vhost so parallel tests do not mutate each other's outcomes.

## 5. Setting Up Spring Boot + Testcontainers

The runnable example below uses **Spring Boot 4.2**, Java 17+, Spring AMQP AMQP 0-9-1, and Testcontainers 2.x. For Spring Boot 3.x, the RabbitMQ starter is `spring-boot-starter-amqp`; for Boot 4.2+, the 0-9-1 starter is `spring-boot-starter-rabbitmq`. Testcontainers 1.x also uses different group/module and import packages than 2.x.

In a Spring Boot 4.2 project `pom.xml` (Spring Boot BOM manages matching dependencies):

~~~xml
<dependencies>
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
        <groupId>org.testcontainers</groupId>
        <artifactId>testcontainers-rabbitmq</artifactId>
        <version>2.0.5</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>testcontainers-junit-jupiter</artifactId>
        <version>2.0.5</version>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

The example uses `org.testcontainers.rabbitmq.RabbitMQContainer` (2.x line). With Testcontainers 1.x, the module artifact is `rabbitmq` and the class is `org.testcontainers.containers.RabbitMQContainer`. Never mix imports/dependencies across the two lines. Tests require Docker or a compatible container runtime; since this is an authored lesson, these test snippets **have not been executed at this step**.

## 6. Complete Broker Integration Example: TTL → DLX → Retry → Parking

This section intentionally uses **raw `basicGet` with `autoAck=false`** on a channel in the test to simulate consumer decisions. With no `@RabbitListener` competing on the work queue, the test controls ordering and retains delivery tags for negative acknowledgements. It proves **broker routing**; to test a real production listener, add a `@RabbitListener` suite as in section 8.

Create `src/test/java/com/example/reliability/RetryTtlParkingIT.java`:

~~~java
package com.example.reliability;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.GetResponse;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.rabbitmq.RabbitMQContainer;
import org.testcontainers.utility.DockerImageName;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;

import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
@SpringBootTest(classes = RetryTtlParkingIT.TestApplication.class)
class RetryTtlParkingIT {
    static final String WORK_X = "test.retry.work.x";
    static final String WORK_Q = "test.retry.work.q";
    static final String DELAY_X = "test.retry.delay.x";
    static final String DELAY_Q = "test.retry.delay.q";
    static final String PARK_X = "test.retry.parking.x";
    static final String PARK_Q = "test.retry.parking.q";

    static final String WORK_KEY = "work";
    static final String DELAY_KEY = "retry";
    static final String PARK_KEY = "park";

    @Container
    static final RabbitMQContainer RABBIT =
        new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:4.1-management"));

    @DynamicPropertySource
    static void connectionProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", RABBIT::getHost);
        registry.add("spring.rabbitmq.port", RABBIT::getAmqpPort);
        registry.add("spring.rabbitmq.username",
            RABBIT::getAdminUsername);
        registry.add("spring.rabbitmq.password",
            RABBIT::getAdminPassword);
    }

    @Autowired RabbitTemplate template;
    @Autowired RabbitAdmin admin;

    @BeforeEach
    void cleanQueues() {
        // Run only when there are no external producers/consumers.
        admin.purgeQueue(WORK_Q, false);
        admin.purgeQueue(DELAY_Q, false);
        admin.purgeQueue(PARK_Q, false);
    }

    @Test
    void expiredMessageMovesFromDelayQueueToWorkQueue() {
        template.convertAndSend(DELAY_X, DELAY_KEY, "evt-ttl");

        // May arrive after ~800ms, but do not assert exactly 800ms.
        Message received = template.receive(WORK_Q, 10_000);

        assertNotNull(received);
        assertEquals("evt-ttl",
            new String(received.getBody(), StandardCharsets.UTF_8));
        assertTrue(hasDeath(received.getMessageProperties()
            .getHeaders(), DELAY_Q, "expired"));
    }

    @Test
    void rejectWithoutRequeueTriggersDelayedRetry() {
        template.convertAndSend(WORK_X, WORK_KEY, "evt-retry");

        Integer attempts = template.execute(channel -> {
            GetResponse first = takeManual(channel, WORK_Q);
            assertEquals("evt-retry", body(first));

            channel.basicReject(first.getEnvelope()
                .getDeliveryTag(), false);

            // Broker: work DLX -> delay queue -> TTL -> work.
            GetResponse second = takeManual(channel, WORK_Q);
            assertEquals("evt-retry", body(second));
            assertEquals(1L,
                deathCount(second.getProps().getHeaders(),
                    WORK_Q, "rejected"));
            assertEquals(1L,
                deathCount(second.getProps().getHeaders(),
                    DELAY_Q, "expired"));

            channel.basicAck(second.getEnvelope()
                .getDeliveryTag(), false);
            return 2;
        });
        assertEquals(2, attempts);
    }

    @Test
    void afterTwoDelayedRetriesMessageIsParked() {
        template.convertAndSend(
            WORK_X, WORK_KEY, "evt-poison",
            message -> {
                message.getMessageProperties()
                    .setMessageId("evt-poison-1");
                return message;
            });

        Integer attempts = template.execute(channel -> {
            for (int attempt = 1; attempt <= 3; attempt++) {
                GetResponse delivery = takeManual(channel, WORK_Q);
                assertEquals("evt-poison", body(delivery));

                if (attempt <= 2) {
                    // Test simulates a transient consumer failure.
                    channel.basicReject(
                        delivery.getEnvelope().getDeliveryTag(), false);
                    continue;
                }

                // After two complete delay cycles.
                assertEquals(2L,
                    deathCount(delivery.getProps().getHeaders(),
                        DELAY_Q, "expired"));

                // Work queue only has DLX to delay queue,
                // so terminal parking requires a SEPARATE PUBLISH.
                AtomicReference<String> returned =
                    new AtomicReference<>();
                channel.addReturnListener(ret ->
                    returned.set(ret.getReplyText()));
                channel.confirmSelect();

                AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                        .messageId(delivery.getProps().getMessageId())
                        .contentType("text/plain")
                        .deliveryMode(2)
                        .headers(Map.of(
                            "failureReason", "retry_exhausted",
                            "retryCycles", 2))
                        .build();

                channel.basicPublish(
                    PARK_X, PARK_KEY, true,
                    properties, delivery.getBody());

                channel.waitForConfirmsOrDie(5_000);
                assertNull(returned.get(),
                    "Parking message must not be unroutable");

                // ACK source ONLY AFTER parking publish is confirmed.
                channel.basicAck(
                    delivery.getEnvelope().getDeliveryTag(), false);
                return attempt;
            }
            throw new AssertionError("Did not reach parking branch");
        });

        assertEquals(3, attempts);
        Message parked = template.receive(PARK_Q, 10_000);
        assertNotNull(parked);
        assertEquals("evt-poison",
            new String(parked.getBody(), StandardCharsets.UTF_8));
        assertEquals("evt-poison-1",
            parked.getMessageProperties().getMessageId());
        assertEquals("retry_exhausted",
            parked.getMessageProperties().getHeaders()
                .get("failureReason"));
        assertNull(template.receive(WORK_Q, 250));
    }

    // basicGet with autoAck=false, bounded polling on the SAME thread
    // owning the channel. No competing consumers created.
    private static GetResponse takeManual(
            Channel channel, String queue) {
        AtomicReference<GetResponse> latest = new AtomicReference<>();
        await().pollInSameThread()
            .pollInterval(Duration.ofMillis(40))
            .atMost(Duration.ofSeconds(15))
            .until(() -> {
                latest.set(channel.basicGet(queue, false));
                return latest.get() != null;
            });
        return latest.get();
    }

    private static String body(GetResponse delivery) {
        return new String(
            delivery.getBody(), StandardCharsets.UTF_8);
    }

    private static boolean hasDeath(
            Map<String, Object> headers,
            String queue,
            String reason) {
        return deathCount(headers, queue, reason) > 0;
    }

    private static long deathCount(
            Map<String, Object> headers,
            String queue,
            String reason) {
        if (headers == null) {
            return 0;
        }
        Object raw = headers.get("x-death");
        if (!(raw instanceof List<?> entries)) {
            return 0;
        }
        for (Object item : entries) {
            if (item instanceof Map<?, ?> details
                    && queue.equals(String.valueOf(details.get("queue")))
                    && reason.equals(String.valueOf(details.get("reason")))) {
                Object count = details.get("count");
                if (count instanceof Number number) {
                    return number.longValue();
                }
            }
        }
        return 0;
    }

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @Import(Topology.class)
    static class TestApplication {}

    @Configuration(proxyBeanMethods = false)
    static class Topology {
        @Bean
        Declarables retryTopology() {
            DirectExchange work = new DirectExchange(WORK_X, true, false);
            DirectExchange delay = new DirectExchange(DELAY_X, true, false);
            DirectExchange parking = new DirectExchange(PARK_X, true, false);

            Queue workQueue = QueueBuilder.durable(WORK_Q)
                .deadLetterExchange(DELAY_X)
                .deadLetterRoutingKey(DELAY_KEY)
                .build();

            Queue delayQueue = QueueBuilder.durable(DELAY_Q)
                .ttl(800)
                .deadLetterExchange(WORK_X)
                .deadLetterRoutingKey(WORK_KEY)
                .build();

            Queue parkingQueue = QueueBuilder.durable(PARK_Q).build();

            return new Declarables(
                work, delay, parking,
                workQueue, delayQueue, parkingQueue,
                BindingBuilder.bind(workQueue)
                    .to(work).with(WORK_KEY),
                BindingBuilder.bind(delayQueue)
                    .to(delay).with(DELAY_KEY),
                BindingBuilder.bind(parkingQueue)
                    .to(parking).with(PARK_KEY)
            );
        }
    }
}
~~~

### 6.1. What the Test Suite Has Verified

**T01 — Expiration:** `expiredMessageMovesFromDelayQueueToWorkQueue` sends a message to the delay exchange; no consumer pulls from the delay queue, RabbitMQ lets it expire, dead-letters it through the work exchange, and stores it in the work queue. The test checks the **actual** message alongside `x-death.reason=expired`, rather than just waiting 800 ms.

**T02 — Reject and retry:** `rejectWithoutRequeueTriggersDelayedRetry` performs `basicReject(tag,false)` on a message fetched via `basicGet(..., false)`. Once the broker routes the message full circle, the test receives it again from the work queue and verifies **both reasons** `rejected`/`expired` in headers. That catches DLX, binding, and TTL bugs.

**T04 — Retry threshold and terminal parking:** `afterTwoDelayedRetriesMessageIsParked` runs two retry cycles and confirms `x-death` on the delay queue has `count=2`. Then it publishes to the parking exchange with `mandatory=true` and publisher confirms before ACKing the work-queue delivery. No DLX points from parking back to work, so the message is **quarantined**.

**Limitation of the example:** the `for` loop in the test simulates consumer decisions via a deterministic script. It **does not automatically test a production `@RabbitListener`**, Spring Retry interceptors, or transactional outboxes. To cover the full application flow, integrate a real listener and run the suite in section 8; having a broker does not mean every application component executed.

### 6.2. Why Not Use `RabbitTemplate.receive` to Receive and Reject?

`RabbitTemplate.receive(queue, timeout)` fetches a message and completes the receive operation per template semantics; under normal conditions it **does not hand the test an unacked delivery tag pending on a channel** for calling `basicReject`. Therefore T02/T04 deliberately use `Channel.basicGet(queue, false)` and call `basicReject/basicAck` on **that exact channel**. This is required so the broker knows which delivery to settle.

For T01, `RabbitTemplate.receive` is the right tool: we only want to verify the message arrived at the target queue and inspect its payload.

### 6.3. Why Use `pollInSameThread`?

RabbitMQ's `Channel` is not designed for uncoordinated concurrent publish/ack/get across threads. Awaitility can evaluate conditions on a separate thread; `pollInSameThread()` keeps `basicGet` on the callback thread that owns the channel. It polls every 40 ms with a 15-second deadline, avoiding fixed `Thread.sleep` and avoiding using delivery tags across channels.

The test defines fixed queue names for readability; therefore do not run other classes concurrently sharing the same broker/vhost and queue names. In large CI setups, each test suite can use a distinct prefix or dedicated `RabbitMQContainer`/vhost for isolation.

### 6.4. Meaning of Publisher Confirms in the Parking Branch

`waitForConfirmsOrDie` only confirms the broker processed the publish; it **does not** guarantee a parking consumer processed it. `mandatory=true` and a return listener detect unroutable messages; a message with a RETURN can still receive a publisher ACK.

In production code, also handle timeouts, connection drops before confirm, disk/cluster failures, and **UNKNOWN** state. If uncertain whether the parking publish arrived, **do not blindly ACK the source as saved**, and implement retry/reconciliation instead. Nor can you claim exactly-once across two publish/ack operations.

## 7. Reading `x-death` and Assessing Retry Counts

RabbitMQ normally adds the `x-death` header to AMQP 0-9-1 messages after dead-lettering. Entries are **grouped by `queue + reason` pairs**, so never measure retry count by the length of the `x-death` array.

After two retry cycles in the architecture above, a message returning to the work queue might carry metadata like:

~~~text
x-death:
  - queue: test.retry.delay.q
    reason: expired
    count: 2
  - queue: test.retry.work.q
    reason: rejected
    count: 2
x-first-death-queue: test.retry.work.q
x-first-death-reason: rejected
x-last-death-queue: test.retry.delay.q
x-last-death-reason: expired
~~~

This is **illustrative**, not a verbatim JSON/YAML payload guaranteed by the broker; entry order, data types, and extra fields can vary by protocol/version. Check `queue`, `reason`, and `count` using the actual numeric type received instead of relying on fixed element positions.

### Using `x-death` to Decide How Many Attempts?

In the exact architecture where **every reject from work enters delay and returns only after expiration**, the number of completed delay cycles equals the `x-death.count` where `queue=delay.q` and `reason=expired`. This is a **convention specific to the current path**:

- First processing attempt: no `expired` entry from delay queue yet ⇒ 0 cycles.
- Second processing attempt: 1 cycle.
- Third processing attempt: 2 cycles ⇒ move to parking if max retry cycles = 2.

If real operations introduce direct requeues, DLX changes, manual DLQ replays, or newly republished messages, counting `x-death` may no longer match "how many times the handler was invoked". When reliable counting across multiple paths is needed, design dedicated **application retry metadata**, control who updates it, and test after migrations. Never spoof the broker `x-death` header.

### Distinguishing `x-death` from `redelivered`

`Envelope.isRedeliver()`/header `redelivered` indicates a delivery the broker treats as redelivered; it is not a reliable retry counter for messages passing through DLX/republish. `x-death` history reflects dead-letter events, yet does not record retries happening inside a Spring Retry interceptor while **the same delivery** never left the consumer.

**An event can be processed multiple times with only one or zero `x-death` entries** if attempts happen in-process. Therefore tests must observe **handler invocation counts**, **DLX cycle counts**, and **business outcomes** together.

## 8. Testing Real Listeners: Separating Spring Tests from Channel Simulation

To test end-to-end with Spring AMQP, create a separate test class enabling `@RabbitListener` on **that class's work queue** without concurrently calling `basicGet` from the test thread:

~~~java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.core.Message;

@RabbitListener(
    queues = "test.retry.work.q",
    ackMode = "AUTO"
)
public void consume(Message message) {
    String eventId = message.getMessageProperties().getMessageId();
    String payload = new String(
        message.getBody(), java.nio.charset.StandardCharsets.UTF_8);

    if (isValidAndProcessed(payload, eventId)) {
        return; // Spring container ACKs on success.
    }

    if (isTemporaryFailure(payload)) {
        // Work queue has DLX pointing to delay queue.
        throw new AmqpRejectAndDontRequeueException(
            "Send to delayed retry");
    }

    // Terminal parking needs a dedicated publish path with confirms/returns.
    // Return (AUTO ACK source) only after parking save succeeds.
    publishToParkingAndWaitForConfirmation(message);
}
~~~

The three methods `isValidAndProcessed`, `isTemporaryFailure`, and `publishToParkingAndWaitForConfirmation` are **hypothetical business methods**, not complete compilable code. A real application needs to count retry cycles, guarantee retries terminate, and handle parking publish failures. Simply throwing `AmqpRejectAndDontRequeueException` for both transient **and** permanent errors when the work DLX always points to delay will send all messages around in circles rather than to parking.

### 8.1. Assertions for Real Listeners

| Listener branch | Test control | Assertion |
| --- | --- | --- |
| Succeeds on attempt 1 | Business stub returns success | Business effect once; AUTO ACK; parking empty |
| Transient failure attempt 1, succeeds attempt 2 | Stub throws transient first, returns success next | Traverses delay once; listener invoked twice; work/parking eventually empty |
| Permanent failure | Validator returns permanent error | Parking receives message with failure code; no further TTL loops |
| Exhausts 2 retry cycles | Stub always throws transient | After 3rd attempt, terminal parking; no messages left in work/retry |
| Parking publish timeout/RETURN | Break parking exchange/binding in dedicated test vhost | Does not ACK source as success; monitors/recovers per policy |
| Lost source ACK | Controlled fault injection | Duplicate delivery/parking possible; processor idempotent |

**Attention:** A Spring Retry interceptor with `max-attempts`/`max-retries` can invoke the listener multiple times within **a single delivery**, whereas a broker delay queue creates a **new delivery after TTL**. Avoid configuring both to 3 attempts and assuming the whole system only runs 3 times: two retry layers multiply attempt counts.

### 8.2. Which Retry Approach Fits?

| Approach | Strengths | What to test |
| --- | --- | --- |
| Spring Retry inside listener | Local retry with backoff, usually no broker topology changes | Consumer/delivery hold duration; exhausted recoverer; exception classifier |
| Broker TTL + DLX loop | Delay does not block consumer threads; retry path visible on broker | Inexact TTL, `x-death`, DLX/bindings, terminal parking |
| Quorum native delayed retry (broker-supported) | Avoids republish/at-most-once DLX loops in some newer designs | Broker version, delivery limit, headers/scheduling, cluster failures |
| Scheduled re-publish service | Explicit control over progressive backoff and metadata | Confirms/returns, atomicity with source ACK, duplicates/idempotency |

Since RabbitMQ 4.4+, quorum queues support newer native delayed retry mechanisms; do not apply conclusions from a classic queue + TTL test to new quorum mechanisms. Test separately against the production broker version.

## 9. Negative Tests: Detecting How Messages Can Be Lost

**Case A — Non-existent DLX:** the source queue configures a DLX, yet the exchange was deleted or never declared when dead-lettering occurs. Messages rejected without requeue **can be lost**, rather than returning to source. Tests should detect no message in retry/parking and check broker logs/topology; never intentionally corrupt topology in a shared suite.

**Case B — DLX exists without binding:** the message is dead-lettered to the exchange, yet no queue receives it. Seeing `basic.reject` succeed cannot be used to conclude the message entered retry.

**Case C — Confusing `x-expires` with `x-message-ttl`:** the delay queue is deleted because it went unused, and messages inside it are **not dead-lettered**. Inspect queue arguments/policies instead of waiting forever on the work queue.

**Case D — Unintended consumer on delay queue:** a consumer pulls the message early, so it is no longer in the delay queue to expire. Ensure the delay queue is **never bound to a `@RabbitListener`** or accidental `basic.consume`.

**Case E — Variable per-message TTL:** a message with `expiration="100"` can expire earlier than an 800 ms queue TTL. Tests should not assume every message waits the same interval.

**Case F — Auto dead-letter cycle without rejection:** RabbitMQ detects certain dead-letter cycles lacking rejection anywhere in the loop and may drop messages to prevent infinite loops. The work → delay → work path in this lesson **has `basic.reject(requeue=false)`** on every cycle, yet application retry bounds are still mandatory.

**Case G — Parking publish ACKed yet unroutable:** if a publisher only waits for confirm and ignores `mandatory return`, it can ACK the work message even when the parking queue received nothing. Tests must verify **return + confirm**, not just confirm.

**Case H — Connection drop after parking confirm:** publishing to parking may succeed while the source consumer ACK never reaches the broker. Upon reconnect, parking may be published again. Test with a stable event ID and idempotent parking/replay processor.

**Case I — Quorum delivery limit:** delivery limits may dead-letter before an application counter hits its threshold if the broker and Spring listener handle NACK/requeue differently. Run on the exact broker version and queue type before deployment.

## 10. Stable CI Testing Without Destroying Data

### 10.1. Do Not Rely on Fixed Sleeps

Never use `Thread.sleep(800)` as an oracle. You can use:

- `RabbitTemplate.receive(queue, timeout)` when **no competing consumer exists**.
- Awaitility `await().atMost(...).until(...)` when checking callbacks, queue state, or business conditions.
- `CountDownLatch` when waiting for a listener to call a handler/record an event in a test probe.
- `@RabbitListenerTestHarness`/spies when testing real listeners, with configured listener IDs and callbacks.

Every await must have a bounded timeout. On timeout, log broker version, topology, queue depth, `x-death`, and consumer errors; **never "fix" by increasing sleeps indefinitely**.

### 10.2. Topology Isolation

Testcontainers' `RabbitMQContainer` in this lesson uses `rabbitmq:4.1-management` as a **specific test version**. CI must pin an image version/digest matching production; avoid vague `latest`. Every suite should have its own vhost or queue/exchange prefix.

For topologies declared via `QueueBuilder` with `x-message-ttl`, `x-dead-letter-exchange`, and `x-dead-letter-routing-key`, **do not redeclare the same queue with different arguments** after a test: RabbitMQ raises `PRECONDITION_FAILED`. Use a new name or another vhost. In production, prefer **policies** for TTL/DLX so changes are easier, avoiding hardcoding optional arguments.

### 10.3. Separating Tests by Risk Level

| Phase | Scope | When to run |
| --- | --- | --- |
| Unit | Error classification, retry limit decision, idempotency, routing constants | Every commit |
| Contract | Event ID, JSON schema, headers, routing keys, error metadata | Every commit/PR |
| Broker integration | TTL expiration, reject/DLX, retry cycle, terminal parking, mandatory returns | Before merge/release |
| Fault injection | Broker restart, connection loss between parking publish and ACK, disk full/quorum leader loss | Nightly/staging |
| Production observability | Queue depth, DLX failures, oldest parking age, retry rate | Continuous; non-destructive |

**Do not test broker restarts/node kills by breaking a production cluster**. A single-node `RabbitMQContainer` suffices to test protocol and DLX in this lesson; **it does not prove quorum leader failover** or at-least-once dead-lettering when target queues are unavailable.

### 10.4. Metrics to Monitor

- `messages_ready`/`messages_unacknowledged` on work, delay, and parking queues.
- Rates of `rejected`, `expired`, and `delivery_limit` in `x-death`, without conflating with method call counts.
- Exhausted retry cycles and parked/processed ratio.
- Age of oldest message in parking; alerts past threshold and manual handling runbook.
- Publisher confirm latency, NACKs, mandatory returns, reconnect counts, and UNKNOWN outcome counts.
- Event ID/correlation ID used to reconcile duplicates and idempotency.

CLI example strictly for test vhost `/`:

~~~bash
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers arguments
rabbitmqctl list_bindings -p / source_name destination_name routing_key
~~~

In the RabbitMQ Management UI, inspect queue arguments and bindings; avoid using `Get messages` with ACK when you only want to observe, because consuming messages changes queue state.

## 11. Practice Checklist

1. Start `RabbitMQContainer` and run the three tests in `RetryTtlParkingIT` on an isolated vhost/test broker.
2. From T01, explain why `x-death.reason=expired` proves the TTL → DLX branch, whereas merely seeing work queue counts increase does not.
3. From T02, inspect both `x-death.reason=rejected` and `expired`; point out what failure occurs if the delay queue binding is wrong.
4. From T04, confirm two expired cycles and the message entering parking on the third attempt. Explain why the work queue DLX cannot branch automatically to parking based on retry count.
5. Change `x-message-ttl` in a **new lab topology** (e.g., 1,500 ms), keeping event-based assertions and bounded timeouts rather than exact sleeps.
6. Add a test where an `invalid` payload goes straight to parking, bypassing delay; use business error-classification logic and verify event ID.
7. Add a test with a missing parking binding and `mandatory=true`. Do not ACK work as succeeded when a RETURN occurs.
8. Write a separate integration test for `@RabbitListener` AUTO/MANUAL proving ACK, reject, retry, and idempotency.
9. When you have a real quorum cluster test, verify delivery limits/native delayed retries on the exact broker version rather than extrapolating from a single-node classic queue.

**Completion criteria:** explain the **actual path** of a message through work/retry/parking, distinguish message TTL from queue expiration, interpret `x-death` entries, bound retry cycles, verify return/confirm before ACKing source, and recognize the limits of single-node broker testing.

## 12. References

- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl): `x-message-ttl`, per-message `expiration`, queue expiration, and expired message handling.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter reasons, `x-death`, delayed retry cycles, and DLQ routing conditions.
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): difference between publisher confirms and consumer ACKs, negative acknowledgements, delivery tags.
- [RabbitMQ — Reliability and Data Safety](https://www.rabbitmq.com/docs/reliability): connection loss, redelivery, and duplicate publishes.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): quorum delivery limits, replication, and dead-lettering guarantees.
- [Spring AMQP — Resilience](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): listener retries, `AmqpRejectAndDontRequeueException`, and recoverers.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): publishing, confirms, returns, and `receive`.
- [Testcontainers — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/): RabbitMQ module, dependencies, and container testing.
- [Testcontainers — JUnit 5](https://java.testcontainers.org/test_framework_integration/junit_5/): `@Container` and Testcontainers lifecycle in test suites.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@DynamicPropertySource`, `@ServiceConnection`, and dynamic connection test config.

> **Takeaway:** Testing TTL/DLX/retry requires a **real broker** and must assert both **the destination message and the `x-death` reason**. `requeue=false` from work routes to the configured DLX and does not automatically decide to park; terminal paths must be explicitly designed. Bounded retries, confirmed/return-checked parking publishes, ordered source ACKs, and idempotency together create a verifiable error-handling path.
