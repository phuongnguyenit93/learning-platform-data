# Waiting for Asynchronous Conditions Instead of Relying on Fixed `sleep`

## 1. The Problem in RabbitMQ Testing

After a publisher calls `RabbitTemplate.convertAndSend(...)`, the message still travels through the RabbitMQ exchange, binding, queue, listener, business logic, and database. These stages run at non-deterministic speeds. Locally, a consumer might finish processing in 20 ms; on CI, CPU load, I/O, container startup, or network latency may delay the result by several seconds.

A common anti-pattern is:

```java
rabbitTemplate.convertAndSend("", "test.orders.q", "evt-101");
Thread.sleep(2_000);
assertThat(processedEvents.contains("evt-101")).isTrue();
```

`Thread.sleep(2_000)` proves nothing about business state:

- If the consumer finishes in 30 ms, the test still wastes nearly two seconds.
- If the consumer finishes after 2.1 seconds, the test fails intermittently (*flaky*), even though the system works correctly.
- If the consumer logs "received" and then fails when writing to the database, the test just waits longer without pinpointing where it failed.
- If multiple tests run in parallel, a shared queue and fixed ID can cause a test to mistakenly assert on a message from a previous run.

This lesson belongs to the **Testing** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module, focusing on asynchronous messaging systems with RabbitMQ, exchange/queue/binding/routing, Java or Spring AMQP, and mechanisms including publisher confirms, acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

**Goal:** use observable conditions, bounded timeouts, synchronization mechanisms, and isolated test data to test RabbitMQ flows accurately, fast, and diagnosably.

## 2. The Right Mindset: Wait for State, Not for Time

Suppose we need to verify that an event moved an order to `PROCESSED`. A reliable test must describe the **end condition**, and wait until it is reached or the deadline expires:

```java
// Illustrative sample: repository and publisher are defined by the application.
publishOrderEvent(eventId);

await().atMost(Duration.ofSeconds(10))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() ->
                assertThat(orderRepository.getStatus(eventId))
                        .isEqualTo("PROCESSED"));
```

Common imports:

```java
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;
import java.time.Duration;
```

Awaitility re-runs the assertion periodically and **stops early** when the condition is met. If 10 seconds pass and it still has not succeeded, the test fails with a timeout error. Choose `pollInterval` based on query cost: polling a database every 1 ms can cause unnecessary load, whereas polling every 100 ms is usually a reasonable starting point to try.

**Do not conflate success milestones:**

| Test objective | Appropriate observable condition | Insufficient to conclude |
| --- | --- | --- |
| Handler invoked | Probe/spy with the exact test message ID. | Just seeing queue `ready=0`. |
| Business work completed | DB/query shows committed record with the right state. | A "received" log at the top of the listener. |
| Broker confirmed publish | Confirm future of the specific `CorrelationData` completed. | `convertAndSend` did not throw an exception. |
| Consumer ACKed | Observe delivery/consumer via an appropriate mechanism, not inferred from a pre-ACK probe. | Publisher confirm ACK. |
| Failed message routed to DLQ | Exact ID appears in the dead-letter queue via a reliable observer. | Listener merely threw an exception. |
| RPC completed | Future for the exact `correlationId` receives the expected response. | Any arbitrary message in the reply queue. |
| Multi-step workflow completed | Durable `COMPLETED` state for the exact `workflowId`. | Queues currently being empty. |

`messages_ready=0` could mean the message moved to `unacked`, was read by another consumer, was unroutable, or was rejected. Therefore, **an empty queue does not mean business processing succeeded**.

## 3. When to Use Awaitility, Latches, and Futures

### 3.1. Awaitility: Waiting for a Queryable Result

`untilAsserted` is best suited for databases, APIs, read models, or probes:

```java
await("event should be processed")
        .atMost(Duration.ofSeconds(10))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() -> {
            assertThat(repository.findByEventId(eventId))
                    .isPresent()
                    .get()
                    .extracting(ProcessedEvent::status)
                    .isEqualTo("PROCESSED");
        });
```

This is an illustrative snippet requiring the application's `ProcessedEvent` class and repository. The condition must be a **read** operation; do not publish additional messages or mutate the database on each poll iteration.

### 3.2. `CountDownLatch`: Waiting for an In-JVM Callback

When the test directly controls the callback code:

```java
CountDownLatch completion = new CountDownLatch(1);
registerCallback(eventId, completion::countDown);
publishEvent(eventId);

assertThat(completion.await(5, TimeUnit.SECONDS))
        .as("completion for %s", eventId)
        .isTrue();
```

`registerCallback` and `publishEvent` are hypothetical methods. You must **register the callback before sending** to avoid missing the signal. A latch can return immediately once counted down to 0, without polling. However, if `countDown` runs before DB commit, the latch only proves the callback was invoked, **not** that the transaction succeeded.

### 3.3. `CompletableFuture`: Result of a Request with a Correlation ID

RPC over RabbitMQ typically uses one future per pending request:

```java
ConcurrentMap<String, CompletableFuture<String>> pending =
        new ConcurrentHashMap<>();

String correlationId = UUID.randomUUID().toString();
CompletableFuture<String> reply = new CompletableFuture<>();
pending.put(correlationId, reply);
publishRequest(correlationId, requestPayload);

try {
    assertThat(reply.get(5, TimeUnit.SECONDS))
            .isEqualTo("APPROVED");
} finally {
    pending.remove(correlationId, reply);
}
```

This is a logic fragment of an RPC client, not a standalone runnable Java class. The reply callback needs to extract `receivedCorrelationId`, look up the exact future via `pending.remove(receivedCorrelationId)`, and complete it. Do not accept stale/late responses for the wrong request. A timeout does not prove the server never processed the request; retries need a stable logical request ID and idempotency.

| Mechanism | Best suited for | Limitations |
| --- | --- | --- |
| Awaitility | Results queryable via database/API or read model. | Polling overhead; avoid overly frequent queries. |
| `CountDownLatch` | One-shot signal at a point within the same process. | Does not guarantee commit if signaled early. |
| `CompletableFuture` | RPC, confirms, returning results by correlation ID. | Requires timeout and pending-state cleanup. |

## 4. Spring Boot Integration Test with RabbitMQ Testcontainers

The example uses Java 17+, Spring Boot 3.x, Spring AMQP 3.x, JUnit 5, Awaitility, and Testcontainers. Messages are `String`, so no JSON converter is needed yet. The broker runs in an isolated test container to test real publish/consume rather than only mocking `RabbitTemplate`.

### 4.1. Maven and Gradle Dependencies

In a Maven project that already has Spring Boot parent/BOM:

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
    <dependency>
        <groupId>org.awaitility</groupId>
        <artifactId>awaitility</artifactId>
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
</dependencies>
```

With Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.awaitility:awaitility")
    testImplementation("org.testcontainers:rabbitmq")
    testImplementation("org.testcontainers:junit-jupiter")
}
```

The example assumes the BOM manages compatible versions. If not using a BOM, declare versions explicitly. Testcontainers requires Docker or a compatible container runtime and image-pull access. The `rabbitmq:4.1-management` image used below is an **illustrative tag**; pin a tag/digest tested and supported by your project.

### 4.2. Application and Test Queue

Create `src/main/java/example/testing/AsyncTestApplication.java`:

```java
package example.testing;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class AsyncTestApplication {
    public static void main(String[] args) {
        SpringApplication.run(AsyncTestApplication.class, args);
    }
}
```

Create `src/main/java/example/testing/AsyncQueueConfig.java`:

```java
package example.testing;

import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AsyncQueueConfig {
    public static final String QUEUE = "testing.orders.q";

    @Bean
    public Queue testOrdersQueue() {
        // Queue used only in an isolated test broker.
        return QueueBuilder.nonDurable(QUEUE).build();
    }
}
```

Spring Rabbit's `RabbitAdmin` can declare the queue bean when the first connection opens, if auto-declaration is enabled. The default exchange `""` routes by routing key matching the queue name. For production, define separate ownership and declaration permissions rather than using a demo queue.

### 4.3. Consumer and Thread-Safe Probe

Create `src/main/java/example/testing/ProcessedOrderProbe.java`:

```java
package example.testing;

import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ProcessedOrderProbe {
    private final Set<String> completed =
            ConcurrentHashMap.newKeySet();

    @RabbitListener(queues = AsyncQueueConfig.QUEUE)
    public void consume(String eventId) {
        // Demo: completion point the test wants to observe.
        completed.add(eventId);
    }

    public boolean hasCompleted(String eventId) {
        return completed.contains(eventId);
    }
}
```

`ConcurrentHashMap.newKeySet()` lets the test thread safely observe state written by the listener thread. However, this probe **only proves the handler reached the recording point**, not that a DB transaction committed or an ACK reached the broker. In a real application, query the DB or corresponding business state.

### 4.4. Test Waiting for the Exact ID

Create `src/test/java/example/testing/OrderAsyncIntegrationTest.java`:

```java
package example.testing;

import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

@Testcontainers
@SpringBootTest(classes = AsyncTestApplication.class)
class OrderAsyncIntegrationTest {

    @Container
    static final RabbitMQContainer rabbit = new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:4.1-management"));

    @DynamicPropertySource
    static void configureRabbit(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", rabbit::getHost);
        registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
        registry.add("spring.rabbitmq.username", rabbit::getAdminUsername);
        registry.add("spring.rabbitmq.password", rabbit::getAdminPassword);
    }

    @Autowired
    RabbitTemplate rabbitTemplate;

    @Autowired
    ProcessedOrderProbe probe;

    @Test
    void shouldEventuallyProcessMessage() {
        String eventId = UUID.randomUUID().toString();

        rabbitTemplate.convertAndSend(
                "", AsyncQueueConfig.QUEUE, eventId);

        await("consumer processes event " + eventId)
                .atMost(Duration.ofSeconds(10))
                .pollInterval(Duration.ofMillis(100))
                .untilAsserted(() ->
                        assertThat(probe.hasCompleted(eventId))
                                .isTrue());
    }
}
```

`@DynamicPropertySource` retrieves the real host/mapped port of the RabbitMQ container instead of hardcoding `localhost:5672`. Testcontainers manages container startup; Spring AMQP creates the connection and listener; Awaitility waits for the exact event ID. No `Thread.sleep` is needed before asserting.

**What is proved:** the listener recorded the ID into the probe. To verify durable outcomes, replace the probe with a committed database query. Nor should this test be taken as proof that publisher confirms are enabled or that the consumer ACK reached the broker.

## 5. Elevating Assertions to Real Business Outcomes

Suppose the application has a `ProcessedEvent` table containing `eventId` and `status`. An integration test can use:

```java
String eventId = UUID.randomUUID().toString();
publishOrderEvent(eventId);

await().atMost(Duration.ofSeconds(15))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() -> {
            ProcessedEvent item = repository.findByEventId(eventId)
                    .orElseThrow();
            assertThat(item.getStatus()).isEqualTo("PROCESSED");
        });
```

This is a snippet integrated into application code requiring its own repository/publisher/class, not a standalone file in the example above. This read reflects the final state **if the consumer's transaction has committed**.

### The `@Transactional` Trap in Spring Tests

A `@Transactional` test method may prepare fixtures without committing yet. The listener runs on a different thread and transaction, so **it cannot see uncommitted fixtures**. No matter how long you increase `sleep`, transaction isolation can still prevent the consumer from finding the record.

Commit fixtures before publishing or use `TransactionTemplate`/test transactions with clear boundaries. Query the final state from an appropriate transaction, avoiding stale entities cached in the test's persistence context. Additionally, a probe updated inside the listener might run **before commit**, so do not use it as a substitute for a DB assertion.

### Isolation Across Tests

- Generate a distinct `eventId` or `workflowId` for each test case.
- Assert by ID, not merely by counting total messages/records.
- Isolate brokers/vhosts/queues, especially when altering topology or running in parallel.
- Do not let other consumers compete for messages from the same test queue.
- Clean up fixtures, pending futures, and test resources cleanly; never delete other tests' data.

## 6. Controlling Races with Latches Instead of Guessing Timing

Sometimes a test needs to pause a consumer at a specific stage to observe `in-flight` state. With a fake dependency injected into the handler, you can use two latches:

```java
CountDownLatch entered = new CountDownLatch(1);
CountDownLatch release = new CountDownLatch(1);

void simulatedSlowDependency() throws InterruptedException {
    entered.countDown();
    if (!release.await(10, TimeUnit.SECONDS)) {
        throw new IllegalStateException("test gate timeout");
    }
}

// Test side (publish/assert helpers provided by the application):
publishEvent(eventId);
assertThat(entered.await(5, TimeUnit.SECONDS)).isTrue();
try {
    assertInFlightState(eventId);
} finally {
    release.countDown();
}
```

Every wait has a timeout, and `finally` guarantees releasing the thread even if assertions fail. This is a **test-only** mechanism; never leave production listeners waiting indefinitely on a latch. When outcomes live outside the JVM, Awaitility querying a DB/API is usually a better fit.

## 7. Waiting for Confirms, RPC, and DLQ on the Right Signals

### 7.1. Correlated Publisher Confirms

With Spring Boot configured with `spring.rabbitmq.publisher-confirm-type: correlated` and an appropriate template, await the future of **one specific publish**:

```java
CorrelationData data =
        new CorrelationData(UUID.randomUUID().toString());

rabbitTemplate.convertAndSend(
        "orders.events.x", "orders.created", eventId, data);

CorrelationData.Confirm confirmation =
        data.getFuture().get(10, TimeUnit.SECONDS);
assertThat(confirmation.isAck()).isTrue();
```

Import `org.springframework.amqp.rabbit.connection.CorrelationData`. On timeout, the publish may have reached the broker while the confirm was lost; do not resend by default with a new business ID. Broker ACK also does not prove the consumer received or processed successfully. If unroutable detection is required, enable mandatory + returns and check `CorrelationData.getReturned()`.

### 7.2. RPC Responses

A reply queue may hold late responses or responses from other requests. When testing request-reply, use `correlationId` to look up the right future, verify payload/schema, and then remove the pending entry. Do not `sleep` and read "any message" from the reply queue. Client timeout does not cancel server work, so retries must carry a stable logical request ID to protect idempotency.

### 7.3. Retries and Dead-Letter Queues

Consumer failure tests need to know the **final outcome**: the message was processed successfully after bounded retries, or rejected with `requeue=false` into a terminal DLQ. You can use a test-only listener on the DLQ recording `messageId`/`eventId` and signaling; if using `basicGet` or `RabbitTemplate.receive`, remember those are **consuming** operations that alter queue state.

The number of times Spring Retry invokes a handler within one delivery **does not equal** the broker redelivery count or `x-death`; tests must not equate them. A poison message requeued indefinitely can make a test "see an error" without proving the system terminates.

## 8. Timeouts, Polling, and Negative Testing

| Parameter | Meaning | Considerations |
| --- | --- | --- |
| `atMost(10s)` | Total deadline for the condition. | Must be bounded and account for expected retry/backoff. |
| `pollInterval(100ms)` | Polling frequency. | Do not overload the DB/broker. |
| `pollDelay(...)` | Delay before the first poll if genuinely needed. | Optional; can check immediately. |
| `during(...)` | Condition stays continuously true for a window. | Does not prove "never". |
| `latch.await(timeout)` | Wait for an internal signal. | Signal must correspond to the completion point. |
| `future.get(timeout)` | Wait for an identified result. | Clean up pending state after timeout. |

If three retries use backoffs of 500 ms and 1 second, backoff alone takes 1.5 seconds, before counting processing or broker time. Setting `atMost(1s)` cannot wait for the result across the full retry chain. Yet setting every timeout to 5 minutes can mask genuine performance regressions.

**Negative testing:** `hasDuplicate(eventId) == false` at a single instant does not prove a duplicate will not appear moments later. You can use an observation window:

```java
await().during(Duration.ofSeconds(1))
        .atMost(Duration.ofSeconds(3))
        .untilAsserted(() ->
                assertThat(repository.hasDuplicate(eventId)).isFalse());
```

This only checks within a 1-second window. For critical side effects, use unique constraints/idempotency and fault injection to prove duplicate prevention rather than merely relying on "no duplicate seen yet".

## 9. Diagnosing When a Condition Is Not Met

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Listener log exists but Awaitility times out | Log at start of method; handler threw or DB not yet committed. | Wait for final state, inspect errors and transactions. |
| Flaky only on CI | Container readiness, resource contention, DB locks, network. | Separate startup time from processing time and collect logs. |
| Old test data leaked | Fixed IDs or competing consumers on the same queue. | Unique IDs, isolate topology and data. |
| `@Transactional` test times out | Consumer cannot see uncommitted fixture data. | Commit fixture before publishing. |
| Queue `ready=0` yet business unfinished | `unacked`, DLQ, routing error, another consumer. | Check bindings, ready/unacked, listener logs. |
| Broker ACKed yet test incomplete | Confirm is neither consumer ACK nor DB commit. | Verify each confirmation layer separately. |
| Latch never signaled | Registered too late, wrong correlation, code never reached callback. | Register before publish; trace ID. |
| DLQ has no message | Retries not exhausted, requeued, wrong DLX/binding. | Check recoverer, topology, broker logs. |

Add a condition alias so failure messages carry context:

```java
await("processed eventId=" + eventId)
        .atMost(Duration.ofSeconds(10))
        .untilAsserted(() ->
                assertThat(repository.isProcessed(eventId)).isTrue());
```

When a test fails, record `eventId`/`workflowId`, queue/routing key, listener exception, retry attempt count, DB transaction status, and broker metrics like `messages_ready`/`messages_unacknowledged`. Never log passwords or payloads containing sensitive data.

## 10. Practice Matrix

| Case | Action | Wait condition |
| --- | --- | --- |
| **T1 — Success** | Publish new event ID. | Probe/DB for exact ID transitions to completed. |
| **T2 — Slow consumer** | Block fake dependency with latch. | Wait until handler entered, release, wait for result. |
| **T3 — Transient retry** | Handler fails twice then succeeds. | Wait for final state and count attempts if needed. |
| **T4 — Poison message** | Handler always fails, reject without requeue. | Wait for exact message in terminal DLQ. |
| **T5 — Publisher confirm** | Publish with `CorrelationData`. | Future returns ACK/NACK for exact attempt. |
| **T6 — RPC** | Send request with `correlationId`. | Wait for response with matching correlation/payload. |
| **T7 — Redelivery** | Disconnect consumer on test broker. | Wait for recovery outcome, check idempotency. |
| **T8 — Parallel tests** | Multiple distinct event IDs. | Each test asserts only its own event. |
| **T9 — Routing failure** | Send unmatched routing key. | Observe publisher return when mandatory is enabled. |
| **T10 — Transaction** | Prepare committed DB fixture. | Consumer sees fixture, outcome is committed. |

Checklist:

- [ ] Test has an observable business condition, not just a fixed wait duration.
- [ ] Every wait has a finite timeout and clear failure message.
- [ ] Never use `Thread.sleep` as an indicator of success.
- [ ] Probes are updated after the work being proved; DB commits have separate assertions.
- [ ] Every test uses its own ID; avoid unintended competing consumers on one queue.
- [ ] Callbacks, latches, or futures are registered before publishing.
- [ ] Broker/container readiness is separated from business conditions.
- [ ] Do not confuse broker publisher confirms, consumer ACKs, and business outcomes.
- [ ] Retries/DLX/DLQ have a terminal point; clean up test resources after completion.

## 11. Self-Check Questions

1. Why can `Thread.sleep(2000)` simultaneously make a test slow and flaky?
2. Does Awaitility always wait the full `atMost(10s)`? When does it stop?
3. When is using `CountDownLatch` better than Awaitility polling?
4. Listener sets `completed=true` before DB commit: can the test conclude data was persisted successfully?
5. Why does `messages_ready=0` not prove the consumer finished processing?
6. Why must a distinct `correlationId` be used when testing multiple concurrent RPCs?
7. Why can `@Transactional` on a test method prevent a listener from seeing fixtures?
8. When a producer receives a publisher confirm ACK, what steps still need testing if business completion on the consumer is required?
9. Can `x-death` be used to count how many times Spring Retry called a handler within the same delivery?
10. Does checking "no duplicate for 1 second" prove exactly-once? What stronger mechanism is needed?

**Exercise:** replace `ProcessedOrderProbe` with a repository storing `ProcessedEvent(eventId, status)`. Write three tests: a successful event, a transient error retried until success, and a permanent error moving to a terminal DLQ. For each test, specify the wait condition, timeout, event ID, commit point, attempt count, and how fixed `sleep` is avoided.

**Completion criteria:** learners can write RabbitMQ/Spring AMQP integration tests using Awaitility or bounded synchronization signals, assert on exact final outcomes rather than wait durations, and diagnose flakiness from consumers, queues, transactions, retries, or CI.
