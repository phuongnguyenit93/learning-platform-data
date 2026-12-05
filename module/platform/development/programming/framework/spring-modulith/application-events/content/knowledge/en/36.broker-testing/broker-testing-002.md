# Testcontainers for Brokers

Testing application events with mocks can verify that the publishing module calls the publisher or that the adapter sends the expected object. However, mocks do not run a real broker, so they do not prove that messages are serialized properly, exchanges/topics route correctly, consumers receive messages, acknowledgements work, or retry/dead-letter configurations are applied.

**Testcontainers** lets you start real dependencies inside dedicated containers for tests. With Spring Modulith, you can use Kafka or RabbitMQ containers to test the path from the event adapter to the broker and consumer. This approach produces evidence closer to the operational environment while giving tests an independent topology and data that can be automatically initialized and cleaned up.

## 1. When do you need Testcontainers?

Choose the test layer based on the behavior you need to prove:

| Test type | What it can verify | What it cannot prove |
|---|---|---|
| Unit test with mocks | Event mapping, adapter invocation, code branch handling | Broker receives, routes, or stores the message |
| Spring module test | Internal events, listeners, and module boundaries | Real Kafka/RabbitMQ protocol and topology |
| Test with embedded broker | Partial broker behavior in the test process | Production-like broker/container environment across all configurations |
| Testcontainers | Real broker, serializer, routing, consumer, ack, and topology | Full production cluster reliability or all real network failures |
| End-to-end on integration environment | Interaction across multiple services and production-like infrastructure | Every possible failure scenario that can happen in production |

Testcontainers is appropriate when a test needs to verify:

- The producer connects and publishes to the broker.
- Topics, exchanges, queues, bindings, and routing keys are configured properly.
- Keys, headers, content types, and payloads are serialized properly.
- Consumers receive and deserialize messages.
- Consumer groups, partitions, or queue subscriptions work as expected.
- Publisher confirms/returns, acknowledgements, redelivery, retries, and dead-letter handling are configured properly.
- The application starts up with a dynamic broker endpoint provided by the container.

There is no need to start a broker for every unit test. Use containers in tests that need to prove broker semantics or wiring between Spring and the broker. Pure mapping checks should still run fast at the unit level.

## 2. How does Testcontainers work?

Testcontainers uses Docker to create containers during the test lifecycle. Tests typically start the container, wait until the service is ready, supply the dynamic host/port to Spring Boot, run assertions, and then stop and remove the container.

```mermaid
flowchart TD
    A[JUnit starts test class] --> B[Testcontainers starts broker]
    B --> C[Wait strategy confirms broker readiness]
    C --> D[DynamicPropertySource registers endpoint]
    D --> E[Spring ApplicationContext connects to broker]
    E --> F[Test publishes/consumes]
    F --> G[Assertions and cleanup]
    G --> H[Container is stopped]
```

Endpoints are usually allocated dynamically. Do not hardcode `localhost:9092` or `localhost:5672` in tests because Docker may map different ports on each run. Obtain the address from the container and feed it into the Spring Environment before the application context creates connection factories.

## 3. Preparing test dependencies

Commonly needed dependencies:

| Component | Purpose |
|---|---|
| Testcontainers JUnit Jupiter | Integrates container lifecycle with JUnit 5 |
| Testcontainers Kafka module | Starts a Kafka container |
| Testcontainers RabbitMQ module | Starts a RabbitMQ container |
| Spring Kafka or Spring AMQP | Application producer, consumer, and listeners |
| Awaitility | Waits for asynchronous results with a timeout |
| AssertJ/JUnit | Assertions and test organization |

Example Maven dependencies for test scope (keep Testcontainers versions aligned via the project's BOM or dependency management):

```xml
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>kafka</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>rabbitmq</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.awaitility</groupId>
    <artifactId>awaitility</artifactId>
    <scope>test</scope>
</dependency>
```

If a module only tests Kafka or only tests RabbitMQ, add only the corresponding container module. Artifact names, package classes, and container APIs depend on the Testcontainers version; use the single version line managed in the build. Do not arbitrarily mix Testcontainers 1.x and 2.x.

The machine running tests must have an available Docker daemon. In CI, the runner must have permission to access the Docker socket or a compatible container runtime environment. Testcontainers does not install Docker by itself and cannot run if the CI environment does not grant permission to create containers.

## 4. Starting a Kafka container

The example below uses a Kafka container from Testcontainers and `@DynamicPropertySource` to inject bootstrap servers into Spring Boot:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.KafkaContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
class KafkaBrokerIntegrationTest {

    @Container
    static final KafkaContainer kafka = new KafkaContainer(
        DockerImageName.parse("confluentinc/cp-kafka:7.6.1")
    );

    @DynamicPropertySource
    static void kafkaProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.kafka.bootstrap-servers", kafka::getBootstrapServers);
    }

    @Test
    void applicationContextConnectsToKafka() {
        // Perform assertions via KafkaTemplate or the application's consumer.
    }
}
```

This example illustrates the KafkaContainer API from the Testcontainers 1.x line. In newer versions, the package or container class may move to a dedicated Kafka module and a different Kafka image; use the class matching the dependency locked in your project. The key is obtaining the bootstrap address from the container rather than guessing the port.

A static `@Container` is shared within a test class and stopped when the class finishes. If you use an instance container field, the JUnit extension may start/stop the container for each test method, making tests slower while increasing isolation. Choose the lifecycle based on test needs and broker startup cost.

## 5. Configuring Spring Boot with dynamic endpoints

`@DynamicPropertySource` registers properties before Spring creates beans that need to connect to the broker. For Kafka, the property is typically `spring.kafka.bootstrap-servers`. Do not declare a container address with a fixed port in `application-test.yml`.

Example when you also need to configure a consumer group and serializer:

```java
@DynamicPropertySource
static void kafkaProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.kafka.bootstrap-servers", kafka::getBootstrapServers);
    registry.add("spring.kafka.consumer.auto-offset-reset", () -> "earliest");
    registry.add("spring.kafka.consumer.group-id", () -> "broker-it-group");
}
```

Properties added in the example must match the application configuration. A shared consumer group can cause tests to interfere with one another; in parallel tests, create a dedicated group/topic or separate namespace for each test.

Spring Boot may support service connections for certain containers and corresponding versions. `@DynamicPropertySource` is an explicit choice that makes mapped properties easy to see and is useful when a container module does not yet have matching service connection support.

## 6. Creating topics and testing a Kafka producer

Do not rely on auto topic creation if a test needs to verify a specific topology. You can declare `NewTopic` via Spring Kafka or create topics using AdminClient during setup.

Example topic configuration:

```java
@TestConfiguration
class KafkaTestTopology {

    @Bean
    NewTopic ordersTopic() {
        return TopicBuilder.name("orders.events.it")
            .partitions(1)
            .replicas(1)
            .build();
    }
}
```

With a single test broker, the replication factor usually must be 1. Configuring replication higher than the number of brokers will prevent the topic from being created as intended. Testing a multi-broker production topology requires a separate environment with enough brokers.

Producer tests should verify that the message actually reaches the broker, not just check that `KafkaTemplate.send()` was called:

```java
@SpringBootTest
@Testcontainers
class OrderKafkaPublisherTest {

    @Container
    static final KafkaContainer kafka = new KafkaContainer(
        DockerImageName.parse("confluentinc/cp-kafka:7.6.1")
    );

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.kafka.bootstrap-servers", kafka::getBootstrapServers);
    }

    @Autowired
    KafkaTemplate<String, OrderPlaced> kafkaTemplate;

    @Test
    void publishesOrderEvent() throws Exception {
        var event = TestEvents.orderPlaced();

        kafkaTemplate.send("orders.events.it", event.orderId().toString(), event)
            .get(10, TimeUnit.SECONDS);

        // A consumer test or AdminClient checks that the record was actually written.
    }
}
```

This is a condensed example. If a test needs to verify the serializer and payload, consume the record from the topic using a consumer configured like the real consumer and assert key, value, headers, and metadata. Waiting for the future to complete only checks the producer result under the acknowledgement configuration; it does not prove that a consumer processed the message.

## 7. Testing Kafka consumers and asynchronous listeners

Consumers typically run on separate threads. Tests need to wait for messages to be processed using a condition with a timeout, not a fixed `Thread.sleep()`.

One approach is using a `BlockingQueue` as a probe in tests:

```java
@Component
class OrderEventProbe {

    private final BlockingQueue<OrderPlaced> received = new LinkedBlockingQueue<>();

    @KafkaListener(
        topics = "orders.events.it",
        groupId = "orders-events-it"
    )
    void receive(OrderPlaced event) {
        received.add(event);
    }

    OrderPlaced awaitEvent(Duration timeout) throws InterruptedException {
        return received.poll(timeout.toMillis(), TimeUnit.MILLISECONDS);
    }
}
```

In the test, publish the event, retrieve the result from the probe, and assert:

```java
var received = probe.awaitEvent(Duration.ofSeconds(10));

assertThat(received).isNotNull();
assertThat(received.eventId()).isEqualTo(event.eventId());
assertThat(received.orderId()).isEqualTo(event.orderId());
```

A probe is a test component, not a business listener. If testing multiple messages or running in parallel, drain the probe queue or create a dedicated probe/topic/group per test so you do not pick up stale messages.

## 8. Verifying Kafka key, partition, and headers

Kafka broker integration tests can verify:

- The serialized key matches the expected value.
- The record is written to a valid topic and partition.
- Event ID, correlation ID, event type, and schema version are present in headers if required by the contract.
- Consumers can read the payload using the real serializer/deserializer.
- Events for the same aggregate have a stable key so the partitioner routes according to convention.

If you need to inspect broker metadata, use `ConsumerRecord` or `RecordMetadata` to assert topic, partition, offset, key, value, and headers. Do not assume global ordering across multiple partitions; tests should only assert ordering within the designed partition scope.

For ordering tests, create a topic with an appropriate partition count, send multiple events with the same key, and consume per partition. If a test uses a single-partition topic, the result does not prove production load distribution or hot-partition behavior.

## 9. Starting a RabbitMQ container

The RabbitMQ Testcontainers module provides `RabbitMQContainer`. Example:

```java
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
class RabbitBrokerIntegrationTest {

    @Container
    static final RabbitMQContainer rabbit = new RabbitMQContainer(
        DockerImageName.parse("rabbitmq:3.13-management-alpine")
    ).withEnv("RABBITMQ_DEFAULT_USER", "test")
     .withEnv("RABBITMQ_DEFAULT_PASS", "test");

    @DynamicPropertySource
    static void rabbitProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", rabbit::getHost);
        registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
        registry.add("spring.rabbitmq.username", () -> "test");
        registry.add("spring.rabbitmq.password", () -> "test");
    }
}
```

The image tag should be pinned to the broker version supported by the application. Newer RabbitMQ images may change the Erlang version or default configuration; use an image verified to be compatible with the project's Spring AMQP dependency. The container exposes dynamic port mapping via `getAmqpPort()`.

`RABBITMQ_DEFAULT_USER` and `RABBITMQ_DEFAULT_PASS` are test credentials only. Never reuse production credentials. If a test requires plugins or custom broker configuration, use a prepared test image or mount configuration through a controlled mechanism.

## 10. Declaring exchanges, queues, and bindings

RabbitMQ routing depends on topology. A test that merely sends a message and sees no exception does not prove the message reached the right queue. Declare exchanges, queues, and bindings like the application configuration or create the topology explicitly in the test.

```java
@TestConfiguration
class RabbitTestTopology {

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange("orders.exchange.it", true, false);
    }

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable("orders.queue.it").build();
    }

    @Bean
    Binding ordersBinding(
        Queue ordersQueue,
        DirectExchange ordersExchange
    ) {
        return BindingBuilder.bind(ordersQueue)
            .to(ordersExchange)
            .with("order.placed");
    }
}
```

Spring AMQP's `RabbitAdmin` can automatically declare `Queue`, `Exchange`, and `Binding` beans when a connection is established, depending on configuration. If a test uses topology created manually via the management API, ensure proper cleanup and test-specific names.

Do not redeclare the same queue with different arguments in the same broker. RabbitMQ may return `PRECONDITION_FAILED` when a queue already exists but durable, exclusive, auto-delete, or arguments do not match.

## 11. Testing RabbitTemplate and consumers

Producer tests can send messages via `RabbitTemplate`:

```java
@Autowired
RabbitTemplate rabbitTemplate;

@Test
void routesOrderEventToBoundQueue() {
    var event = TestEvents.orderPlaced();

    rabbitTemplate.convertAndSend(
        "orders.exchange.it",
        "order.placed",
        event
    );

    await().atMost(Duration.ofSeconds(10)).untilAsserted(() -> {
        Object received = rabbitTemplate.receiveAndConvert("orders.queue.it");
        assertThat(received).isInstanceOf(OrderPlaced.class);
        assertThat(((OrderPlaced) received).eventId()).isEqualTo(event.eventId());
    });
}
```

The example assumes the application's message converter can convert `OrderPlaced` and the queue has been declared. `receiveAndConvert` pulls a message from the queue; if a test needs to verify a real listener, use a `@RabbitListener` probe instead of pulling messages manually.

If you need to verify the JSON converter, inspect body bytes, content type, and headers. If you only assert the converted object, make sure the test uses the same `MessageConverter` as production.

## 12. Testing publisher confirms and returned messages

With RabbitMQ, publisher confirms and publisher returns answer two different questions:

- Confirms indicate that the broker acknowledged the publish according to publisher confirm semantics.
- Returns indicate that a message was not routed to any queue when published in mandatory mode.

Tests should configure the appropriate confirm type and `mandatory` setting, then wait for callbacks/futures to complete with a timeout. A confirm ACK does not prove a consumer processed the message. A message may be accepted by the broker without any matching binding; without tracking returns, tests can miss routing errors.

Scenarios worth testing:

- Publish to an exchange/routing key with a binding: message is routed.
- Publish with an unbound routing key and mandatory enabled: returned message is observed.
- Broker NACK or connection failure: error is reported to the publisher.
- Confirm timeout: outcome may be indeterminate; retries preserve the event ID.
- Consumer ack after successful processing: message is removed from the queue.

Do not treat `RabbitTemplate.convertAndSend()` returning normally as proof that the broker confirmed or the consumer finished. Observe the actual callbacks and acknowledgement semantics.

## 13. Testing retry and dead-letter with RabbitMQ

Testcontainers lets you test real DLX/queue topologies. You can create a primary queue, dead-letter exchange, and DLQ, then make the listener fail a deterministic number of times.

A test scenario:

1. Publish a valid event to the primary queue.
2. Have the consumer intentionally throw an exception on initial attempts.
3. The listener retries according to a bounded policy.
4. Once retries are exhausted, the message is rejected without requeuing.
5. The broker dead-letters the message to the DLQ according to queue arguments/policy.
6. The test consumes from the DLQ and verifies event ID, payload, and error metadata.

Do not use a long `Thread.sleep()` to wait for the DLQ. Use Awaitility to wait for message counts or a probe receiving the message, with an explicit timeout. Ensure tests do not leave old messages in the DLQ that could make subsequent assertions pass by mistake.

Retry tests should also verify that messages are not lost when a consumer stops before ack and are redelivered according to configuration. A single broker container does not simulate every cluster failure or network partition, but it can verify basic ack/nack and redelivery.

## 14. Combining Testcontainers with Spring Modulith

Spring Modulith orchestrates internal events between modules. When an event is externalized, an adapter forwards the event to Kafka or RabbitMQ. Testcontainers verifies the real broker/transport part, while Spring Modulith test support verifies event dispatch and internal module boundaries.

An integration flow can look like this:

```mermaid
flowchart LR
    A[Orders module] -->|Application event| B[Spring Modulith]
    B --> C[Externalization adapter]
    C -->|Serialized message| D[Testcontainers broker]
    D --> E[Consumer/listener]
    E --> F[Business assertion]
```

When using official externalization integration or annotations such as `@Externalized`, configure according to your exact Spring Modulith version and broker integration. If using a custom-written adapter, explicitly test the adapter's contract. Do not assume Spring Modulith automatically creates every topic, exchange, or binding simply because an event is marked externalized.

Separate three test groups:

- Module tests: internal events are published and the right listeners are invoked.
- Broker integration tests: the adapter sends messages matching the wire contract and the broker routes them to the destination.
- Consumer integration tests: the consumer deserializes and processes messages with proper transactions/idempotency.

You can have a few end-to-end tests connecting all three groups, but avoid turning every test into a large application booting every module and broker. The broader the test, the harder it is to pinpoint the root cause when it fails.

## 15. Event Publication Registry and broker are two lifecycles

The Event Publication Registry tracks publications to listeners according to Spring Modulith's persistence implementation. The broker manages messages after the adapter publishes them. The two lifecycles are related, not identical.

| Component | What to test |
|---|---|
| Event Publication Registry | Publications are recorded, listener completion/failure is tracked, and recovery works |
| Publisher adapter | Events are mapped, serialized, and sent to the right destination |
| Broker | Messages are routed, stored, and delivered according to topology/ack policy |
| Consumer | Messages are deserialized, processed, and acked at the right time |
| Inbox/idempotency | Redelivery or publish retries do not repeat business side effects |

A successful broker confirm does not prove the consumer processed the message. A completed publication registry entry also does not automatically prove the broker retains the message under the desired durability policy if the adapter marks completion at the wrong lifecycle point. Identify the publication completion condition in your integration and test it separately.

If the broker already received the message but the application stops before updating publication state, the event may be resent after restart. Consumers must be idempotent by event ID. Tests should simulate or verify recovery using real APIs and configuration rather than directly editing registry tables.

## 16. Isolation between tests

Testcontainers creates an isolated broker, but it does not automatically make all test data independent if multiple tests share a container or Spring context.

Isolation measures:

- Use a topic/queue with a unique suffix per test class or test method when running in parallel.
- Use a dedicated consumer group ID so other consumers do not steal messages.
- Clean up queues/topics or create fresh topology for each test suite.
- Use deterministic event IDs and verify the exact expected event.
- Do not share mutable probes across concurrently running tests.
- Avoid reusing the same exchange/queue name while declaring different arguments.
- Wait for listeners to finish before cleaning up resources.

Kafka topics often cannot be deleted and recreated instantaneously in all broker configurations; if strong isolation is needed, create a unique topic per test or use a separate container. RabbitMQ queues can be purged, but purging does not replace waiting for consumers to finish processing and may delete messages needed by another test.

## 17. Container lifecycle and Spring context cache

`@Testcontainers` with `@Container` manages lifecycle via JUnit Jupiter. Static containers live for the duration of the test class; instance containers typically live per test method. Spring TestContext can cache application contexts across test classes with equivalent configuration.

This leads to several considerations:

- If a cached context holds connections to a stopped container, subsequent tests using that cached context may fail.
- If each class starts a new broker while Spring reuses an old context with an old endpoint, connections may point to the wrong target.
- If a container is shared, protect topics/queues and consumer groups from collisions.
- `@DirtiesContext` can force closing the context, but it slows down tests; use it only when necessary.
- The singleton container pattern can reduce startup time, but endpoints and lifecycle must stay synchronized with the context.

Choose one consistent strategy: class-scoped container and context, or a shared container with a stable endpoint throughout the test JVM. Avoid ad-hoc container lifecycle management via hard-to-trace static initializers.

## 18. Waiting for broker readiness and avoiding flaky tests

A container being in the running state does not necessarily mean the broker is ready to accept requests. Testcontainers uses wait strategies based on health checks, logs, or ports; container modules often provide built-in readiness behavior. If the application starts before the broker is ready, Spring connection factories may fail or listener containers may retry startup.

Principles:

- Use official container modules and their readiness strategies whenever possible.
- Do not add fixed sleeps after container startup.
- Wait for business conditions using Awaitility or a queue/future with a timeout.
- Use timeouts generous enough for slow CI without hanging indefinitely.
- On failure, print container logs and root exceptions for diagnosis.
- Do not assert messages immediately after publishing if an asynchronous consumer has not finished yet.

Awaitility example:

```java
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() ->
        assertThat(probe.receivedEventIds()).contains(event.eventId())
    );
```

Timeouts should reflect test SLAs and the CI environment. A poll interval that is too short can create unnecessary load; a timeout that is too long delays surfacing genuine failures.

## 19. Testing transactions and acknowledgement

Broker tests should verify the order of operations between database commit and acknowledgement:

- Consumer updates the database and acks after the transaction commits.
- If the business transaction rolls back, the message is not erroneously acked.
- If the consumer crashes after commit but before ack, the message may redeliver and idempotency prevents duplicate side effects.
- If the consumer acks before commit, tests should catch the risk of losing messages when the transaction rolls back.

With Spring Kafka, acknowledgement semantics depend on the listener container, ack mode, offset commit, and transaction configuration. With Spring AMQP, semantics depend on `AcknowledgeMode`, reject/requeue, and transaction manager. Tests should use production-like configuration for the behavior under verification.

Do not treat `@Transactional` on a test method as sufficient for testing consumer transactions. The test transaction may wrap outside the listener or roll back after assertions, behaving differently from a listener running on a separate thread/container. Let the listener actually be invoked through the broker and observe the database from an independent transaction.

## 20. Testing serialization and schema evolution through the broker

Broker integration tests can verify that the serializer configured in Spring produces payloads readable by a real consumer. Use representative payloads and verify:

- Event type and schema version.
- UUIDs, decimals, enums, and timestamps.
- Optional/null fields and defaults.
- UTF-8 and content types.
- Headers/correlation metadata.
- Backward-compatible consumers reading legacy fixtures.
- Invalid-schema payloads being rejected and handled according to error policy.

A Testcontainers broker does not replace schema registry tests if the system uses Avro/Protobuf or JSON Schema Registry. When needed, start an additional schema registry container or use contract-aligned test fixtures/mock registry; only integrate the real registry in tests that need to verify that interaction.

## 21. Testing security and broker configuration

Tests can verify that the application uses test credentials, connects to the right virtual host/namespace, and only publishes to permitted destinations according to configuration. If production uses TLS, SASL, ACLs, or RabbitMQ permissions, a default container does not automatically enforce those policies.

Security checks to consider:

- The broker rejects producers without credentials when authentication is enabled.
- Producers only have permission to publish to assigned exchanges/topics.
- Consumers only have permission to read required queues/topics.
- Payloads do not contain tokens, passwords, or disallowed data.
- Headers are not used to transmit secrets.
- TLS/certificates are verified in an appropriate test environment when required.

Do not use production credentials in tests and do not commit secrets to test sources. Use simulated credentials with narrow scope and short lifecycles.

## 22. Testing failures and recovery

Several scenarios can be tested with a single broker container:

| Scenario | Assertion |
|---|---|
| Slow broker startup | Application waits for readiness or reports a diagnosable error |
| Missing topic/queue | Provisioning or startup validation detects it clearly |
| Wrong routing key | No message in target queue; return/DLX behavior works properly |
| Listener failure | Retry/requeue according to policy |
| Retries exhausted | Message moves to DLQ or defined error state |
| Consumer stops before ack | Message is redelivered according to broker semantics |
| Publish timeout | Retry preserves event ID and consumer is idempotent |
| Incompatible schema | Consumer rejects cleanly without losing traceability |
| Duplicate delivery | Business effect occurs only once |
| Container restart | Application recovers connection and processes backlog per policy |

A single container does not fully simulate cluster failover, quorum loss, network partitions, replication lag, or rolling broker upgrades. Those scenarios require multi-node environments or dedicated chaos/infrastructure tests.

## 23. Diagnosing test failures

When a test fails to receive a message, do not immediately increase the timeout. Check in order:

1. Did the container start and pass readiness checks?
2. Did Spring receive the correct dynamic host/port?
3. Did the producer send to the right topic/exchange?
4. Do the topic/queue and binding already exist?
5. Did the serializer produce a valid payload?
6. Is the consumer group/queue listener subscribed properly?
7. Did the consumer hit a deserialization error or processing exception?
8. Did the offset/ack mode skip the message or leave it uncommitted?
9. Is the message sitting in a retry queue or DLQ?
10. Is the test reading stale messages or sharing a destination with another test?

Container logs, Spring listener logs, and broker metadata usually help pinpoint the failing layer. Log the event ID, topic/queue, routing key, correlation ID, and consumer group in test output to speed up investigation. Do not log full sensitive payloads.

## 24. Performance and test execution time

Starting a broker container has significant overhead compared to unit tests. You can reduce runtime by:

- Sharing one container across a group of tests with the same configuration.
- Starting brokers only when tests actually need them.
- Using small images and pinning versions to leverage image caching.
- Minimizing the number of distinct Spring contexts created.
- Creating topics/queues in batches rather than redeclaring unnecessarily.
- Running unit tests first and broker integration tests in an appropriate stage.
- Cleaning up resources properly to avoid lingering brokers or port conflicts.

Do not use global container reuse indiscriminately in CI. Reuse can leave behind topics, queues, consumer offsets, and messages from prior runs, making tests depend on machine state. If reuse is enabled for local development, tests must still isolate their own data and not rely on leftover state.

Testcontainers is not a production throughput benchmarking tool. A single broker, Docker filesystem, and developer machine resources do not represent a production cluster. Use dedicated performance tests with controlled topology, data, load, and environment when measuring capacity.

## 25. Running in CI

The CI pipeline needs to prepare:

- A Docker daemon or container runtime environment supported by Testcontainers.
- Socket/daemon access permissions for the test process.
- Ability to pull images from a registry or a pre-populated image cache.
- Sufficient CPU, RAM, and disk for both the broker and the application context.
- Appropriate timeouts for container startup and listener readiness.
- Container cleanup when tests finish or are cancelled.
- Pinned image versions, avoiding `latest` that causes unexpected changes.

If CI runs inside Docker-in-Docker or remote Docker, configure the host and socket according to the CI platform. Do not assume `localhost` inside the test container is always the broker host; Testcontainers supplies the mapped address so clients connect properly.

When a test fails in CI, archive container logs and JUnit reports. Do not disable tests due to slow broker startup before determining whether the issue is insufficient resources, readiness configuration, or a genuine application bug.

## 26. Example test strategy per module

A module that publishes application events can organize its test suite as follows:

| Test | Infrastructure | Goal |
|---|---|---|
| `OrderEventFactoryTest` | No broker | Payload mapping and semantics |
| `OrdersModuleScenarioTest` | Spring module context | Internal events and listener interactions |
| `OrderKafkaAdapterIT` | Kafka Testcontainers | Topic, key, headers, serializer, and publish |
| `OrderRabbitAdapterIT` | RabbitMQ Testcontainers | Exchange, routing key, queue, and converter |
| `EventRecoveryIT` | Database + broker if needed | Publication/outbox recovery and duplicate delivery |
| `ConsumerFailureIT` | Broker + database | Retry, ack/nack, DLQ, and idempotency |

There is no need to run both Kafka and RabbitMQ in the same test class if the application uses only one broker for that use case. Each test should have a clear objective, minimal setup, and assertions at the right boundary.

## 27. Broker Testcontainers checklist

- [ ] Selected the test layers that require a real broker; avoided using containers for all unit tests.
- [ ] Testcontainers dependencies and broker images are pinned to compatible versions.
- [ ] CI has Docker/container runtime and required access permissions.
- [ ] Container readiness is confirmed before Spring connects.
- [ ] Broker endpoints are obtained from the container, without hardcoded ports.
- [ ] Topics/queues/exchanges/bindings are explicitly created.
- [ ] Producer tests verify actual messages, not just mock verifications.
- [ ] Consumer tests wait for async results with timeouts, without fixed sleeps.
- [ ] Keys, headers, content types, and payloads are verified.
- [ ] Publisher confirms/returns and consumer ack/requeue are tested where required.
- [ ] Retries, redelivery, and DLQs have integration tests.
- [ ] Event Publication Registry/outbox is tested separately from the broker lifecycle.
- [ ] Duplicate deliveries do not repeat business effects.
- [ ] Topics/queues/groups and probes are isolated across tests.
- [ ] Container lifecycle is synchronized with Spring context caching.
- [ ] Container logs are preserved on test failures.
- [ ] CI tests pin images, set timeouts, and perform explicit cleanup.
- [ ] Single-broker tests are not used to draw conclusions about cluster failover or production throughput.

Testcontainers makes it possible to test application events flowing through Kafka or RabbitMQ against a real broker in a reproducible test environment. In Spring Modulith, combining module tests for internal events with broker integration tests for serializers, routing, acknowledgements, and consumers protects each boundary properly. Pinning images, using dynamic endpoints, isolating topics/queues, waiting asynchronously via timeout conditions, and testing both failures and recovery keep tests reliable both locally and in CI.
