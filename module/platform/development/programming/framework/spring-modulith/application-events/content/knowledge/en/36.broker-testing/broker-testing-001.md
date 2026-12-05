# Real Brokers and Fake Brokers

## Objectives

When a Spring Modulith application event is externalized to Kafka or RabbitMQ, the application needs to do more than just test internal listeners. It also needs to verify how messages are serialized, routed, delivered, acknowledged, and retried through the broker. A test using mocks can run very fast, but it does not prove that the actual broker understands the application's configuration. Conversely, using a real broker for every unit test makes the suite slow and hard to diagnose.

**Real brokers and fake brokers** are two testing options at different levels. Fake brokers (mocks/fakes or substitute adapters) help test application logic quickly and in isolation. Real brokers, typically running in containers using Testcontainers, help test integration with the protocol, configuration, and behavior of the broker product.

After this lesson, you will be able to:

- Distinguish between mocks, fakes, embedded brokers, and real brokers running in containers.
- Choose the appropriate broker type for unit, integration, contract, and end-to-end test goals.
- Test Spring Modulith externalization with Kafka/RabbitMQ.
- Verify routing, serialization, acknowledgement, retry, ordering, and dead-letter handling.
- Manage container lifecycle, test data, and test suite stability.
- Build a testing strategy that balances speed, reliability, and operational cost.

## 1. Why do we need multiple types of broker tests?

An event may pass through many layers before a consumer processes it:

1. The business module publishes an application event.
2. Spring Modulith records the publication to the managed listener/externalization.
3. The integration adapter converts the event into a message, selecting the topic/queue, key, and headers.
4. The serializer turns the payload into bytes.
5. The producer sends the message to the broker.
6. The broker stores and routes the message.
7. The consumer receives the message, deserializes it, and calls the application API.
8. The consumer acknowledges the message or commits the offset according to the broker's semantics.

Mocking a `KafkaTemplate` or `RabbitTemplate` can only verify that the application called the method with the expected arguments. It does not prove that the topic exists, the binding is correct, the serializer is compatible, the broker accepts credentials, or acknowledgement works as expected.

On the other hand, if the goal is merely to test a routing key selection policy, starting a real broker is too expensive. Tests should use the right level of infrastructure for the question being answered.

## 2. Distinguishing mocks, fakes, embedded brokers, and real brokers

The terms are often used interchangeably, but their levels of simulation differ:

| Type | How it works | Strengths | Limitations |
| --- | --- | --- | --- |
| Mock | Replaces the dependency with an object that stubs calls and return values. | Fast; verifies interactions and error branches. | Does not execute the broker's protocol or semantics. |
| Fake broker/adapter | Simple in-memory implementation, such as an internal queue or `InMemoryEventTransport`. | Can test send/receive flows and consumer logic without infrastructure. | Only simulates programmed semantics; easily diverges from a real broker. |
| Embedded broker | A broker or broker component running inside the test process. | Can test part of the protocol and integration without a separate container. | Version/configuration may differ from production; not a real broker in all respects. |
| Real broker via Testcontainers | Runs the actual Kafka/RabbitMQ image in a container. | Tests protocol, routing, serialization, ack, consumer groups, and production-like configuration. | Slower; requires Docker/container runtime and lifecycle management. |
| Shared external test broker | Connects to a deployed test cluster. | Tests deployed infrastructure and real configuration. | Prone to network dependencies, shared data, access permissions, and environment state issues. |

### A mock is not a full fake broker

Example of a mocked producer:

```java
@Test
void publishesOrderEventToExpectedTopic() {
    OrderEventPublisher publisher = new OrderEventPublisher(kafkaTemplate);

    publisher.publish(orderPlaced);

    verify(kafkaTemplate).send(
            eq("orders.events"),
            eq(orderPlaced.orderId().toString()),
            any(OrderPlacedIntegrationEvent.class));
}
```

This test verifies that the application calls `send` with the expected topic and key. It does not verify that the broker received the message or that a consumer can read the payload.

A fake broker can store messages in an in-memory queue and let consumers retrieve them. Fakes are useful for testing orchestration, but you must clearly document the simulated semantics: FIFO, redelivery, visibility timeout, ack, partitions, or DLQ. If a fake does not simulate a behavior, tests cannot prove that behavior.

### Embedded broker

For Kafka, Spring Kafka provides `EmbeddedKafkaBroker` support for certain types of integration tests. It is an embedded broker for testing, convenient when you do not want to use containers. However, the embedded broker's configuration and version may differ from a production cluster; embedded test results should not be treated as complete proof for networking, TLS, authentication, broker distribution, or deployment topology.

RabbitMQ does not have a widely used embedded equivalent in Spring AMQP. Typically, mocks/fakes are used for unit tests and a RabbitMQ container is used for integration tests that need a real broker.

## 3. Choosing a strategy by test level

An effective test suite usually has multiple layers:

| Test level | Suitable broker | What needs to be proven |
| --- | --- | --- |
| Unit test | Mock or fake | Mapping, routing decisions, retry policies, error handling, and application logic. |
| Module test | Mock/fake at the outer boundary | Module behavior and internal application events in Spring Modulith. |
| Adapter integration test | Embedded broker or Testcontainers | Spring configuration, serializer/deserializer, topic/queue, bindings, and consumers. |
| Contract test | Schema/contract fixture; optionally combined with a real broker | Producer and consumer understand the same event contract and version. |
| End-to-end test | Real broker in a test environment or container | Complete externalization and consumer flow, including configured ack/retry. |
| Deployment/smoke test | Deployed test cluster | TLS, authentication, ACLs, network policy, topology, and operational configuration. |

There is no need to run every error scenario on a real broker. Use fast tests to cover policy branches and reserve real brokers for behaviors that depend on the broker implementation.

### Selection rules

- If you need to verify "does the application choose the right topic/key?", a mock/fake is usually sufficient.
- If you need to verify "does the Spring Kafka/Rabbit listener deserialize and bind properly?", use an embedded broker or Testcontainers.
- If you need to verify "how do ack, redelivery, consumer groups, partitions, or DLQ behave?", prefer a real broker.
- If you need to verify "do production-like TLS, SASL, certificates, and ACLs work?", you need a correspondingly configured broker environment; a default broker container may not be enough.
- If you need to test Spring Modulith internal architecture and business logic, use module tests and only replace adapters at the external boundary.

## 4. Separating the broker adapter from the business module

Business modules should not depend directly on `KafkaTemplate`, `RabbitTemplate`, `ConsumerRecord`, or broker-specific APIs. Place the transport in the adapter/integration layer and convert events into application commands or integration contracts.

Example of an application-defined publish port:

```java
public interface EventTransport {
    void send(OutboundEvent event);
}

public record OutboundEvent(
        String destination,
        String key,
        String eventType,
        Object payload) {}
```

The production adapter can use Kafka:

```java
@Component
class KafkaEventTransport implements EventTransport {

    private final KafkaTemplate<String, Object> kafka;

    KafkaEventTransport(KafkaTemplate<String, Object> kafka) {
        this.kafka = kafka;
    }

    @Override
    public void send(OutboundEvent event) {
        kafka.send(event.destination(), event.key(), event.payload());
    }
}
```

Tests can use a fake:

```java
final class InMemoryEventTransport implements EventTransport {

    private final Queue<OutboundEvent> messages = new ConcurrentLinkedQueue<>();

    @Override
    public void send(OutboundEvent event) {
        messages.add(event);
    }

    List<OutboundEvent> messages() {
        return List.copyOf(messages);
    }
}
```

This fake only stores messages in memory; it does not simulate persistence, partitions, redelivery, or acknowledgement. That is intentional: use it for unit/module tests, not to replace broker integration tests.

With Spring Modulith, internal events should still be published using `ApplicationEventPublisher`. Externalization/adapter configuration is responsible for sending events meant for integration out to the broker. Modules should not know whether a test is using real Kafka or a fake transport.

## 5. Testing with real Kafka using Testcontainers

Testcontainers starts Kafka in a container before tests and stops it after the suite completes. Tests use the dynamic bootstrap server provided by the container, enabling Spring producer/consumer tests against a real broker.

### Declaring test dependencies

With Maven, the project typically needs Testcontainers core and the Kafka module matching the version in use, along with Spring Kafka test support if needed. Examples of common artifacts:

```xml
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>kafka</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.kafka</groupId>
    <artifactId>spring-kafka-test</artifactId>
    <scope>test</scope>
</dependency>
```

Versions should be managed consistently via the project's BOM/dependency management. Package/class names and compatible Kafka images depend on the Testcontainers version; choose the current API for the version locked in the build.

### Starting the container

Illustrative example with Testcontainers' `KafkaContainer` API:

```java
@Testcontainers
@SpringBootTest
class KafkaEventIntegrationTests {

    @Container
    static final KafkaContainer kafka = new KafkaContainer(
            DockerImageName.parse("confluentinc/cp-kafka:7.6.1"));

    @DynamicPropertySource
    static void kafkaProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.kafka.bootstrap-servers", kafka::getBootstrapServers);
    }

    @Autowired
    KafkaTemplate<String, Object> kafkaTemplate;

    @Test
    void sendsMessageToRealKafkaBroker() {
        kafkaTemplate.send("orders.events", "order-100", eventPayload);
        // Consumer/test probe confirms the record was received by the broker and is readable.
    }
}
```

This is a skeleton; the Kafka container class/package constructor varies across Testcontainers release lines. Use a library-supported image and a version compatible with the Kafka client. Tests should explicitly create topics or configure auto-topic creation rather than relying on arbitrary defaults on a developer's machine.

`@DynamicPropertySource` registers the bootstrap servers after the container starts. If using Spring context caching, ensure the container has a stable lifecycle for the entire duration the context uses that property. Do not stop the container before the Spring context's listeners/executors finish.

### Testing producer and consumer

A valuable integration test should send a message through a real producer and read it through a real consumer, rather than just verifying the `send` method:

```java
@Test
void publishesAndConsumesOrderEvent() {
    kafkaTemplate.send("orders.events", "order-100", eventPayload);

    ConsumerRecord<String, OrderPlacedIntegrationEvent> record =
            testConsumer.receive(Duration.ofSeconds(10));

    assertThat(record.key()).isEqualTo("order-100");
    assertThat(record.value().orderId()).isEqualTo(orderId);
}
```

`testConsumer` here is a test consumer configured with the appropriate deserializer. You should subscribe before sending messages, use a dedicated test consumer group/topic, and commit/close the consumer properly. Do not share a fixed group ID across parallel tests because records could be split across different tests.

### Embedded Kafka or Testcontainers?

`EmbeddedKafkaBroker` can fit Spring Kafka tests that need to run fast and check basic bindings. Testcontainers is better suited when you need a specific broker image, production-like configuration, protocol/network verification, or a shared way to spin up infrastructure across multiple broker types. The two approaches complement each other; choose based on the behavior you need to prove.

## 6. Testing with real RabbitMQ using Testcontainers

A RabbitMQ container lets you test exchanges, queues, bindings, routing keys, acknowledgements, and redelivery against a real broker.

### Starting the RabbitMQ container

Example with `RabbitMQContainer`:

```java
@Testcontainers
@SpringBootTest
class RabbitEventIntegrationTests {

    @Container
    static final RabbitMQContainer rabbit = new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:3.13-management"));

    @DynamicPropertySource
    static void rabbitProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", rabbit::getHost);
        registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
        registry.add("spring.rabbitmq.username", rabbit::getAdminUsername);
        registry.add("spring.rabbitmq.password", rabbit::getAdminPassword);
    }
}
```

The Testcontainers RabbitMQ artifact and `RabbitMQContainer` API must match the chosen version. If production uses plugins, specific exchange types, quorum queues, TLS, or custom policies, configure the container/test broker accordingly; the default image does not automatically reflect the entire production topology.

### Testing routing and acknowledgement

Tests should explicitly declare exchanges, queues, and bindings. Then publish a message via `RabbitTemplate` and verify it reaches the right queue. To test ack/requeue, you can configure a test listener to fail intentionally on the first attempt and succeed on a subsequent delivery; verify the processing count and final state.

Do not just check queue depth immediately after publishing because the message may not have been routed yet or a consumer may already have consumed it. Use a consumer probe/latch and verify the final processing outcome.

## 7. Testing Spring Modulith externalization

`@ApplicationModuleTest` is suitable for testing internal modules and event listeners in Spring Modulith. Broker integration tests need to verify externalization through the transport.

An end-to-end test flow can look like this:

1. Invoke an application service in the source module.
2. The transaction commits and the event is published.
3. Spring Modulith records the publication according to the Event Publication Registry configuration.
4. The externalization adapter serializes the event and sends it to Kafka/RabbitMQ.
5. A test consumer receives the message from the real broker.
6. Verify event type, payload, key, headers, and correlation metadata.
7. If there is an application consumer, verify that the consumer processes the message and commits its side effects.

A test example can trigger the use case instead of calling `KafkaTemplate` directly:

```java
@SpringBootTest
class OrderExternalizationTests {

    @Autowired
    OrderApplicationService orders;

    @Autowired
    TestKafkaConsumer probe;

    @Test
    void externalizesOrderPlacedAfterCommit() {
        orders.place(validCommand);

        ConsumerRecord<String, OrderPlacedIntegrationEvent> record =
                probe.awaitRecord(Duration.ofSeconds(10));

        assertThat(record.value().orderId()).isNotNull();
    }
}
```

`TestKafkaConsumer` is a test helper, not a Spring Modulith API. The test must wait for transaction commit and publication/externalization to complete; if the listener or publisher is asynchronous, use timeouts and a synchronized probe. Do not use `Thread.sleep()`.

### Event Publication Registry is not a broker

The Event Publication Registry tracks publications to listeners and their completion status within Spring Modulith. The broker handles message transport/storage according to Kafka or RabbitMQ semantics. The two components have distinct responsibilities:

| Component | What to test |
| --- | --- |
| Event Publication Registry | Publication is recorded, completed, or remains incomplete accurately according to listeners/externalization. |
| Broker | Message is published, routed, stored, redelivered, and acknowledged properly. |
| Consumer | Deserialization, idempotency, and business side effects are correct. |

A passing broker test does not by itself prove that the registry recovers properly after a crash. A passing registry test also does not prove that the broker received the message. For high-reliability requirements, test crash windows and duplicates at each boundary.

## 8. Behaviors to test on a real broker

Not every behavior requires a real broker, but broker-dependent semantics should have integration tests:

| Behavior | Why is a real broker needed? | What to verify |
| --- | --- | --- |
| Topic/queue and routing | Broker configuration decides where messages go. | Messages reach the right destination and do not leak into other queues. |
| Serialization/deserialization | Serializer/deserializer must be compatible at the wire format level. | Consumers can read payloads and metadata. |
| Kafka key/partition | Partitioner and topic metadata determine distribution. | Keys for the same aggregate are routed according to the chosen strategy. |
| Consumer group/rebalance | These are Kafka group coordinator semantics. | Partition assignment, restarts, and reprocessing do not lose messages. |
| RabbitMQ ack/requeue | The broker manages delivery state and redelivery. | Nack/requeue, manual ack, and redelivery match policy. |
| Retry/DLQ | Bindings, retry topics/queues, and dead-letter policies are enforced by the broker. | Messages route properly and preserve required metadata. |
| Persistence/durability | Queue/topic, replication, and broker config affect durability. | Messages persist as configured when consumers pause or the broker restarts. |
| TLS/authentication/ACL | Connection configuration and permissions depend on the broker. | Valid connections succeed; invalid identities/permissions are rejected. |
| Ordering | Partitions/queues and concurrency affect ordering. | Ordering within guaranteed scopes and how consumers process concurrently. |

A single-node default Testcontainer does not reflect multi-node clusters, replication, failover, or production network partitions. Those behaviors require an appropriately matched test topology environment or specialized tests.

## 9. Testing failures and resilience

Broker integration tests should cover both success and failure paths:

- Broker unavailable when the application starts.
- Broker stops or loses connection after the application is already running.
- Producer times out or receives a publish error.
- Consumer crashes after receiving a message but before acknowledgement.
- Consumer finishes the database transaction but ack fails, leading to redelivery.
- Message has an invalid schema or fails to deserialize.
- Queue/topic or binding does not exist.
- Retries exhaust the budget and the message moves to a DLQ/quarantine.
- Consumer restarts/rebalances while messages are still in flight.

The goal is not to test every failure in one long test. Split them into small tests, isolate the cause, and set clear timeouts. Use real broker tests for transport behavior; use fakes or unit tests for policy branches where deterministic failures are easy to create.

### Idempotency and duplicates

Kafka/RabbitMQ and applications may deliver messages with at-least-once semantics depending on configuration. If a consumer commits a side effect and crashes before ack/offset commit, the message may be redelivered. Tests must prove that the same `messageId` does not produce a second side effect.

A common pattern is recording an inbox/idempotency entry in the same transaction as the business change. For side effects on external systems, use an idempotency key supported by the target system or an outbox/saga. Do not claim end-to-end exactly-once solely because the broker has transactions or producer idempotence.

### Retry and dead-letter

Test retries using recoverable errors, for example a listener failing once and then succeeding. Test DLQ using non-retryable errors or exhausted retry budgets. Verify that the original payload, message ID, error metadata, and correlation ID remain traceable.

Do not let retry tests depend on long wait times. You can configure a short test-specific backoff while still keeping the real retry/ack mechanism being tested. Avoid using production retry delays in the test suite.

## 10. Test data, isolation, and container lifecycle

Broker tests may run in parallel and share a container. If topics, queues, or consumer groups use fixed names, tests may accidentally read each other's messages.

Principles:

- Use a dedicated topic/queue or routing key per test class/test run when needed.
- Use a dedicated consumer group ID to avoid records being split across other tests.
- Subscribe consumers before publishing to avoid missing records under certain configurations.
- Drain/cleanup queues and close consumers/channels after tests.
- Do not use static mutable probes shared across parallel tests.
- Generate unique event IDs and business keys per test.
- Wait for listeners/consumers to finish before closing the context/container.
- Keep containers long-lived using static containers or shared lifecycles aligned with Spring context caching.

### Container reuse

You can reuse containers across multiple tests to reduce startup time, but you must control data and topology. Reuse must not cause tests to depend on leftover messages from previous runs. If reuse is enabled in developer environments, CI should still ensure each test run creates its own namespace/topic/queue or cleans up thoroughly.

### Docker and CI environments

Testcontainers requires a compatible container runtime and daemon access permissions. CI must configure the Docker socket/remote daemon and appropriate resource limits. If the CI environment lacks Docker, you can run unit/module tests with fakes and separate the broker integration suite into a job with a container runtime. Never treat skipping all broker tests as equivalent to passing tests.

## 11. Security and production-like configuration

Default broker containers typically use simple configurations for fast testing. If production requires TLS, mTLS, SASL, ACLs, or dedicated credentials, you need a test profile/container config to verify these layers.

- Use simulated test secrets; never put production credentials into tests.
- Test that clients verify certificates/hostnames when TLS is enabled.
- Test that identities without publish/consume permissions are rejected.
- Configure topic/queue permissions per service account.
- Do not log sensitive payloads or credentials in test failures.
- Keep image versions explicit for stable and reproducible results.

Do not use `latest` images for suites that need reproducibility. Pin broker versions and document differences from production. Update images intentionally to catch behavior changes rather than letting tests drift randomly over time.

## 12. Common testing pitfalls

| Pitfall | Consequence | How to handle |
| --- | --- | --- |
| Using mocks and concluding broker integration works | Does not verify protocol, routing, or ack. | Add integration tests with a real broker for broker-dependent semantics. |
| Using a real broker for every unit test | Slow suite and hard to pinpoint logic errors. | Use mocks/fakes for policies and pure logic. |
| Fake simulates FIFO while production has concurrency | Tests miss ordering issues. | Test ordering on a real broker/consumer as required. |
| Shared topic/queue across tests | Tests read each other's messages. | Dedicated namespaces and explicit cleanup. |
| Consumer subscribes after publishing | Tests may miss records depending on config. | Subscribe and confirm assignment before sending. |
| Only verifying `send()` | Unknown whether the broker received it or a consumer can read it. | Publish and then consume through a real broker. |
| Not testing redelivery | Side effects may duplicate when ack fails. | Failure injection and inbox/idempotency. |
| Using `latest` image | Tests vary across runs. | Pin image versions. |
| Container stops before Spring context | Listeners are still running while the broker is closed. | Manage container/context lifecycle in the proper order. |
| Treating a single-node Testcontainer as a production cluster | Misses replication/failover/topology issues. | Use specialized topology tests for those requirements. |

## 13. Practical workflow

When building tests for Spring Modulith broker integration:

1. Identify the test question and choose a mock, fake, embedded broker, or real broker.
2. Keep unit/module tests focused on business logic, mappings, and policies.
3. Create dedicated adapters for Kafka/RabbitMQ so modules do not depend on transport APIs.
4. Use Testcontainers or an embedded broker for integration tests that need to verify broker behavior.
5. Configure topics/queues, bindings, serializers, consumer groups, and bootstrap endpoints explicitly.
6. Trigger use cases/module events when testing Spring Modulith externalization, rather than only calling the producer adapter.
7. Verify publish/consume, routing, keys, headers, ack, retry, ordering, and DLQ according to the semantics that must be guaranteed.
8. Test duplicates, crash windows, and consumer idempotency.
9. Isolate topic/queue/group IDs, manage container lifecycle, and clean up test data.
10. Separate Docker-dependent suites from fast unit/module tests and track clearly which suites ran.

Fake brokers enable fast, controlled testing of logic; real brokers uncover differences in protocol, routing, acknowledgement, and infrastructure configuration. Combining both test types properly allows a Spring Modulith application to retain the fast feedback loop of unit/module tests while still having reliable proof for application event flows going through Kafka or RabbitMQ.
