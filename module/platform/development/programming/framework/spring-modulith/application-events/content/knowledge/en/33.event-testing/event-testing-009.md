# Testing Externalization

*Verify that application events are converted into external messages according to contract and can recover on failure*

Externalization moves application events across Spring Modulith module boundaries to another process or system, typically through a broker such as RabbitMQ or Kafka. When an event is annotated with `@Externalized`, the integration layer is responsible for converting the publication into a message, choosing the destination, and sending it according to transport configuration. Testing externalization must verify that entire contract: events are sent only when the business transaction commits, payloads can be decoded by consumers, messages arrive at the right destination, and delivery errors can be observed, retried, or recovered.

A unit test verifying that a service calls `publishEvent` does not prove a message reached the broker. A test checking only that a broker contains a message does not prove the event contract is valid or that transaction rollback suppresses sending. Therefore, split tests into layers and use a real broker in integration tests for broker-dependent semantics.

## 1. Define the scope to test

An externalization flow typically involves these components:

1. The source module mutates an aggregate and emits an application event.
2. The event is marked for externalization and has a target identifier.
3. The Event Publication Registry records the publication to be delivered.
4. The adapter converts the event into a message, serializes the payload, and selects the destination.
5. The broker receives the message and applies routing, durability, acknowledgement, or partitioning per configuration.
6. The consumer receives the message, decodes it, and applies side effects.
7. Metrics, logs, and traces enable observing outcomes; retries or resubmissions recover incomplete publications.

Tests should answer the following questions:

- Are events of the right type externalized to the intended target?
- Are unmarked events prevented from leaking outward unintentionally?
- Does transaction rollback prevent the message from being sent?
- Does the payload preserve event ID, type, schema version, and required data?
- Is the message routed to the right queue/topic and consumer?
- Does an unavailable broker or timeout retain the publication for recovery?
- Does the consumer handle message redelivery safely?
- Does error information suffice for investigation without exposing sensitive payloads?

## 2. Divide testing layers

You do not need a real broker for every test. Each layer should verify a specific contract:

| Test layer | Primary components | What to verify |
|---|---|---|
| Unit test | Event factories, mappers, and serializers | Event data, discriminators, target logic, and payloads |
| Application integration test | Spring context, publisher, transactions, and publication registry | Events are recorded properly; rollbacks create no committed publications |
| Adapter integration test | Spring Modulith integration and AMQP/Kafka adapter | Targets are mapped and messages are sent per configuration |
| Broker integration test | Real RabbitMQ/Kafka or Testcontainers | Routing, queues/topics, serialization, confirms, offsets, acknowledgements, and redelivery |
| Consumer integration test | Consumer with real database | Decoding, idempotency, retries, and side effects |
| Contract test | Independent producer and consumer | Both sides understand the same schema and version |
| Operational test | Metrics, logs, alerts, and runbooks | Failures are detected and operational telemetry is actionable |

Mocks make local logic checks fast, yet they cannot fully simulate broker topology, persistence, routing, or acknowledgements. Use integration tests wherever behavior depends on the messaging platform.

## 3. Define a stable event contract

Before testing transport, establish the payload as the contract between producer and consumer. Example:

```java
import java.time.Instant;
import java.util.UUID;
import org.springframework.modulith.events.Externalized;

@Externalized("orders.completed")
public record OrderCompleted(
    UUID eventId,
    UUID orderId,
    Instant completedAt,
    int schemaVersion
) {}
```

`eventId` identifies a single event emission and must remain unchanged across retries or resubmissions. `orderId` is the stable business identifier. `completedAt` represents when the event occurred; `schemaVersion` helps consumers recognize the payload structure. The target `orders.completed` is a logical identifier; the adapter and integration configuration determine which topic, exchange/routing key, or destination it maps to.

Do not use JPA entities or persistence objects as message contracts. Events should be immutable, appropriately sized, and contain only data consumers are authorized to receive. Do not put secrets or unnecessary personal data into payloads.

## 4. Testing serialization and schemas

Serialization tests verify that generated payloads conform to the contract before crossing the network. For JSON, verify:

- Field names, data types, and nullability follow conventions.
- UUIDs, timestamps, enums, and monetary amounts have consistent formatting.
- Event type/discriminator and schema version are preserved.
- Consumers can decode the payload into the expected event type.
- New fields or new subtypes follow the compatibility policy.
- Payloads contain no internal fields or sensitive data outside the contract.

Example round-trip test using the application's configured `ObjectMapper`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderCompletedSerializationTest {

    private final ObjectMapper objectMapper = applicationObjectMapper();

    @Test
    void serializesAndRestoresTheEventContract() throws Exception {
        var event = new OrderCompleted(
            UUID.fromString("6d947d20-5b1c-45c6-a6d6-87c7c96d9f12"),
            UUID.fromString("7b0e0d16-37b1-4b77-9a4d-bc7c7a8d8a01"),
            Instant.parse("2026-11-25T10:15:30Z"),
            1
        );

        String json = objectMapper.writeValueAsString(event);
        OrderCompleted restored = objectMapper.readValue(json, OrderCompleted.class);

        assertEquals(event, restored);
    }
}
```

`applicationObjectMapper()` represents the mapper configured in the test context; do not construct a default mapper that differs from the adapter's mapper. Maintain JSON fixtures for supported schema versions to catch incompatible changes when upgrading producers or consumers.

If using polymorphic events, verify stable discriminators and allow only allow-listed subtypes. Payloads with unsupported event types must fail according to an explicit policy rather than silently deserializing to a default subtype.

## 5. Testing transaction commit and rollback

One of the most important guarantees is that messages are externalized only after the business transaction commits. Tests must verify both branches:

- **Commit:** aggregate changes commit, the publication is recorded, and the message is sent to the broker.
- **Rollback:** the transaction fails, business changes roll back, and no message representing uncommitted changes is emitted.

You can write an application integration test with a real Spring context and adapter where the broker is replaced by a test broker. Invoke the use case through a Spring bean so the transaction proxy actually applies; do not instantiate services with `new` in tests because `@Transactional` and listener infrastructure might not be applied.

Example rollback scenario:

```java
@SpringBootTest
class OrderExternalizationTransactionTest {

    @Autowired CompleteOrder completeOrder;
    @Autowired OrderRepository orders;
    @Autowired RabbitTemplate rabbitTemplate;

    @Test
    void doesNotSendAnEventWhenTheBusinessTransactionRollsBack() {
        assertThrows(
            IllegalStateException.class,
            () -> completeOrder.completeAndFailAfterPublishing(testOrderId())
        );

        assertFalse(orders.findById(testOrderId()).orElseThrow().isCompleted());
        assertNull(rabbitTemplate.receive("billing.order-completed", 1_000));
    }
}
```

`completeAndFailAfterPublishing` and the queue in the example are application fixtures you build. Tests must use the same externalization and transaction configuration as the application; if the adapter is asynchronous, wait with a bounded timeout or synchronize the test on publication state rather than assuming the message appears instantaneously.

Avoid wrapping the whole test in an auto-rolling-back test transaction when the goal is to verify business transactions and after-commit behavior. A test transaction can shift commit timing and cause results not to reflect the real runtime flow.

## 6. Testing target mapping and broker routing

Adapter tests must verify that the logical target maps to the right destination according to application configuration. With RabbitMQ, verify exchanges, routing keys, bindings, and queues. With Kafka, verify topics, message keys, headers, and partition behavior as needed.

Cases to include:

1. `OrderCompleted` events reach the right configured destination.
2. Other events are not mistakenly routed to `OrderCompleted`'s destination.
3. Queues or subscriptions receive the right messages per binding/routing rules.
4. Message keys or partition keys preserve ordering within the required business scope.
5. Unroutable messages are detected via publisher returns/alternate exchanges if configured.
6. Missing targets or broker publish rejections surface observable errors.

Do not assume the target identifier is always the literal exchange name, routing key, or topic. Mapping rules depend on the integration module and Spring Modulith version. Tests should verify the adapter's actual destination rather than merely inspecting annotation strings.

## 7. Using Testcontainers for broker integration tests

Testcontainers lets you run a real broker within test scope, reducing discrepancies between mocks and production operations. Example with RabbitMQ:

```java
import org.junit.jupiter.api.Test;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
class OrderExternalizationRabbitMqTest {

    @Container
    static final RabbitMQContainer rabbit =
        new RabbitMQContainer("rabbitmq:3.13-management-alpine");

    @DynamicPropertySource
    static void rabbitProperties(DynamicPropertyRegistry properties) {
        properties.add("spring.rabbitmq.host", rabbit::getHost);
        properties.add("spring.rabbitmq.port", rabbit::getAmqpPort);
        properties.add("spring.rabbitmq.username", rabbit::getAdminUsername);
        properties.add("spring.rabbitmq.password", rabbit::getAdminPassword);
    }

    @Autowired CompleteOrder completeOrder;
    @Autowired RabbitTemplate rabbitTemplate;

    @Test
    void externalizesCompletedOrderToTheConfiguredQueue() {
        completeOrder.complete(testOrderId());

        Object message = rabbitTemplate.receiveAndConvert(
            "billing.order-completed", 5_000
        );

        assertNotNull(message);
    }
}
```

This example shows how to start RabbitMQ and supply connection properties to Spring Boot. Tests must declare topology and Spring Modulith AMQP integration configuration matching the application. The `billing.order-completed` queue, use case, and target mapping must exist in the fixture. Depending on the Spring Boot/Testcontainers version, service connections can be used instead of `DynamicPropertySource`.

With Kafka, use a Kafka Testcontainer or compatible broker environment, supply bootstrap servers to the test context, create topics, and run a test consumer. Read messages with a bounded timeout; do not use fixed `Thread.sleep` calls because they slow tests down and do not eliminate race conditions.

## 8. Testing the Event Publication Registry

The registry tracks publications destined for transactional listeners or externalization targets. Tests should verify:

- Publications are recorded when the publisher transaction commits.
- Publications from rolled-back transactions do not exist as committed work to externalize.
- When the adapter sends successfully, the publication transitions to completed per the integration in use.
- When the broker is unavailable or publishing fails, incomplete publications remain discoverable.
- Once dependencies recover, retries/resubmissions can complete the publication.
- One event with multiple listeners has separate publication states per listener/target.

Do not couple tests to internal table or column names of the persistence implementation if public APIs suffice for observation. Querying and resubmitting publications can vary by Spring Modulith version; use the API supported by the project's dependencies.

The registry tracks delivery state; it does not prove external consumers finished business processing. If the broker acknowledges receipt, producer-side publication can complete even while the consumer is still processing. End-to-end tests must verify consumers separately if business requirements demand it.

## 9. Testing transport failures and recovery

Externalization must withstand unavailable brokers, timeouts, disconnects, and routing errors. Simulate controlled failures:

- Broker unavailable when the application attempts to publish.
- Broker receives the message, yet the producer times out before receiving confirmation.
- Exchange/topic or destination does not exist.
- Message matches no binding or has no consumer.
- Serialization fails due to an invalid payload.
- Connection drops mid-send or while the consumer is receiving.
- Broker recovers after an outage and the backlog drains.

After failures, verify publications or messages are retained per configured semantics, retries apply bounded backoff, and permanent errors route to an appropriate investigation channel. Do not assume every error is retryable; payloads violating schemas require fixing contracts or data before resending.

## 10. Testing duplicates and consumer idempotency

Timeouts or lost acknowledgements can cause the same message to be redelivered. Consumers need stable `eventId` values to avoid duplicate side effects. Tests should send the same payload/event ID multiple times and verify the read model or business state changes only once.

If using the inbox pattern, verify unique constraints by consumer and event ID. Writing the inbox record and updating the read model must share the same transaction. Concurrency tests should use a real database or compatible test database to confirm two concurrent workers cannot both claim the event.

If the consumer calls an external API, verify the idempotency key is passed consistently across calls. Simulate a timeout after the target system performed the side effect to confirm the retry does not trigger a second action. Mocks returning errors before the side effect occurs do not cover this critical scenario.

## 11. Testing consumer contracts and schema evolution

Producers and consumers may deploy independently at different times. Contract tests should verify:

- Consumers can read payloads emitted by the current producer.
- Newer consumers can read older schema fixtures during the compatibility window.
- Newer producers do not drop or reinterpret fields old consumers still need.
- New event types or discriminators are handled according to an explicit policy.
- Unknown subtypes or malformed payloads are routed to an investigable error path.
- Timestamps, UUIDs, enums, currencies, and null values are interpreted consistently.

Keep representative JSON fixtures or schemas in both producer and consumer tests. When introducing a breaking contract change, publish a new version and deploy capable consumers before producers begin emitting the new version.

## 12. Testing security and access permissions

Broker integration tests should verify that producers publish only to authorized destinations and consumers subscribe only to necessary destinations. If environments use TLS or authentication mechanisms, verify connection settings in appropriate test environments; never commit credentials into logs or fixtures.

Payload tests should confirm no secrets, tokens, or out-of-contract personal data are included. If events contain encrypted or tokenized sensitive data, verify authorized consumers can decrypt using the right permissions and key versions. Never use real production data in test fixtures.

## 13. Testing metrics, logs, and traces

When externalization fails, operators must distinguish errors in the producer, adapter, broker, or consumer. Verify that metrics and logs contain appropriate details:

- Event type, event ID, and target/destination.
- Publication attempts, success/failure outcomes, and age of incomplete publications.
- Publisher confirms/returns or broker connection errors.
- Consumer lag, queue depth, redelivery, and dead-letter counts if applicable.
- Correlation ID and trace context propagated via headers per configuration.
- No sensitive payloads or secrets in logs.

Do not use event IDs as metric tags due to high cardinality. Event IDs belong in controlled logs or traces; metrics should use bounded-cardinality tags such as event type, listener, destination, and outcome.

## 14. Avoiding flaky and time-dependent tests

Externalization is typically asynchronous, so tests flake easily if they assume messages appear immediately after publishing. Key principles:

- Use polling or Awaitility with bounded timeouts to wait for final conditions.
- Do not use fixed `Thread.sleep` calls to guess when consumers finish.
- Use dedicated queues/topics and event IDs per test to avoid leftover messages from earlier tests.
- Clear or drain test messages safely before/after each test; never purge a destination shared with parallel tests.
- Use real transaction boundaries; avoid auto-rolling-back test transactions that mask after-commit behavior.
- Set timeouts long enough for broker containers to start yet short enough not to hide bugs.
- Do not depend on test execution order or shared singleton state.

When testing ordering, emit events with deterministic sequences and assert ordering within the scope the broker actually guarantees, such as within a single Kafka partition. Do not assert global ordering when the topology provides no such guarantee.

## 15. Recommended test matrix

A concise matrix helps teams cover critical paths and failures:

| Scenario | Components to observe | Expected outcome |
|---|---|---|
| Event emitted and transaction commits | Aggregate, registry, broker | One publication recorded and message reaches right destination |
| Transaction rolls back | Database, registry, broker | No message for uncommitted changes |
| Wrong target mapping | Adapter, broker returns/routing | Error is surfaced; message does not vanish silently |
| Broker unavailable | Adapter, registry | Incomplete publication retained for recovery |
| Broker recovers | Registry, broker, consumer | Retry/resubmission completes and backlog drains |
| Consumer receives duplicate | Inbox, read model | Side effect applied only once |
| Incompatible schema | Serializer, consumer, DLQ | Error classified and investigable |
| Slow consumer | Queue depth/lag, metrics | Backlog observed and bounded per policy |
| Invalid access permissions | Broker authentication/ACL | Publish/subscribe explicitly rejected |
| Traces and logs | Producer, adapter, consumer | Event traceable across hops without leaking sensitive payloads |

Not every commit needs to run the entire matrix against every broker. Run fast unit tests frequently and execute broker integration/contract tests in appropriate pipelines. Keep transaction, routing, and retry tests in the core suite protecting critical contracts.

## 16. Key takeaways

- Testing externalization must cover event contracts, transactions, adapters, broker routing, and consumers.
- Unit tests verify local logic; real brokers or Testcontainers are required to test transport semantics.
- Verify events are sent only after commit and suppressed on transaction rollback.
- Verify target mapping, serialization, schema compatibility, and routing to the right destination.
- The Event Publication Registry tracks incomplete publications; test both transport failures and resubmission.
- Consumers must be idempotent because broker redeliveries or retries can deliver the same message multiple times.
- Use bounded timeouts/polling, isolated fixtures, and real transaction boundaries to avoid flaky tests.
- Test logs, metrics, traces, and security so incidents can be investigated safely.

By testing from the event contract all the way to the broker and consumer—covering commit, rollback, transport failures, and duplicate deliveries—teams can verify that externalization behaves properly under both normal operation and recovery. Combining integration tests with the Event Publication Registry, schema contracts, and consumer idempotency makes communication across Spring Modulith modules significantly more reliable.
