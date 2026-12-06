# Separating Unit Tests, Integration Tests, and End-to-End Tests

## Objectives

A Kafka application may have correct business logic yet still fail when serializing events, sending to the wrong topic, distributing keys to the wrong partition, committing offsets improperly, or failing to call the database from a consumer. Therefore, Kafka testing requires multiple layers with different scopes.

- **Unit tests** verify small pieces of logic in memory without a broker.
- **Integration tests** verify components that actually communicate with a Kafka broker and related adapters.
- **End-to-end tests (E2E)** verify a complete business flow across producers, brokers, consumers, and dependencies that end users rely on.

No single type of test proves everything. Unit tests are fast but do not verify the Kafka protocol; integration tests verify broker interaction but do not prove the entire system operates properly; E2E tests verify real-world flows but are slower and harder to diagnose. A good strategy distributes tests by risk and places each assertion at the layer that can prove it most reliably.

After this lesson, you will be able to:

- Distinguish the goals, scope, and limitations of unit, integration, and E2E tests.
- Separate business logic from Kafka adapters so unit tests are easy and stable.
- Use JUnit 5, Mockito, and AssertJ for Java unit tests.
- Use Spring Kafka's Embedded KRaft broker to test producer/consumer integration.
- Use Testcontainers to test against a Kafka container close to the deployment environment.
- Verify serialization, partition keys, headers, ordering, consumer groups, retries, and dead-letter topics.
- Use `TopologyTestDriver` to test Kafka Streams topologies without a broker.
- Design E2E tests for the API → Kafka → consumer → database flow.
- Reduce flaky tests with isolated topics/groups, timeout-bounded polling, and explicit cleanup.
- Organize test suites by feedback speed in CI.

## 1. Why Split Testing Across Multiple Layers?

Suppose an API receives an order creation request, a producer publishes `OrderCreated` to Kafka, and a consumer receives the event, updates inventory, and persists the order state.

A unit test can prove that `OrderValidator` rejects orders with a negative total amount. It does not prove that the producer uses the right topic or that the broker received the record.

An integration test can prove that `KafkaTemplate` sends the right key/value and that a consumer reads the record from the broker. It does not prove that the entire REST endpoint, database, and listener work together.

An E2E test can send an HTTP request and wait for the order status to appear in the read model. It tests the complete business flow, though when failures occur more logs/traces are needed to pinpoint the cause.

### 1.1. Scope of Each Test Type

| Test Type | Scope | Kafka Broker? | Primary Question |
|---|---|---:|---|
| Unit | One class/function or one business rule | No | Does this logic produce the right output for the given input? |
| Component | One component with mocked dependencies | Usually no | Does the component call the right ports/adapters and handle results/errors properly? |
| Integration | Kafka client, serializer, listener, broker, and real config | Yes | Do the components communicate properly over the Kafka protocol? |
| E2E | API, producer, broker, consumer, database, and related dependencies | Yes | Does a business journey complete properly? |
| Contract | Event schema, keys, headers, and compatibility rules | Depends on setup | Do producer and consumer agree on the event contract? |
| Performance/resilience | Throughput, latency, recovery, broker failures | Yes, usually a dedicated cluster | Does the system withstand target load and failures? |

Contract tests and performance/resilience tests complement the three main layers. They are not other names for unit/integration/E2E: contract tests focus on data agreements; performance/resilience tests focus on capacity and behavior under load or failure.

### 1.2. The Test Pyramid

~~~mermaid
flowchart TB
    E2E["E2E: few tests, slow, covers business flows"]
    INT["Integration: moderate count, real Kafka"]
    UNIT["Unit: many tests, fast, isolated"]
    UNIT --> INT --> E2E
~~~

Typically:

- Have many unit tests for business rules, mapping, and validation.
- Have enough integration tests for producers, consumers, serializers, retries, offsets, and broker config.
- Have few E2E tests for critical journeys such as order creation, payment, and inventory updates.
- Run performance, chaos, and failover tests on a schedule or before major releases.

This is a distribution guideline, not a rigid ratio. If a system has simple logic but complex Kafka dependencies, integration tests may outnumber the norm.

## 2. Unit Tests — Testing Isolated Logic

### 2.1. What Should Unit Tests Check?

In a Kafka application, parts suited for unit testing include:

- Validating commands/events before publishing.
- Creating events from domain objects.
- Computing partition keys or routing keys using pure functions.
- Mapping domain objects to event DTOs.
- Selecting topics based on event type.
- Handling business rules when a consumer receives an event.
- Computing retry delays or classifying retryable vs. non-retryable exceptions.
- Constructing idempotency keys and checking duplicates at the business layer.
- Converting schema versions or default data.

This logic should be written in classes/functions that do not depend on a Kafka broker. If every rule lives inside a `KafkaListener` method, testing forces spinning up a Spring context and broker even when verifying a single calculation.

### 2.2. Unit Test Example for a Business Rule

Suppose the application only publishes valid orders:

~~~java
import java.math.BigDecimal;

public record CreateOrderCommand(
        String customerId,
        BigDecimal totalAmount) {
}

public class OrderValidator {

    public void validate(CreateOrderCommand command) {
        if (command == null) {
            throw new IllegalArgumentException("command is required");
        }
        if (command.customerId() == null || command.customerId().isBlank()) {
            throw new IllegalArgumentException("customerId is required");
        }
        if (command.totalAmount() == null
                || command.totalAmount().signum() <= 0) {
            throw new IllegalArgumentException("totalAmount must be positive");
        }
    }
}
~~~

Unit test using JUnit Jupiter:

~~~java
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;

class OrderValidatorTest {

    private final OrderValidator validator = new OrderValidator();

    @Test
    void acceptsValidOrder() {
        var command = new CreateOrderCommand(
                "customer-42",
                new BigDecimal("125.50"));

        assertDoesNotThrow(() -> validator.validate(command));
    }

    @Test
    void rejectsBlankCustomerId() {
        var command = new CreateOrderCommand(
                " ",
                new BigDecimal("125.50"));

        assertThrows(
                IllegalArgumentException.class,
                () -> validator.validate(command));
    }

    @Test
    void rejectsZeroAmount() {
        var command = new CreateOrderCommand(
                "customer-42",
                BigDecimal.ZERO);

        assertThrows(
                IllegalArgumentException.class,
                () -> validator.validate(command));
    }
}
~~~

These tests run inside the JVM, open no sockets, and need no Kafka. When a test fails, the cause usually lies directly in the business rule just tested.

### 2.3. Unit Testing Consumer Handlers

Separate business processing from the listener:

~~~java
public class OrderCreatedHandler {

    private final InventoryService inventoryService;
    private final OrderRepository orderRepository;

    public OrderCreatedHandler(
            InventoryService inventoryService,
            OrderRepository orderRepository) {
        this.inventoryService = inventoryService;
        this.orderRepository = orderRepository;
    }

    public void handle(OrderCreated event) {
        inventoryService.reserve(event.orderId(), event.items());
        orderRepository.markAccepted(event.orderId());
    }
}
~~~

A unit test can mock the two ports to verify behavior:

~~~java
import java.util.List;

import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderCreatedHandlerTest {

    @Mock
    InventoryService inventoryService;

    @Mock
    OrderRepository orderRepository;

    @InjectMocks
    OrderCreatedHandler handler;

    @Test
    void reservesInventoryAndMarksOrderAccepted() {
        var event = new OrderCreated(
                "order-42",
                List.of(new OrderItem("sku-1", 2)));

        handler.handle(event);

        verify(inventoryService).reserve(event.orderId(), event.items());
        verify(orderRepository).markAccepted(event.orderId());
    }
}
~~~

This test proves the handler calls the right business ports. It does not prove the database commit succeeded, the listener received the record, or offsets are committed only after the transaction completes. Those behaviors require integration/E2E tests.

### 2.4. How Useful Is Mocking KafkaTemplate?

You can mock `KafkaTemplate` to unit test the publishing orchestration layer:

- The event is built with the right business data.
- The right topic and key are selected.
- Correlation/event ID headers are attached.
- Error outcomes from the publish port are translated into the proper state.

However, verifying a `send` call with the right arguments only proves the code called that method. It does not prove the serializer works, the broker accepts the record, the partitioner selects the right partition, or consumers can read the data.

Keep mocks at the unit test boundary. When the goal is verifying Kafka integration, use a real broker in the test.

### 2.5. Unit Testing Serializers and Mappers

Serializers/mappers can be tested independently without a broker:

- Null fields are handled properly.
- Timestamps and timezones are converted accurately.
- Decimals do not lose precision.
- Event versions have expected values.
- Header names and encoding are correct.
- Unknown fields or schema evolution are handled per contract.

For example, with a JSON serializer, serialize an object and inspect the JSON output or deserialize it back. This tests serializer code, though schema compatibility with a real Registry still requires separate contract/integration tests.

### 2.6. Unit Testing Kafka Streams

For Kafka Streams, use `TopologyTestDriver` to feed records into a topology and read outputs/state stores without a Kafka broker. This is ideal for filter, map, join, aggregate, window, and processor logic.
Add the `org.apache.kafka:kafka-streams-test-utils` dependency matching the application's `kafka-streams` version.

~~~java
import java.util.Properties;

import static org.assertj.core.api.Assertions.assertThat;

import org.apache.kafka.common.serialization.Serdes;
import org.apache.kafka.streams.StreamsBuilder;
import org.apache.kafka.streams.StreamsConfig;
import org.apache.kafka.streams.TopologyTestDriver;
import org.junit.jupiter.api.Test;

class OrdersTopologyTest {

    @Test
    void forwardsOnlyValidOrders() {
        Properties props = new Properties();
        props.put(
                StreamsConfig.APPLICATION_ID_CONFIG,
                "orders-topology-test");
        props.put(
                StreamsConfig.BOOTSTRAP_SERVERS_CONFIG,
                "dummy:1234");
        props.put(
                StreamsConfig.DEFAULT_KEY_SERDE_CLASS_CONFIG,
                Serdes.String().getClass());
        props.put(
                StreamsConfig.DEFAULT_VALUE_SERDE_CLASS_CONFIG,
                Serdes.String().getClass());

        StreamsBuilder builder = new StreamsBuilder();
        builder.<String, String>stream("orders.in")
                .filter((key, value) -> value.startsWith("VALID"))
                .to("orders.valid");

        try (TopologyTestDriver driver =
                     new TopologyTestDriver(builder.build(), props)) {

            var input = driver.createInputTopic(
                    "orders.in",
                    Serdes.String().serializer(),
                    Serdes.String().serializer());
            var output = driver.createOutputTopic(
                    "orders.valid",
                    Serdes.String().deserializer(),
                    Serdes.String().deserializer());

            input.pipeInput("order-1", "VALID:100");

            assertThat(output.readValue()).isEqualTo("VALID:100");
            assertThat(output.isEmpty()).isTrue();
        }
    }
}
~~~

`TopologyTestDriver` processes inputs synchronously and simulates a single partition per input topic. It does not replace integration tests for brokers, consumer group coordination, partition assignment, changelog replication, or state restoration in a real cluster. [Apache Kafka 4.4 — Testing a Streams Application](https://kafka.apache.org/44/streams/developer-guide/testing/).

## 3. Integration Tests — Testing Interaction with Real Kafka

### 3.1. When Are Integration Tests Needed?

Integration tests are appropriate when verifying:

- Producers connect to the broker and publish successfully.
- Serializers/deserializers are compatible with real payloads.
- Keys are written properly and records land in the expected partitions.
- Headers, timestamps, and metadata are preserved properly.
- Consumers subscribe, poll, and deserialize records.
- Consumer groups commit offsets per the configured policy.
- Ordering is preserved within the same partition.
- Retries, backoff, and dead-letter topics function.
- Transactional producers and `read_committed` consumers behave as intended.
- Topic configs, ACLs, or quotas are enforced properly in the test environment.

Key distinction: integration tests must use a real Kafka broker. Mocking `KafkaTemplate`, mocking `Consumer`, or using an in-memory fake does not test the Kafka protocol or broker behavior.

### 3.2. Two Common Options

| Tool | How It Runs | Best Suited For |
|---|---|---|
| Spring Kafka Embedded KRaft broker | Broker starts inside the JVM/test lifecycle | Fast integration tests for Spring Kafka producers/consumers |
| Testcontainers Kafka | Kafka runs in a temporary Docker container | Tests closer to deployment versions/images and configs |

An embedded broker is convenient for Spring test suites. Starting with Kafka 4.0, Spring Kafka only offers `EmbeddedKafkaKraftBroker`; the embedded ZooKeeper broker option is gone. Testcontainers starts a Kafka container and provides dynamic bootstrap servers to the test.

Both an embedded broker and a single-node Kafka container still do not prove replication factors, broker failover, or controller quorum behavior. To test those scenarios, you must spin up an appropriate multi-broker/controller cluster.

### 3.3. Test Dependencies

If using Spring Boot, add the test starter managed by your Spring Boot version:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-kafka-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

If using Spring Kafka without the Boot starter, use `spring-kafka-test` at a version compatible with `spring-kafka`.

For Testcontainers 2.x, you can declare:

~~~xml
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-kafka</artifactId>
    <version>2.0.5</version>
    <scope>test</scope>
</dependency>

<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-junit-jupiter</artifactId>
    <version>2.0.5</version>
    <scope>test</scope>
</dependency>
~~~

Use the Testcontainers BOM to manage module versions consistently. Choose a Kafka image compatible with your Kafka client and production version; do not automatically use the `latest` image because tests may run against a different broker version than deployment.

### 3.4. Integration Testing with @EmbeddedKafka

The following example verifies that `KafkaTemplate` sends a record and a Kafka consumer reads it from the embedded broker.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.consumer.Consumer;
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.test.context.EmbeddedKafka;
import org.springframework.kafka.test.utils.KafkaTestUtils;
import org.springframework.kafka.test.EmbeddedKafkaBroker;

@SpringBootTest(properties = {
        "spring.kafka.producer.key-serializer=org.apache.kafka.common.serialization.StringSerializer",
        "spring.kafka.producer.value-serializer=org.apache.kafka.common.serialization.StringSerializer"
})
@EmbeddedKafka(
        partitions = 3,
        topics = "orders.integration",
        bootstrapServersProperty = "spring.kafka.bootstrap-servers")
class OrderProducerIntegrationTest {

    private static final String TOPIC = "orders.integration";

    @Autowired
    KafkaTemplate<String, String> kafkaTemplate;

    @Autowired
    EmbeddedKafkaBroker embeddedKafka;

    @Test
    void publishesRecordThatCanBeReadFromBroker() throws Exception {
        String groupId = "integration-" + UUID.randomUUID();
        Map<String, Object> props = KafkaTestUtils.consumerProps(
                groupId,
                "false",
                embeddedKafka);

        props.put(
                ConsumerConfig.AUTO_OFFSET_RESET_CONFIG,
                "earliest");
        props.put(
                ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class);
        props.put(
                ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class);

        try (Consumer<String, String> consumer =
                     new KafkaConsumer<>(props)) {

            consumer.subscribe(List.of(TOPIC));

            long assignmentDeadline =
                    System.nanoTime() + Duration.ofSeconds(10).toNanos();
            while (consumer.assignment().isEmpty()
                    && System.nanoTime() < assignmentDeadline) {
                consumer.poll(Duration.ofMillis(100));
            }
            assertThat(consumer.assignment()).isNotEmpty();

            String payload = "{\"orderId\":\"order-42\"}";
            kafkaTemplate.send(TOPIC, "order-42", payload)
                    .get(10, TimeUnit.SECONDS);

            ConsumerRecord<String, String> received = null;
            long recordDeadline =
                    System.nanoTime() + Duration.ofSeconds(10).toNanos();

            while (received == null && System.nanoTime() < recordDeadline) {
                var records = consumer.poll(Duration.ofMillis(200));
                for (ConsumerRecord<String, String> record : records) {
                    if ("order-42".equals(record.key())) {
                        received = record;
                        break;
                    }
                }
            }

            assertThat(received).isNotNull();
            assertThat(received.value()).isEqualTo(payload);
            assertThat(received.partition()).isBetween(0, 2);
        }
    }
}
~~~

Key points in this test:

- The embedded broker is started by Spring Kafka in KRaft mode.
- The consumer group has a unique ID so it does not accidentally read offsets from other tests.
- `auto.offset.reset=earliest` ensures a new consumer reads records that already existed before polling.
- The consumer polls before the producer sends to complete partition assignment.
- The test waits with deadlines and short polls instead of a fixed `Thread.sleep()`.
- The producer waits for the send future to complete so it knows the broker returned a result.
- The consumer is closed via try-with-resources.

This tests producer-to-broker-to-consumer. If the application has a `KafkaListener`, add another test to verify the real listener invokes handlers/repositories properly and offsets advance only after processing according to the configured ack/error policy.

### 3.5. Dedicated Topics and Isolated State

A test suite can become flaky if multiple tests share a topic/group and concurrently read/commit offsets. You should:

- Use a separate topic per test class or test case if independent state is required.
- Use a unique group ID.
- Avoid depending on test execution order.
- Create topics with explicit partition counts.
- Avoid relying on auto-created topics as an implicit assumption in critical tests.
- Verify the test consumed the exact record by event ID/key rather than just checking for any record.
- Clean up or isolate dependent state after tests.

Spring Kafka recommends using distinct topics across tests whenever possible to avoid cross-talk. `KafkaTestUtils.consumerProps()` sets `auto.offset.reset=earliest` so tests usually receive records sent before the consumer started; if switched to `latest`, you must understand subscription/assignment timing carefully. [Spring Kafka — Testing Applications](https://docs.spring.io/spring-kafka/reference/testing.html).

### 3.6. Integration Testing with Testcontainers

Testcontainers is suitable when testing with a real Kafka image, client versions close to production, listener/network configurations, or combining Kafka with a database container.

Example:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.kafka.KafkaContainer;

@Testcontainers
@SpringBootTest
class OrderKafkaContainerIntegrationTest {

    @Container
    static final KafkaContainer kafka =
            new KafkaContainer("apache/kafka:4.0.0");

    @DynamicPropertySource
    static void kafkaProperties(DynamicPropertyRegistry registry) {
        registry.add(
                "spring.kafka.bootstrap-servers",
                kafka::getBootstrapServers);
    }

    @Test
    void applicationContextConnectsToRealKafkaContainer() {
        // Exercise the application producer/consumer beans here.
    }
}
~~~

The example pins `apache/kafka:4.0.0` for illustration; real projects should substitute a tested Kafka tag compatible with the client version. Do not hardcode `localhost:9092`: Testcontainers uses dynamically mapped ports and `getBootstrapServers()` returns the exact connection address.

The newer `KafkaContainer` resides in package `org.testcontainers.kafka` and supports `apache/kafka` or `apache/kafka-native` images. The older class `org.testcontainers.containers.KafkaContainer` is deprecated in current Testcontainers. Testcontainers requires a Docker-compatible runtime on developer/CI machines. [Testcontainers — Kafka Module](https://java.testcontainers.org/modules/kafka/).

### 3.7. Testing Serialization and Event Contracts

An important integration test verifies that a record preserves its contract after passing through the producer serializer and consumer deserializer:

- Key/value match the expected schema.
- Required fields are not lost.
- Headers such as `event-type`, `event-version`, and `correlation-id` exist.
- Timestamps and event IDs are preserved accurately.
- Consumers handle older schema versions per the compatibility policy.
- Malformed payloads are rejected or routed to the DLT properly.

If using Schema Registry, verify schema registration/compatibility with a dedicated test registry environment or separate contract tests. Simply deserializing a JSON sample does not prove the schema is compatible with all running consumers.

### 3.8. Testing Partitions and Ordering

Kafka guarantees ordering within a single partition. Therefore, integration tests should:

1. Send multiple records with the same key.
2. Read the records from the broker.
3. Verify they were written to the same partition.
4. Verify offset/sequence order matches the committed publish order.

For instance, an assertion can verify that key `order-42` always lands in the same partition and sequences 1, 2, 3 are read in order. Do not write tests requiring global ordering across multiple partitions.

If the producer uses retries, idempotence, and `max.in.flight.requests.per.connection`, tests should use production-equivalent configuration. If keys change, the partitioner changes, or partition counts increase, key-to-partition mapping may shift; that is a contract change requiring evaluation.

### 3.9. Testing Retries and Dead-Letter Topics

An integration test for error handling should simulate:

- Transient downstream errors, such as a database timeout.
- Non-retryable errors, such as an invalid payload/schema.
- Retry counts and backoff intervals.
- After retries are exhausted, the record is published to the DLT.
- The DLT retains the event ID, key, headers, and necessary exception metadata.
- The consumer does not loop infinitely on a poison record.
- Offsets are committed according to the chosen semantics.

Do not only assert that the listener method was invoked. Read the DLT from the broker and verify the record actually arrived on the expected topic. Also verify retry/DLT topics have proper partitions, retention, and ACLs.

### 3.10. Testing Transactions and Offset Commits

For Kafka transactions, integration tests should check:

- When a producer transaction commits, records become visible under `isolation.level=read_committed`.
- When a producer transaction aborts, records do not appear to `read_committed` consumers.
- Consumers process and commit offsets within the same Kafka transaction when using a transactional consume-transform-produce flow.
- Restarts/retries do not produce unexpected side effects.

A default `read_uncommitted` consumer can observe records from uncommitted or aborted transactions in the log. Therefore, tests must set the isolation level matching the guarantee the application needs to prove.

### 3.11. Limits of Embedded Brokers and Single Containers

An embedded broker is typically a single-node broker suited for testing client protocols and basic producer/consumer flows. A single-node Kafka container also cannot thoroughly test:

- Replication factors greater than 1 and ISR.
- Leader election when a broker goes down.
- Controller quorum/KRaft failover.
- Replica reassignment and recovery.
- Network partitions between brokers.
- Broker rolling upgrades.

Those scenarios require integration/system tests with a multi-broker/controller cluster, production-like configurations, and controlled fault injection.

## 4. End-to-End Tests — Testing Business Journeys

### 4.1. What Question Do E2E Tests Answer?

An E2E test verifies a journey from an external entry point to the final business outcome. For example:

1. A client sends an HTTP request to create an order.
2. The API validates and writes `OrderCreated` to Kafka.
3. The consumer reads the event.
4. The consumer updates inventory and the order projection.
5. The API/read model returns the processed order status.

The test does not need to inspect every internal method. It checks user-facing outcomes and business invariants that must hold after the entire flow finishes.

### 4.2. E2E Diagram

~~~mermaid
flowchart LR
    U[HTTP client / test] --> A[Order API]
    A --> P[Kafka producer]
    P --> K[(Kafka broker)]
    K --> C[Order consumer]
    C --> D[(Database / read model)]
    D --> V[Verify business result]
~~~

E2E tests should run real services under a test profile, connected to test Kafka and a test database. Testcontainers can spin up Kafka, PostgreSQL, and other dependencies needed for the flow under test.

### 4.3. E2E Test Example with Spring Boot and Testcontainers

The example below assumes the application exposes a REST endpoint to create an order and a consumer updates a repository/read model after receiving the event:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.math.BigDecimal;
import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.kafka.KafkaContainer;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class CreateOrderE2ETest {

    @Container
    static final KafkaContainer kafka =
            new KafkaContainer("apache/kafka:4.0.0");

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add(
                "spring.kafka.bootstrap-servers",
                kafka::getBootstrapServers);
    }

    @Autowired
    TestRestTemplate http;

    @Autowired
    OrderReadRepository orderReadRepository;

    @Test
    void createsOrderAndEventuallyUpdatesReadModel() {
        var request = new CreateOrderRequest(
                "customer-42",
                new BigDecimal("125.50"));

        var response = http.postForEntity(
                "/api/orders",
                request,
                CreateOrderResponse.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.ACCEPTED);
        assertThat(response.getBody()).isNotNull();

        String orderId = response.getBody().orderId();

        await()
                .atMost(Duration.ofSeconds(15))
                .untilAsserted(() ->
                        assertThat(orderReadRepository.findById(orderId))
                                .isPresent());
    }
}
~~~

Awaitility waits for asynchronous state with a finite timeout. Do not assume the consumer finishes exactly 500 ms after the HTTP response. E2E tests should check additional final states, such as order status, inventory reservation, and event ID, depending on the system's critical invariants.

For this test to truly be E2E, `OrderReadRepository` must connect to a test database whose behavior matches the target environment. Using in-memory H2 instead of production PostgreSQL only verifies the flow against a substitute database; SQL differences, transaction isolation, and locking still need separate database integration tests.

### 4.4. Distinguishing E2E Tests from Integration Tests

A test annotated with `@SpringBootTest` is not automatically an E2E test. Scope determines classification:

- If a test only verifies `KafkaTemplate` sending and a consumer receiving a record via the broker, it is an integration test.
- If a test calls an endpoint, flows through producer, broker, listener, database, and verifies the final business outcome, it is an E2E test.
- If a test boots the full Spring context while mocking `KafkaTemplate` and repositories, it is primarily a component/context test.

Do not label a test E2E merely because it uses `@SpringBootTest`.

### 4.5. Choosing Few but High-Value E2E Tests

Prioritize flows such as:

- Creating a critical event and verifying consumer processing.
- Payment or inventory events whose side effects must not execute twice.
- Failing events routed to the DLT and capable of replay.
- Consumer restarts mid-flight where business state remains consistent.
- API returning an accepted status before event processing, followed by an eventually consistent read model.

Do not duplicate every business validation rule in E2E tests if unit tests already cover them thoroughly. E2E tests should verify end-to-end journeys and invariants across boundaries.

## 5. Selecting Tests for Each Kafka Behavior

| Behavior to Verify | Unit Test | Integration Test | E2E Test |
|---|---|---|---|
| Validate event fields | Primary | Optional | Only a few representative flows |
| Event mapping/headers | Primary | Verify serializer output | Verify if impacting business outcomes |
| Producer sends right topic/key | Mock to test routing logic | Primary, read record from broker | Can be verified through flow |
| Serialization/deserialization | Test serializer standalone | Primary with real broker/client | Covered indirectly |
| Partition selection | Test partitioner logic if custom | Primary, verify metadata/partition | Rarely needed |
| Ordering for same key | Test sequence logic | Primary | Only when critical business invariant |
| Consumer handler | Primary, mock ports | Listener integration | Covers full flow |
| Offset commit/ack mode | Insufficient | Primary | A few recovery flows |
| Retries and DLT | Test exception classification | Primary, inspect DLT record | Test key error-handling flows |
| Kafka transactions | Test transaction decision logic | Primary, `read_committed` | Can test business atomicity |
| Kafka Streams topology | `TopologyTestDriver` | Broker integration for runtime | Test output to final dependency |
| Broker replication/failover | No | Multi-broker system test | Separate DR exercise |
| API → Kafka → DB | No | Can split into component tests | Primary |

## 6. Common Mistakes That Make Kafka Tests Unreliable

### 6.1. Using Thread.sleep() to Wait for Consumers

`Thread.sleep(1000)` only delays the test for one second; it does not prove the consumer received the record. Slow CI runners may need longer; fast machines waste time.

Use deadline-bounded polling:

~~~java
await()
        .atMost(Duration.ofSeconds(10))
        .untilAsserted(() ->
                assertThat(orderReadRepository.findById(orderId))
                        .isPresent());
~~~

With native Kafka consumers, call `poll(Duration)` inside a loop with a deadline. Always include a timeout so tests fail clearly rather than hanging forever.

### 6.2. Using Shared Topics and Groups

If multiple tests write to the same topic and share a group ID, results depend on test execution order, stale committed offsets, and leftover records. Use isolated topics/groups or controlled state resets.

### 6.3. Misunderstanding auto.offset.reset

`latest` applies only when a group has no valid committed offset. If a test sends records before the consumer group subscribes/receives partition assignments, the new consumer may skip those records. For tests that must read already-sent records, use `earliest` and a fresh group, or subscribe/assign before sending records.

### 6.4. Asserting Too Little

Asserting that `send()` did not throw an exception is insufficient. Verify:

- The record actually exists on the broker.
- Topic and partition are correct.
- Key, value, and headers are correct.
- The consumer received the record.
- Business side effects completed.
- Offset/ack policies behaved properly when handlers failed.

### 6.5. Using Mocks to Verify Protocol Behavior

Mocks cannot verify broker request handling, authentication, ACLs, serializer framing, partition assignment, or transaction markers. Use a real broker for those behaviors.

### 6.6. Running Integration Tests in Parallel on Shared State

Testcontainers JUnit Jupiter supports static containers shared across a test class and instance containers restarted per test method. However, shared Kafka topics/groups can still conflict. If running in parallel, use dedicated namespaces for topics, groups, and data; if safe isolation is not possible, run tests sharing a broker sequentially. [Testcontainers — JUnit 5 Integration](https://java.testcontainers.org/test_framework_integration/junit_5/).

The Testcontainers JUnit Jupiter extension is currently tested with sequential test execution; parallel execution is not supported and may cause side effects. If enabling parallel execution, carefully verify container lifecycles and state isolation, or manage containers with a custom lifecycle rather than relying on the default extension.

### 6.7. Failing to Close Resources

Consumers, producers, Admin clients, Streams test drivers, and containers must be closed according to lifecycle. Resource leaks can cause test suites to hang, ports to stay bound, or the JVM to fail to exit.

### 6.8. Relying on Auto-Created Topics

Auto-created topics can allow tests to pass with partition counts or default configs different from production. For tests involving partitioning, replication, or retention, create topics explicitly via the Admin API or broker fixtures and assert the expected configuration.

## 7. Designing Tests for Failure Scenarios

Kafka is a distributed system, so beyond the happy path you must verify failure semantics.

### 7.1. Producer

- Broker unavailable or connection timeout.
- Serialization exception before sending.
- Request timeout and retries.
- Idempotence during retries.
- Full buffer and backpressure.
- Authentication/authorization failures.
- Messages exceeding maximum allowed size.
- Callback/future reporting errors and the application reacting properly.

Unit tests verify the application's decision when the send future fails. Integration tests verify the broker, timeouts, ACLs, and real serialization.

### 7.2. Consumer

- Valid records are processed.
- Malformed payloads are classified as non-retryable.
- Downstream timeouts are retried per policy.
- Poison records go to the DLT.
- Consumer restarts after processing but before committing.
- Sync/async commits per configuration.
- Rebalance when members leave the group.
- Handlers exceeding `max.poll.interval.ms`.
- Duplicate events do not create duplicate side effects.

### 7.3. Ordering and Partitions

- Events with the same business key must route to the same partition.
- Sequence numbers increase in order within the partition.
- Do not require topic-wide ordering if multiple partitions exist.
- Test behavior when increasing partition counts if the application depends on key-to-partition mapping.
- Verify whether retries reorder records under your producer and consumer configs.

### 7.4. Transactions and Exactly-Once

- Transaction commit/abort observed via a `read_committed` consumer.
- Consumers do not see records from aborted transactions.
- Input offsets and output transaction records are committed per the flow.
- Crashes/restarts do not produce incorrect business side effects.
- Tests do not confuse Kafka EOS with exactly-once side effects in databases or HTTP services; dependencies outside Kafka require their own transaction/idempotency strategy.

### 7.5. Security

Integration/system tests should verify:

- Producers have `WRITE` permission on the right topics.
- Consumers have `READ` permission on the right topics and groups.
- Unauthorized principals are rejected.
- TLS/SASL configs work against a properly configured test broker.
- Secrets are never printed to logs when tests fail.

An embedded broker without authentication configured cannot prove production security settings are correct.

## 8. Organizing Test Suites in CI

A practical pipeline can be structured as:

| Stage | Tests Executed | Objective |
|---|---|---|
| Every commit/PR | Unit + static checks | Fast feedback |
| PR or merge queue | Integration with Embedded KRaft broker | Verify basic producer/consumer flows |
| Main branch | Testcontainers integration and contract tests | Verify Kafka image/schema compatibility |
| Nightly | E2E, multi-service, and consumer recovery tests | Verify full business flows |
| Pre-release | Performance, multi-broker failover, security, and DR exercises | Verify non-functional requirements |

You do not need every E2E or cluster fault test running on every edit to a validation function. However, changes to producer configs, serializers, consumer ack/retry policies, topic partitions, or schemas must run the corresponding integration/contract test groups.

### 8.1. Useful Test Reporting

Every test suite should record:

- Test name and test type.
- Kafka broker/image/client versions.
- Topic, partition count, and group ID.
- Key producer/consumer configurations.
- Event ID or correlation ID used for tracing.
- Execution duration and timeouts.
- Connector/container logs on failure.
- Failed assertions and record metadata if available.

Do not log payloads containing sensitive data in test logs. You can log event IDs, masked keys, topics, partitions, and offsets for investigation.

## 9. Test Design Workflow for a Kafka Feature

When adding a new feature, proceed in order:

1. Define business rules and acceptance criteria.
2. Separate business logic from Kafka adapters.
3. Write unit tests for validation, mapping, handlers, and error classification.
4. Define the Kafka contract: topic, key, schema, headers, partitions, and ordering.
5. Write integration tests with a real broker to verify producer/consumer/serializer/offset behavior.
6. If the feature spans multiple services/dependencies, write an E2E test for the happy path and key failure paths.
7. Run the corresponding test suites in CI.
8. Record broker and client versions/configs so tests remain reproducible.

Do not cram every assertion into one E2E test. When an E2E test fails, unit/integration tests should quickly narrow down which component has the bug.

## 10. Hands-On Practice and Self-Check

### Practice A — Unit Testing Business Logic

1. Create `OrderValidator` and `OrderCreatedHandler`.
2. Write tests for valid inputs, missing fields, zero amounts, and negative amounts.
3. Mock repository/inventory services to verify the handler calls the right business ports.
4. Write tests for retryable and non-retryable exceptions.
5. Run the unit tests without starting Kafka.

### Practice B — Integration Testing with Embedded KRaft Broker

1. Add the Spring Kafka test dependency.
2. Create a test class with `@EmbeddedKafka`.
3. Create a dedicated topic with three partitions.
4. Send records using `KafkaTemplate`.
5. Read with a Kafka consumer using a fresh group ID and `auto.offset.reset=earliest`.
6. Assert key, value, partition, headers, and offset.
7. Write a test sending two records with the same key and verify same partition and proper sequence.

### Practice C — Integration Testing Retry/DLT

1. Create a listener that calls a service capable of throwing exceptions.
2. For a specific event ID, make the service fail twice and then succeed.
3. Assert retry count and final side effect.
4. For an invalid payload, verify it does not retry infinitely.
5. Read the DLT from the broker and inspect key, value, event ID, and exception headers.
6. Restart the consumer and verify offset/duplicate behavior.

### Practice D — E2E Testing with Testcontainers

1. Start a Kafka container using Testcontainers.
2. Provide dynamic bootstrap servers via `@DynamicPropertySource`.
3. Boot the Spring Boot application with `@SpringBootTest`.
4. Call the order-creation endpoint via an HTTP client.
5. Wait for the consumer to update the database/read model using timeout-bounded polling.
6. Assert final state and event ID.
7. Stop the container after the test and verify the suite does not depend on a locally installed broker.

### Practice E — Classifying Tests

For each assertion below, choose the most appropriate test layer and explain why:

1. Negative amounts are rejected.
2. The event mapper sets the right `eventVersion`.
3. The Kafka broker receives the record in the right topic.
4. The consumer deserializes the JSON record from the broker.
5. Records with the same key are written to the same partition.
6. The consumer retries three times and then publishes to the DLT.
7. An HTTP request creates an order and inventory is eventually reserved.
8. A Kafka Streams topology computes the right sum per key.
9. The cluster keeps serving when one broker is stopped.
10. Producer and consumer remain schema-compatible after adding a new field.

### Self-Check Questions

1. How do unit tests differ from integration tests in terms of dependencies?
2. Why doesn't mocking `KafkaTemplate` prove the broker received a record?
3. When should `@EmbeddedKafka` be used?
4. What mode does `@EmbeddedKafka` run in starting from Kafka 4.0?
5. When does Testcontainers offer advantages over an embedded broker?
6. Why must tests use dedicated group IDs?
7. What does `auto.offset.reset=earliest` mean when a group has no committed offsets?
8. Why should you poll with a timeout instead of using `Thread.sleep`?
9. Which test type is appropriate for verifying retries and DLTs?
10. Why don't single-broker tests prove replication or failover?
11. What outcomes must an E2E test verify beyond the HTTP request returning 202?
12. What can `TopologyTestDriver` test, and what can it not test?
13. How do contract tests differ from E2E tests in objective?
14. Which tests should run on every PR, and which are suited for nightly runs?
15. Why must Kafka tests verify duplicates and idempotency?

## Conclusion

Unit tests verify business logic quickly and in isolation; integration tests use a real Kafka broker to verify serialization, produce/consume flows, partitions, offsets, retries, and transactions; E2E tests verify complete business journeys across APIs, Kafka, consumers, and final dependencies. For Kafka Streams, `TopologyTestDriver` tests topologies without a broker. An Embedded KRaft broker fits fast integration tests; Testcontainers fits cases requiring production-like images/versions and dependencies. Test reliability depends on isolated topics/groups, explicit timeouts, resource cleanup, and properly scoped assertions. Place each check at the smallest test layer capable of proving that behavior, and complement them with E2E and resilience tests for cross-system risks.

## References

- [Spring Kafka — Testing Applications](https://docs.spring.io/spring-kafka/reference/testing.html)
- [Spring Boot — Apache Kafka Support and Testing with Embedded Kafka](https://docs.spring.io/spring-boot/reference/messaging/kafka.html)
- [Testcontainers — Kafka Module](https://java.testcontainers.org/modules/kafka/)
- [Testcontainers — JUnit 5 Integration](https://java.testcontainers.org/test_framework_integration/junit_5/)
- [Apache Kafka 4.4 — Testing a Streams Application](https://kafka.apache.org/44/streams/developer-guide/testing/)
- [Apache Kafka 4.4 — TopologyTestDriver Javadoc](https://kafka.apache.org/44/javadoc/org/apache/kafka/streams/TopologyTestDriver.html)