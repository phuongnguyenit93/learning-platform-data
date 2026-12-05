# Choosing Unit, Integration, and End-to-End Tests for Messaging Flows

## 1. Why Do RabbitMQ Flows Need Multiple Testing Levels?

In the **Testing** chapter of **Spring AMQP**, a business flow typically spans multiple asynchronous components:

```mermaid
flowchart LR
    A["HTTP API / Scheduler"] --> P["Publisher / RabbitTemplate"]
    P --> E["RabbitMQ exchange"]
    E -->|"binding + routing key"| Q["Queue"]
    Q --> L["@RabbitListener"]
    L --> S["Application service"]
    S --> DB[("Database")]
    L -. "exception / reject" .-> DLQ["Dead-letter queue"]
    S -. "result event" .-> R["Other consumer / service"]
```

A test that only calls the listener method directly can verify that the processing logic is correct, but **it does not prove that a message passes through the exchange, binding, queue, or acknowledgement**. Conversely, a test that connects to a real RabbitMQ broker and only checks whether the listener was invoked can miss transaction bugs, duplicate processing, and the final state in the database.

Therefore, the question is not "should we write unit tests or integration tests?", but rather **which testing level does each risk require to be detected quickly with sufficiently strong evidence?**

Learning objectives:

1. Distinguish **unit testing**, **integration testing**, and **end-to-end (E2E) testing** in asynchronous systems.
2. Choose the level based on the **boundary under verification**: Java code, Spring container, RabbitMQ, database, or multiple services.
3. Use JUnit, Mockito, `spring-rabbit-test` utilities, Testcontainers, and conditional waiting to write repeatable tests.
4. Build a test matrix covering routing, serialization, retry, ack, dead-letter, transactions, idempotency, ordering, and reconnect.
5. Avoid flaky tests, arbitrary timing dependencies, leftover data, and the false conclusion that "publish succeeded" means "business flow completed".

## 2. Where Do the Three Levels Differ in Boundaries?

| Characteristic | Unit test | Integration test | E2E test |
|---|---|---|---|
| Scope | One class/function and mocked collaborators | Multiple components wired with real infrastructure, e.g. Spring + RabbitMQ | Entire chain from user input to business outcome across services |
| Real RabbitMQ | **Not needed** | **Yes** when verifying broker-specific behavior | **Yes**, via an environment as close to production as possible |
| Real Database | Usually no | Yes when verifying repositories/transactions | Yes, or equivalent storage from the real execution path |
| Execution time | Fast, usually milliseconds | Medium, must initialize containers/contexts | Slow, many dependencies and failure points |
| Isolation | High | Medium, requires separating queues/vhosts/data | Lower, requires managing the entire environment |
| On failure | Points to local logic/configuration | Points to the Spring–broker–DB boundary | Points to cross-service contracts and behavior |
| Verification example | Publisher chooses the right routing key | Broker actually routes through the binding | API returns the right status, downstream updates accurately |
| Insufficient to prove | Broker works, redelivery/ack | The entire customer journey | All minor edge cases with fast feedback |

### 2.1. Do Not Call It "Integration" Just Because Spring Starts Up

`@SpringBootTest` loads the Spring context, but if every dependency is mocked and there is no real broker or database, that test mainly checks **wiring/component behavior**, not communication with RabbitMQ. Similarly, invoking `TestRabbitTemplate` directly against a listener without going through a broker **does not verify RabbitMQ routing**.

Conversely, an integration test does not have to boot every service in the company. Testing a `RabbitTemplate` sending through a real exchange to a real listener, and asserting state on a real database, is already **a valuable integration test**.

### 2.2. Three Questions to Choose the Level

1. **Where do I want to catch bugs?** Payload parsing, DTO mapping, DB transactions, or connectivity between service A and B?
2. **What evidence do I need?** Mockito verify, a record in a queue, a database commit, or a customer-visible state?
3. **What cannot be faithfully simulated?** Broker ack/requeue/DLX, topic routing, publisher confirms, and crashes between commit and ack must be tested against appropriate infrastructure.

**Practical rule of thumb:** test many business error cases in unit tests; test critical infrastructure boundaries in integration tests; pick a few representative journeys and system-level recovery scenarios for E2E tests.

## 3. Risk-Based Test Selection Matrix

| Question / condition to prove | Primary level | Should another level be added? |
|---|---|---|
| Must `OrderPaid` with a negative amount be rejected? | Unit | Integration if the exception affects ack/reject |
| Is the DTO parsed correctly or is an invalid schema rejected? | Unit | Integration to verify `MessageConverter` + container |
| Does the publisher choose the right exchange/routing key? | Unit | **Yes:** integration because bindings can be misdeclared |
| Does a direct/topic/fanout exchange route to the right queue? | Integration with broker | E2E if routing spans multiple services |
| Is the message serialized with the right content type/headers? | Unit/contract test | Integration with real producer–consumer |
| Does the listener start up and subscribe to the queue? | Integration | E2E for real readiness state |
| Are exceptions retried with max attempts/backoff? | Unit for policy | Integration to confirm container and DLQ behavior |
| Does reject `requeue=false` go to the DLQ? | Integration | E2E if there is a separate DLQ/replay service |
| Does a DB commit followed by a lost broker ack avoid crediting twice? | Integration with real DB + broker | Fault-injection E2E for critical flows |
| Do publisher confirms/returns trigger when routing is invalid? | Integration with broker | E2E if the result affects the HTTP response |
| Is event ordering per `orderId` preserved across multiple consumers? | Integration under concurrency | E2E when there are multiple producers/replicas |
| From placing an order via API to invoice generation and notification update? | E2E | Unit/integration for individual edges to diagnose failures |
| Broker restart, service reconnect, and backlog processing? | Integration/fault injection | E2E for operational criteria |
| Do tokens/PII stay out of logs when a listener fails? | Unit + integration | Verify E2E observability pipeline when needed |

Having an important invariant appear at multiple levels is **not useless duplication**, because it covers different boundaries. For example: unit tests prove a duplicate becomes a no-op in the service; integration tests prove real redelivery does not update the DB twice; E2E tests prove that after a restart the customer is only charged once.

## 4. A Shared Sample Flow Across All Three Levels

Suppose a system receives payment events and updates orders. Illustrative message: `eventId|orderId|amountCents`.

- The producer uses `RabbitTemplate` to send to a **direct exchange** `orders.payments.exchange` with routing key `orders.paid`.
- The queue `orders.paid.queue` receives messages via a binding, with dead-letter exchange `orders.payments.dlx`.
- `@RabbitListener` decodes the payload and calls a service to apply the state **at most once per `eventId`**.
- Permanent data errors are rejected without requeue; transient infrastructure errors are retried a bounded number of times according to a separate policy.

### 4.1. Payload Contract, Publisher, and Listener

```java
public record PaidEvent(String eventId, String orderId, long amountCents) {
    public PaidEvent {
        if (eventId == null || eventId.isBlank()
                || orderId == null || orderId.isBlank()
                || eventId.contains("|") || orderId.contains("|")
                || amountCents <= 0) {
            throw new IllegalArgumentException("INVALID_PAID_EVENT");
        }
    }

    public String encode() {
        return eventId + "|" + orderId + "|" + amountCents;
    }

    public static PaidEvent decode(String raw) {
        String[] fields = raw.split("\\|", -1);
        if (fields.length != 3) {
            throw new IllegalArgumentException("INVALID_PAID_EVENT");
        }
        try {
            return new PaidEvent(
                    fields[0], fields[1], Long.parseLong(fields[2]));
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException("INVALID_PAID_EVENT");
        }
    }
}
```

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class PaidEventPublisher {
    private final RabbitTemplate template;

    public PaidEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publish(PaidEvent event) {
        template.convertAndSend(
                PaidEventTopology.EXCHANGE,
                PaidEventTopology.ROUTING_KEY,
                event.encode());
    }
}
```

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

public interface PaymentApplier {
    void applyOnce(PaidEvent event);
}

@Component
public class PaidEventListener {
    private final PaymentApplier applier;

    public PaidEventListener(PaymentApplier applier) {
        this.applier = applier;
    }

    @RabbitListener(id = "paidListener", queues = PaidEventTopology.QUEUE)
    public void onMessage(String payload) {
        applier.applyOnce(PaidEvent.decode(payload));
    }
}
```

Note: the `|`-delimited payload is only used to illustrate test layering; real applications should use JSON/Avro/Protobuf with a schema, standardized message IDs, and trace IDs. `PaymentApplier` is an interface implemented by the transactional/idempotency service in production; tests can replace it with a controlled fake.

### 4.2. Topology for the Integration Environment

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
public class PaidEventTopology {
    public static final String EXCHANGE = "orders.payments.exchange";
    public static final String ROUTING_KEY = "orders.paid";
    public static final String QUEUE = "orders.paid.queue";
    public static final String DLX = "orders.payments.dlx";
    public static final String DLQ = "orders.payments.failed";
    public static final String DEAD_KEY = "orders.failed";

    @Bean DirectExchange paidExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean DirectExchange paidDlx() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean Queue paidQueue() {
        return QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
    }

    @Bean Queue paidDlq() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean Binding paidBinding(
            @Qualifier("paidQueue") Queue queue,
            @Qualifier("paidExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange).with(ROUTING_KEY);
    }

    @Bean Binding paidDeadBinding(
            @Qualifier("paidDlq") Queue queue,
            @Qualifier("paidDlx") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange).with(DEAD_KEY);
    }
}
```

Bean definitions only **declare the topology**; they do not prove by themselves that the broker created the expected exchanges/bindings. Integration tests must actually run `RabbitAdmin`/appropriate auto-declaration configuration and send through a real broker. If a queue already exists with different arguments, RabbitMQ may refuse redeclaration; use an isolated broker so production queues are unaffected.

## 5. Unit Tests: Verify Decisions in Java Without Starting a Broker

Unit tests are the fastest and most accurate way to catch bugs in `decode`, validation, service invocation, and routing key selection. Use **JUnit 5** and **Mockito**, instantiating classes with `new` and mocking collaborators.

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

class PaidEventUnitTest {
    @Test
    void rejectsInvalidAmountBeforePublish() {
        assertThrows(IllegalArgumentException.class,
                () -> new PaidEvent("evt-1", "order-1", -1));
    }

    @Test
    void publisherUsesIntendedExchangeAndRoutingKey() {
        RabbitTemplate template = mock(RabbitTemplate.class);
        PaidEventPublisher publisher = new PaidEventPublisher(template);

        PaidEvent event = new PaidEvent("evt-1", "order-1", 2500);
        publisher.publish(event);

        verify(template).convertAndSend(
                PaidEventTopology.EXCHANGE,
                PaidEventTopology.ROUTING_KEY,
                "evt-1|order-1|2500");
        verifyNoMoreInteractions(template);
    }

    @Test
    void listenerDelegatesDecodedEventToBusinessService() {
        PaymentApplier applier = mock(PaymentApplier.class);
        PaidEventListener listener = new PaidEventListener(applier);

        listener.onMessage("evt-2|order-9|7900");

        verify(applier).applyOnce(
                new PaidEvent("evt-2", "order-9", 7900));
    }

    @Test
    void malformedPayloadDoesNotCallBusinessService() {
        PaymentApplier applier = mock(PaymentApplier.class);
        PaidEventListener listener = new PaidEventListener(applier);

        assertThrows(IllegalArgumentException.class,
                () -> listener.onMessage("not-a-valid-message"));
        verifyNoInteractions(applier);
    }
}
```

**What this test confirms:** the publisher called `convertAndSend` with the three expected arguments; the listener parses and invokes the domain service properly. **What it does not confirm:** whether the exchange exists, whether the routing key has a binding, how the message is serialized on the wire, RabbitMQ ack/requeue, or database commit. Calling a `@RabbitListener` method directly also **does not activate container mechanics**.

### 5.1. Unit Testing Business Logic and Idempotency

Add multiple unit tests for `PaymentApplier`:

- First-time event: applies the change and records the processed `eventId`.
- Duplicate `eventId` with identical content: returns the stored result and **does not apply side effects a second time**.
- Duplicate ID with different payload: returns a conflict.
- Already-canceled order or invalid amount: final business outcome, without blind retries.
- DB adapter throws a transient error: the service does not report a false success.

However, **mocked repositories cannot prove that transactions or unique constraints work properly under two competing consumers**. An integration test with a real database is required to ensure two concurrent operations cannot both succeed in inserting/updating.

## 6. Component Tests with `spring-rabbit-test` Utilities

Spring AMQP provides `spring-rabbit-test`, which supports testing listeners without requiring a broker in every test:

| Tool | What it verifies | What it does not verify |
|---|---|---|
| `TestRabbitTemplate` | Invokes listeners through test infrastructure; component-level request–reply | Does **not** verify broker routing, exchanges/bindings, network, or ack/DLX |
| `@RabbitListenerTest` + `RabbitListenerTestHarness` | Spies on, captures arguments, results, and exceptions of listeners with an ID | Does not create a broker and does not replace E2E testing |
| `@SpringRabbitTest` | Adds `RabbitTemplate`, `RabbitAdmin`, container factory, etc. to the Spring test context | Not needed alongside `@SpringBootTest` with Boot auto-configuration |
| `@RabbitAvailable` | Checks whether a shared broker is available and declares/purges test queues | If no broker is available, by default it may **skip** the test rather than fail CI |

**Important detail:** `TestRabbitTemplate` looks up the listener container in the context and **invokes the listener directly on the test thread**, primarily routing by **queue name**. It does not send over a real RabbitMQ broker, so a test passing with `TestRabbitTemplate` **is not evidence that the exchange, binding, or DLQ is configured correctly**.

`@RabbitListenerTest` can place a Mockito spy on the listener method, and `RabbitListenerTestHarness.getNextInvocationDataFor(id, timeout, unit)` helps wait for an asynchronous invocation by ID. To spy/capture, the listener method must not be `final` and must declare an `id` on `@RabbitListener`.

Minimal test harness example (connection/container beans must be configured compatibly with the test context):

```java
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.test.RabbitListenerTestHarness;

// When the context uses @RabbitListenerTest(capture = true)
// and the listener declares @RabbitListener(id = "paidListener", ...):
RabbitListenerTestHarness.InvocationData invocation =
        harness.getNextInvocationDataFor(
                "paidListener", 10, TimeUnit.SECONDS);

assertNotNull(invocation);
assertEquals("evt-2|order-9|7900",
        invocation.getArguments()[0]);
```

This snippet illustrates a **test method fragment**, not a standalone Java file. Do not treat the spied listener invocation count as proof that the message was **acked** or that database changes were **committed**. To verify business outcomes, assert state on a repository/DB or an observable test sink.

## 7. Integration Tests: Running Real RabbitMQ with Testcontainers

To satisfy the requirement "`RabbitTemplate` actually sends through an exchange and binding to `@RabbitListener`", a real broker is needed. **Testcontainers** spins up an isolated RabbitMQ instance for the test class, avoiding reliance on a broker running on a developer's machine or shared queues used by another team.

### 7.1. Test Dependencies

Maven example with `test`-scoped dependencies, using a compatible Spring Boot BOM and Testcontainers version:

```xml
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
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>rabbitmq</artifactId>
    <scope>test</scope>
</dependency>
```

The `org.testcontainers:*` coordinates above are the common form for Testcontainers **1.x**. Testcontainers **2.x** may change artifact IDs (such as `testcontainers-rabbitmq` and `testcontainers-junit-jupiter`); choose according to your project's BOM/Spring Boot release line. Do not mix artifacts from two major versions.

`@ServiceConnection` is supported in compatible Spring Boot versions (Spring Boot **3.1+**); it supplies `RabbitConnectionDetails` from `RabbitMQContainer` so the application connects to the right dynamic host/port. When not using this Boot support, you can configure `spring.rabbitmq.host/port/username/password` via `@DynamicPropertySource`.

### 7.2. Integration Test Going Through a Real Broker

This example uses a fake `PaymentApplier` **only in tests** to observe that the listener received the message. It verifies the path `RabbitTemplate → exchange → binding → queue → @RabbitListener`, though it does not yet test the database or retries.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
@Import(PaidEventIntegrationTest.SinkConfiguration.class)
class PaidEventIntegrationTest {

    @Container
    @ServiceConnection
    static final RabbitMQContainer rabbit = new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:4.1-management"));

    @Autowired PaidEventPublisher publisher;
    @Autowired RecordingPaymentApplier sink;

    @Test
    void messageCrossesRealExchangeBindingQueueAndListener()
            throws InterruptedException {
        PaidEvent event = new PaidEvent("it-event-001", "it-order-7", 3200);
        publisher.publish(event);

        assertTrue(sink.received.await(10, TimeUnit.SECONDS),
                "Listener did not receive event through broker");
        assertEquals(event, sink.lastEvent.get());
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class SinkConfiguration {
        @Bean
        @Primary
        RecordingPaymentApplier recordingPaymentApplier() {
            return new RecordingPaymentApplier();
        }
    }

    static class RecordingPaymentApplier implements PaymentApplier {
        final CountDownLatch received = new CountDownLatch(1);
        final AtomicReference<PaidEvent> lastEvent = new AtomicReference<>();

        @Override
        public void applyOnce(PaidEvent event) {
            lastEvent.set(event);
            received.countDown();
        }
    }
}
```

This assumes the `@SpringBootTest` application has `PaidEventTopology`, publisher, listener, and standard `RabbitAdmin` auto-declaration configured. If the production `PaymentApplier` implementation also requires a database at startup, isolate the test configuration/scan only the needed beans or add a database Testcontainer; `@Primary` only determines which bean is injected and **does not guarantee other production beans will not initialize**.

**Why this test is valuable:** if the exchange/binding is wrong, the message will not reach the listener and the latch will time out. However, the latch is counted down **before the listener returns**, so this is **not** evidence that the broker received an ack; proving ack/requeue requires a separate test that observes broker state after processing.

### 7.3. Testing Database Interaction and Idempotency

When you need to verify commits:

1. Use a PostgreSQL/MariaDB Testcontainer or a database equivalent to production.
2. Keep the real `@Transactional`, `event_id` unique constraint, and real repository.
3. Publish an event and wait using **Awaitility** until the DB stores the `processed_events` record with the expected ID.
4. Publish the **same eventId and payload** again and confirm there is only **one side effect**.
5. Have two messages with the same ID run near-simultaneously; confirm the unique index/transaction prevents a double-write.

Assertion example:

```java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Duration;

publisher.publish(new PaidEvent("evt-77", "order-77", 8800));

await().atMost(Duration.ofSeconds(15)).untilAsserted(() ->
        assertEquals(1, jdbc.queryForObject(
                "SELECT COUNT(*) FROM processed_events WHERE event_id = ?",
                Integer.class, "evt-77")));

publisher.publish(new PaidEvent("evt-77", "order-77", 8800));

// Check after the system has observed a second processing attempt or via
// a bounded stability condition; do not assert immediately after publish.
// Inventory tables/data must confirm there is no second side effect.
```

This snippet is an **assertion illustration** inside an integration test that has `jdbc`, `publisher` beans, and the Awaitility dependency; it is not a standalone test to copy verbatim. Checking only `COUNT(processed_events)=1` is insufficient if the handler accidentally applies a side effect twice before inserting the dedup row. Also verify **balances/domain state**, event logs, and transaction behavior.

## 8. E2E Tests: Start from User Behavior, End at Business State

An E2E test goes through a **real entry point** (HTTP API, batch job, or command) and a **real exit point** (database, downstream event, or state-query API). For example:

```mermaid
sequenceDiagram
    autonumber
    participant T as E2E test client
    participant API as Orders API
    participant DB as Order database
    participant R as RabbitMQ
    participant W as Payment worker
    participant P as Read model / Notification
    T->>API: POST /orders/{id}/pay
    API->>DB: Commit payment request + outbox
    API-->>T: 202 Accepted + operationId
    DB-->>R: Outbox relay publish OrderPaid
    R->>W: Deliver message
    W->>DB: ApplyOnce/Commit paid state
    W-->>P: Publish result event
    T->>API: GET /orders/{id}
    API-->>T: status=PAID
    Note over T,P: Test verifies the exact final state, not just the listener call
```

### 8.1. Contracts That Need Verification

In E2E tests, evidence typically includes:

- The HTTP request creates the command successfully and returns a traceable `operationId`, **without waiting indefinitely** for every consumer to finish.
- The event is published, routed, and consumed; the order status reaches `PAID` within the business deadline.
- Downstream outputs (invoices/notifications) match the contract and do not create duplicate data.
- When the broker temporarily stops, the outbox retains the work; after recovery, the same `operationId` completes exactly once at the business level.
- A message with invalid data is classified and has an observable status, rather than silently disappearing.

### 8.2. E2E Skeleton with a Bounded Deadline

```java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;

// Sample to adapt to actual endpoints, DTOs, and multi-service environments.
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class PaymentFlowE2ETest {
    @Autowired TestRestTemplate http;
    @Autowired OrderStatusProbe orders; // Adapter reading DB/status API.

    @Test
    void paymentRequestEventuallyBecomesPaid() {
        String orderId = "e2e-order-1001";
        // Assume fixtures have created orderId and it is eligible for payment.
        http.postForEntity("/orders/{id}/pay", null,
                Void.class, orderId);

        await().atMost(Duration.ofSeconds(30))
                .pollInterval(Duration.ofMillis(200))
                .untilAsserted(() -> assertEquals(
                        "PAID", orders.findStatus(orderId)));
    }

    interface OrderStatusProbe {
        String findStatus(String orderId);
    }
}
```

This is an **illustrative skeleton**, not a plug-and-play test: you must implement `OrderStatusProbe`, create fixtures, and check the HTTP status; if services run separately, the client should call the E2E environment's endpoints rather than booting only a single Spring context. The E2E environment needs real brokers, databases, and services/relays (or clearly defined equivalents).

**Do not** use E2E tests to cover every validation branch, as they will be too slow and hard to root-cause. That is primarily the job of unit and integration tests.

## 9. Testing RabbitMQ Behaviors That Cannot Be Proven with Mocks

### 9.1. Routing and Serialization

With a real broker, declare explicit bindings and send via `RabbitTemplate`:

- **Positive:** valid routing key, target queue receives the message, listener parses it with the right content type/schema.
- **Negative:** wrong routing key, target queue does not receive it; if `mandatory`/publisher returns are enabled, verify the **returned** callback.
- **Topology drift:** queue already exists with mismatched arguments; confirm startup fails with a clear error rather than "silently staying green".
- **Compatibility:** producer emits payload version `v2`—does a `v1` consumer accept the new field? Use separate contract/schema tests before hitting the broker.

Do not treat `RabbitTemplate.convertAndSend(...)` returning without an exception as proof that the broker stored the message. For publisher confirms, enable the feature and record ack/nack; for routing that misses queues, check publisher returns. **Confirms only verify the broker**, not the business handler.

### 9.2. Ack, Reject, Retry, and Dead-Letter

This is where real broker integration tests truly differ from unit tests. A controlled scenario:

1. Define a queue with a DLX and DLQ; a listener receiving an invalid payload can throw `AmqpRejectAndDontRequeueException`.
2. Publish a message carrying a specific `eventId` with invalid content.
3. Wait until the broker routes **that exact message** into the DLQ; check `messageId` or the ID in the payload.
4. Confirm the main queue has no remaining ready/unacked messages after the recoverer finishes.
5. Confirm the message had no side effects in the database, and the DLQ preserves the information needed for investigation.

```java
// Example code in a listener for the test environment:
throw new org.springframework.amqp.AmqpRejectAndDontRequeueException(
        "BAD_SCHEMA");
```

**Condition:** the queue must have the proper DLX/binding; otherwise, rejecting without requeue can drop the message. For retries, configure `RetryInterceptorBuilder`/a policy with `maxAttempts` and a recoverer, then verify the actual attempt count. If the service finishes retrying and the recoverer **swallows the exception**, the container may ack instead of dead-lettering. Therefore, **DLQ behavior must be tested through the broker**, not just `verify(recoverer)`.

### 9.3. Database Commit Followed by Lost Ack

The most important failure mode to test for idempotency:

```text
Delivery E1 → service commits DB → consumer loses connection before ack
                              ↓
                      broker redelivers E1
                              ↓
                    service recognizes existing eventId
                              ↓
                    does not debit/credit a second time
```

Unit tests prove the service has a duplicate branch. Integration/fault tests should perform:

- Have the worker process E1 and commit the DB.
- **Cut the connection right in the window before the broker receives the ack** using fault injection/a test hook.
- Wait for the broker to redeliver (or republish the same event ID when testing producer-retry idempotency).
- Check both the dedup record and **the final business state**, not just how many times the handler was called.

Randomly killing the broker does not guarantee hitting the exact failure window. Fault injection tests need a synchronization point/latch to reproduce the window deterministically. Never test by killing a production broker.

### 9.4. Infrastructure Retries vs. Business Error Classification

Distinguish three cases:

| Error | What unit tests should do | What integration tests should prove |
|---|---|---|
| **Business rejection** (e.g. already-canceled order) | Service returns `REJECTED`, no retry | Listener acks after saving the domain outcome; queue does not loop endlessly |
| **Transient** (DB unavailable) | Map exception as retryable | Transaction rolls back, bounded retry/backoff runs, then DLQ or proper recovery when exhausted |
| **Permanent malformed** | Parser reports `BAD_SCHEMA` | Container rejects without requeue, message reaches DLQ if DLX exists |

When counting retry attempts in tests, distinguish **service invocation count** from **broker delivery count**: stateless retry can re-invoke the listener within the same delivery; stateful retry can propagate the exception outward, leading to rollback/requeue/redelivery.

## 10. Waiting Asynchronously the Right Way Without Creating Flaky Tests

### 10.1. Do Not Use `Thread.sleep` as a Success Condition

```java
// PRONE TO FLAKINESS: fast on laptop, slow in CI:
publisher.publish(event);
Thread.sleep(2000);
assertEquals("PAID", repository.findStatus(orderId));
```

Replace it with a **bounded wait for a meaningful condition**:

```java
publisher.publish(event);
await().atMost(Duration.ofSeconds(15))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() ->
                assertEquals("PAID", repository.findStatus(orderId)));
```

Do not wait indefinitely. The timeout must account for listener initialization, broker startup, CI CPU load, and retry backoff. On timeout, print **controlled diagnostics**: event ID, queue name, consumer count, DLQ depth, retry attempts, and DB state; avoid dumping raw payloads/tokens/PII.

### 10.2. Common Causes of Flakiness

| Issue | Impact | Fix |
|---|---|---|
| Reusing a shared queue from another test run | Test receives the wrong message or stale DLQ entries | Isolated broker/container or unique queue/vhost per suite |
| Parallel tests sharing a queue | Competing consumers cause tests to steal each other's messages | Partition suites by queue, disable parallelism for shared-queue tests |
| Asserting immediately after publish | Listener has not had time to run | Awaitility or a latch with a timeout |
| Waiting only on a latch at the start of the method | Assumes business flow finished even if the transaction has not committed | Wait for **durable state** in the DB, then verify ack separately |
| Sending before topology is created | Publish happens before bindings/consumers start up | Initialize queues/bindings and probe readiness before the test |
| Using fixed port `5672` | Collisions in dev/CI environments | Testcontainers dynamic port mapping / `@ServiceConnection` |
| Tests using `Clock.systemUTC()` and wall-clock time | TTL/delay boundaries vary on every run | Inject a `Clock` for time logic; test broker TTL separately |
| Async listener spawns an executor and returns early | Test may pass while broker acks before side effects occur | Test completion/transaction, not just that the callback was entered |
| Mocking too deeply | Misconfigured bindings, exception wrappers, and redelivery go undetected | Add broker integration tests and a few critical E2E tests |

### 10.3. Keeping Tests Independent

- Generate a unique `eventId` per test, while **reusing the same ID** when testing retries/duplicates.
- If using DB data, seed fixtures per transaction/namespace or clean up cleanly before/after the test; because consumers run on separate threads, `@Transactional` on the **test method** does not wrap the listener's transaction.
- Do not use `RabbitTemplate.receive()` to "peek at a queue" while a production listener is active: it can accidentally **steal a message** meant for the listener.
- Only purge a test queue when certain no other consumer is reading from it; purging destroys pending messages.
- When handling sensitive data, only use **fake tokens/emails** to test logging; never place real credentials in assertions or failure logs.

## 11. Organizing CI: Fast on PRs, Deep in Test Environments

A practical layering strategy:

| Stage | Test suite | Goal |
|---|---|---|
| Every commit/PR | Unit + parser/contract + brokerless component tests | Fast feedback, catch logic bugs |
| Every PR or merge | Key broker integration tests with Testcontainers | Catch binding, converter, listener startup, and ack/DLQ bugs |
| Nightly / pre-release | Full integration with real DB, retry, concurrency, controlled fault injection | Verify transactions/redelivery and version compatibility |
| Staging / release gate | Representative E2E journeys + broker recovery | Guarantee cross-service flows meet SLOs |

Do not treat the unit/integration/E2E ratio in the "testing pyramid" as a rigid quota. If a system is mainly routing and retry logic, broker integration tests **carry very high value**. Even so, full-system E2E tests are expensive and prone to failing due to dependencies outside the code being changed; select high-risk flows rather than duplicating every unit-test branch into E2E.

When an E2E test fails, trace by `eventId`/`operationId` across **producer → exchange/queue → listener → database/downstream** to isolate the fault quickly, rather than just reading a "condition not met in 30 seconds" exception.

## 12. A Complete Test Plan for the OrderPaid Feature

Before implementation, write down explicit **invariants**:

1. A valid `OrderPaid` has a positive amount and a stable ID.
2. Each `eventId` applies its side effect **only once**, even when the broker redelivers.
3. Valid messages follow `exchange → binding → queue → listener`.
4. Permanently invalid payloads do not requeue infinitely; when properly configured, they land in the DLQ.
5. Transient database errors roll back and are retried within budget.
6. The API/producer does not equate publisher confirms with business completion.
7. After a broker restart, the backlog can be drained and business state can be reconciled.

Minimum matrix for team review:

| ID | Description | Test level | Passing evidence |
|---|---|---|---|
| U-01 | Parse/validate `OrderPaid` | Unit | Exact exception/code |
| U-02 | Publisher calls right exchange/key | Unit | Mockito verify |
| U-03 | Business duplicate and conflict | Unit | Correct no-op/conflict |
| C-01 | Listener adapter receives String and calls service | Component | Spy/capture args |
| I-01 | End-to-end broker routing within one service | Integration | Handler receives exact `eventId` |
| I-02 | JSON/message converter schema compatibility | Integration | Correct DTO/headers |
| I-03 | Malformed error → DLQ | Integration | DLQ holds the exact event, main queue is unstuck |
| I-04 | Rollback/bounded retry | Integration | Attempt count + terminal state |
| I-05 | DB commit + duplicate/redelivery | Integration | Correct DB state, single side effect |
| I-06 | Confirm/return for unroutable messages | Integration | Never falsely reported as queued |
| E-01 | HTTP payment → order `PAID` | E2E | Correct API and DB/read model |
| E-02 | Broker outage/recovery with outbox | E2E/fault | Zero lost operations, reconcilable |

**Passing criteria must never be merely "no exception thrown".** For instance, test I-03 must observe the exact event in the DLQ, test I-05 must verify **business state**, and E-02 must verify the operation completes after recovery—even if the message is delivered multiple times.

## 13. Exercises and Self-Check Questions

1. Why does testing `verify(rabbitTemplate).convertAndSend(...)` not prove that the exchange has a binding?
2. Compare `TestRabbitTemplate` and a `RabbitTemplate` connected to a RabbitMQ Testcontainer. When should you use each?
3. Write unit tests distinguishing a message rejected due to a negative amount from a transient database error. How should each error affect retries?
4. With a direct exchange, how do you prove a wrong routing key causes an unroutable message rather than the producer simply "sending without error"?
5. Why is a latch counted down when the listener starts insufficient to confirm that the database transaction has committed?
6. Write an integration test for `AmqpRejectAndDontRequeueException` with a DLX; besides the listener failing, what must you assert on the broker?
7. If a publisher receives a confirm timeout, can the test conclude the message definitely never reached the broker? Describe how to test idempotency upon resend.
8. When two tests share the same queue and run in parallel, how can they cause flakiness? Propose an isolation strategy.
9. A system has 1,000 passing unit tests and 0 broker integration tests—what risks remain unverified?
10. Design an E2E test for **order-creation service → RabbitMQ → worker → invoice**, specifying input, correlation ID, passing criteria, and deadline.
11. If you need to verify ordering with multiple consumers, are unit tests enough? Describe the integration setup and the data to observe.
12. Write a runbook for when an integration test times out: in what order should you check topology, ready/unacked queue depth, consumer count, DLQ, safe logs, DB, and retry state?

## 14. References

- [Spring AMQP — Testing Support](https://docs.spring.io/spring-amqp/reference/testing.html): `spring-rabbit-test`, `TestRabbitTemplate`, `@RabbitListenerTest`, `@SpringRabbitTest`, and `@RabbitAvailable`.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@ServiceConnection`, `RabbitMQContainer`, and dynamic connection details.
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): `@RabbitListener` and how the container invokes listeners.
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/publisher-confirms-returns.html): publish confirmations, unroutable routing, and callbacks.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): reject, requeue, fatal errors, and container behavior.
- [Testcontainers — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/): running an isolated RabbitMQ broker in integration tests.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): why ack/confirm/redelivery must be verified independently.

**Takeaway:** Unit tests answer **"is my logic right?"**; integration tests answer **"do Spring AMQP, RabbitMQ, and the database interact properly?"**; E2E tests answer **"does the user's business flow run end-to-end with the right outcome?"**. For reliable asynchronous systems, pick testing levels according to **invariants and risk boundaries**, assert observable outcomes rather than just method invocation counts, and always design tests to tolerate retries, redelivery, and asynchronous completion times.
