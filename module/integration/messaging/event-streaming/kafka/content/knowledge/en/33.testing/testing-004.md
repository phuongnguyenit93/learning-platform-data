# Testcontainers and Embedded Kafka for Java and Spring Applications

Java/Spring Kafka applications must be tested with a real broker for aspects unit tests cannot prove: that producers write the right topic/key/header, that consumers deserialize and commit offsets properly, that retries/DLTs work, and that listeners process records under actual configuration. Two popular options are **Embedded Kafka** provided by Spring Kafka and **Testcontainers Kafka** running a broker inside Docker.

Embedded Kafka starts a broker in the test process, suited for fast tests of listeners, producers, and Spring configuration. Testcontainers starts Kafka in a container, helping test the application over the network with a Kafka distribution and configuration closer to production. Both complement unit tests, contract tests, and end-to-end tests.

## 1. Choosing the Right Testing Layer

| Layer | Objective | Broker Needed? |
|---|---|---|
| Unit test | Business logic, mapping, validation, key selection, retry classification | No |
| Serialization test | Encode/decode, schema evolution, header mapping | Maybe not; real Registry needed for integration checks |
| Spring integration test | Bean wiring, listener container, KafkaTemplate, error handler, transactions | Yes |
| Contract test | Schema Registry, compatibility, connector/topic contracts | Usually has supporting services |
| End-to-end test | Source → Kafka → processor → sink/downstream | Yes, multiple components |
| Performance/chaos test | Throughput, latency, rebalance, broker failure, recovery | Production-like cluster |

Do not start a broker for every unit test. Separate pure Java logic to run fast, and reserve Embedded Kafka or Testcontainers for behavior depending on the Kafka protocol and Spring listener lifecycle.

### Choose Embedded Kafka When

- You need fast checks for `@KafkaListener`, `KafkaTemplate`, serialization, and consumer configuration.
- Tests focus on the application with a local single broker.
- CI lacks Docker or needs a lightweight suite.
- You want to use `spring-kafka-test` and JUnit directly.

### Choose Testcontainers When

- You need to test the broker over real networking and port mapping like production.
- You need to pin a specific Kafka image/version or broker properties.
- You need to combine Kafka with Schema Registry, a database, a Kafka Connect worker, or other services.
- You need to test listeners, producers, and AdminClient with an actual Kafka distribution.
- CI has Docker or an equivalent container runtime.

Both approaches can coexist: Embedded Kafka for the fast suite, Testcontainers for the deeper integration suite.

## 2. Maven and Gradle Dependencies

With Spring Boot, let Spring Boot's dependency management control compatible `spring-kafka` and `spring-kafka-test` versions. Do not pick a Spring Kafka version misaligned with the application's dependency set.

Maven example:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.kafka</groupId>
        <artifactId>spring-kafka-test</artifactId>
        <scope>test</scope>
    </dependency>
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
</dependencies>
~~~

Manage Testcontainers with a BOM so modules share the same version:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.testcontainers</groupId>
            <artifactId>testcontainers-bom</artifactId>
            <version>${testcontainers.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

`testcontainers.version` is a property chosen and pinned by the project to a compatible release. The package name of `KafkaContainer` changed between some Testcontainers major versions; the examples below use the newer Kafka module API with package `org.testcontainers.kafka.KafkaContainer`. If the project is on an older major version, check the imports and artifact names in the docs for that exact version.

Gradle Kotlin DSL example:

~~~kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.kafka:spring-kafka-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:kafka")
}
~~~

If using Gradle, import the Testcontainers BOM via a dependency platform according to your project's version-management convention. `spring-boot-starter-test` provides JUnit Jupiter and common assertion/mocking libraries.

## 3. Embedded Kafka with Spring Kafka

Spring Kafka provides test support in the `spring-kafka-test` artifact. The `@EmbeddedKafka` annotation starts an embedded broker to test producers/consumers and Spring listener containers without Docker.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.kafka.test.context.EmbeddedKafka;

@SpringBootTest
@EmbeddedKafka(
    partitions = 3,
    topics = "orders.events",
    bootstrapServersProperty = "spring.kafka.bootstrap-servers"
)
class EmbeddedKafkaContextSmokeTest {

    @Test
    void applicationContextStartsWithEmbeddedBroker() {
        // Spring context and listener container have been initialized.
    }
}
~~~

`bootstrapServersProperty` injects the embedded broker address into the property Spring Boot uses to configure producers/consumers. This avoids hardcoding ports in `application.yml`.

### Testing an Actual Listener

Suppose the application has a listener:

~~~java
@Component
class OrderCreatedListener {

    private final OrderService orderService;

    OrderCreatedListener(OrderService orderService) {
        this.orderService = orderService;
    }

    @KafkaListener(
        topics = "${app.kafka.orders-topic}",
        groupId = "${spring.kafka.consumer.group-id}"
    )
    void onMessage(OrderCreated event) {
        orderService.handle(event);
    }
}
~~~

You can replace `OrderService` with a test double in the test context, send an event via `KafkaTemplate`, and wait for the assertion to be satisfied. Example:

~~~java
import static org.mockito.Mockito.timeout;
import static org.mockito.Mockito.verify;

import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.test.context.EmbeddedKafka;
import org.springframework.test.annotation.DirtiesContext;

@SpringBootTest(properties = {
    "app.kafka.orders-topic=orders.events",
    "spring.kafka.consumer.group-id=orders-listener-test",
    "spring.kafka.consumer.auto-offset-reset=earliest"
})
@EmbeddedKafka(
    partitions = 3,
    topics = "orders.events",
    bootstrapServersProperty = "spring.kafka.bootstrap-servers"
)
@DirtiesContext
class OrderListenerEmbeddedKafkaTest {

    @Autowired
    KafkaTemplate<String, OrderCreated> kafkaTemplate;

    @MockBean
    OrderService orderService;

    @Test
    void sendsEventToListener() throws Exception {
        OrderCreated event = new OrderCreated("order-1001");

        kafkaTemplate.send("orders.events", event.orderId(), event)
            .get(10, TimeUnit.SECONDS);

        verify(orderService, timeout(10_000)).handle(event);
    }
}
~~~

`@MockBean` illustrates the Spring Boot test context; in newer Spring Boot versions, the mock-bean API may have moved to a new package/module. You can substitute `@MockitoBean` if your project version requires it. The two snippets are separate test classes. Tests must verify the processing outcome, not only that `send()` completed.

`@DirtiesContext` closes the context after the test class to avoid unintended reuse of broker/listener state. Do not apply this annotation blindly to every test because it increases suite duration.

### Notes on Embedded Kafka

- Choose enough partitions for the scenario under test; a single partition does not prove multi-partition parallelism.
- Use a separate group ID per test suite to avoid leftover committed offsets.
- Configure `auto-offset-reset` explicitly when testing a new consumer group.
- Avoid fixed ports; let Spring test support publish bootstrap servers.
- Do not use `Thread.sleep()` to wait for a listener; use Awaitility, a latch, or Mockito timeout.
- Close consumers, producers, and contexts per lifecycle.
- Check `@DirtiesContext` when suites run in parallel or share an ApplicationContext.

Embedded Kafka may use KRaft or ZooKeeper depending on the Spring Kafka version and configuration. Newer versions move to an embedded KRaft broker; if a test depends on specific KRaft behavior, verify the version and configuration of the embedded broker in use.

## 4. Testcontainers Kafka with JUnit 5

Testcontainers runs Kafka in a Docker container and exposes a host-mapped bootstrap server. The application under test connects via that address just like an external broker.

Advantages:

- Uses a specific Kafka image, allowing version and configuration pinning.
- Tests networking, listeners, and client connections more realistically than an embedded broker.
- Combines Kafka, Schema Registry, databases, Connect workers, or mock services.
- Environments are created and cleaned up according to the test lifecycle.

In return, tests require a Docker daemon, have longer startup times, and consume more CI resources.

Example using Testcontainers' Kafka module:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
class OrderKafkaContainerTest {

    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(
            DockerImageName.parse("apache/kafka-native:3.8.0")
        );

    @DynamicPropertySource
    static void kafkaProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers
        );
    }

    @Test
    void contextConnectsToKafkaContainer() {
        // Spring context uses the container's bootstrap server.
    }
}
~~~

The image tag is illustrative. Choose a specific tag supported by the Testcontainers version in use, pin the digest if CI policy requires it, and prefer alignment with production. Do not use floating tags like `latest` because tests could change behavior without any code commit.

`@Container static` starts a single container shared across the test class. Non-static fields typically create a container per test method, suited when strong isolation is needed at the cost of extra runtime.

### Supplying Bootstrap Servers to Spring Boot

`@DynamicPropertySource` registers dynamic properties before the Spring context creates beans. As a result, `KafkaTemplate`, `ConsumerFactory`, `KafkaAdmin`, and listener containers all use the running broker.

Do not hardcode `localhost:9092` in test `application.yml`. Ports are dynamically mapped by Docker; the address returned by `getBootstrapServers()` is the right endpoint from the test JVM.

### Creating Topics Explicitly

In tests, topics can be created using `KafkaAdmin` and `NewTopic`:

~~~java
import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.kafka.config.TopicBuilder;

@TestConfiguration
class KafkaTestTopics {

    @Bean
    NewTopic ordersEventsTopic() {
        return TopicBuilder.name("orders.events")
            .partitions(3)
            .replicas(1)
            .build();
    }
}
~~~

Include `KafkaTestTopics` in the test context using `@Import(KafkaTestTopics.class)` or place it as a nested `@TestConfiguration` in the test class. The container example only has one broker, so the replication factor must be 1. Do not set RF=3 on a single broker and expect the test to verify production-like replication. If you need to test ISR, leader election, or broker failures, spin up a dedicated multi-broker cluster for that suite.

## 5. Testing Producers and Consumers Through a Real Broker

A producer/consumer test should prove that the record was stored by the broker and that the consumer reads the required key, value, headers, partition, or timestamp.

Example using `KafkaTemplate` and `KafkaConsumer` directly:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.List;
import java.util.Properties;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.consumer.Consumer;
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.kafka.core.KafkaTemplate;

class OrderProducerConsumerTest extends OrderKafkaContainerTest {

    private static final String TOPIC = "orders.events";

    @Autowired
    KafkaTemplate<String, String> kafkaTemplate;

    @Test
    void publishesRecordThatCanBeConsumed() throws Exception {
        String groupId = "test-" + UUID.randomUUID();
        Properties properties = new Properties();
        properties.put(
            ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
            kafka.getBootstrapServers()
        );
        properties.put(ConsumerConfig.GROUP_ID_CONFIG, groupId);
        properties.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
        properties.put(
            ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName()
        );
        properties.put(
            ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName()
        );
        properties.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");

        try (Consumer<String, String> consumer =
                 new KafkaConsumer<>(properties)) {
            consumer.subscribe(List.of(TOPIC));
            long assignmentDeadline = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(10);
            while (consumer.assignment().isEmpty()
                    && System.nanoTime() < assignmentDeadline) {
                consumer.poll(Duration.ofMillis(100));
            }
            assertThat(consumer.assignment()).isNotEmpty();

            kafkaTemplate.send(TOPIC, "order-1001", "{\"status\":\"NEW\"}")
                .get(10, TimeUnit.SECONDS);

            ConsumerRecord<String, String> received = null;
            long deadline = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(10);

            while (received == null && System.nanoTime() < deadline) {
                var records = consumer.poll(Duration.ofMillis(200));
                for (ConsumerRecord<String, String> record : records) {
                    if ("order-1001".equals(record.key())) {
                        received = record;
                        break;
                    }
                }
            }

            assertThat(received).isNotNull();
            assertThat(received.value()).contains("\"NEW\"");
        }
    }
}
~~~

This is an example of manual consumer lifecycle management; in a real project you can extract fixtures and topic configuration into a base test class or `@TestConfiguration`. When using a Spring context, ensure the test class properly inherits/configures the container as shown and does not accidentally start a second container.

When testing the application's own listener, prefer sending via `KafkaTemplate` and verifying side effects in the service/repository or a test probe. This covers both Spring's listener container and message converters.

### Testing Keys and Partitions

- Two records with the same key route to the same partition under the same topic configuration.
- Consumers observe record order per partition.
- Key serializers do not alter key values unexpectedly.
- Null keys or empty keys are handled per the defined policy.

Do not assert global ordering across multiple partitions. Kafka only guarantees ordering within a single partition.

## 6. Testing Spring Kafka Listeners and Containers

A listener has many settings that affect behavior:

- `group.id`, `client.id`, and concurrency.
- Manual/record/batch acknowledgment modes.
- `ackAfterHandle`, `ackOnError`, and commit behavior.
- Deserializers, message converters, and type headers.
- Error handlers, retries, backoff, and DLT recoverers.
- Pause/resume, poll timeout, and max poll interval.
- Transaction managers and isolation levels.

Integration tests should start a real Spring context to verify that beans are wired as in production.

### Testing That Listeners Do Not Commit on Processing Failure

Design a test so the service throws an exception on the first attempt and succeeds on a subsequent attempt. Then verify that retries happen the expected number of times, offsets are committed only according to desired semantics, and no record is lost.

Do not only verify method invocation counts. If at-least-once is required, inspect side effects and records after retry; if idempotency is required, send the same event multiple times and confirm the business outcome is applied only once.

### Testing Batch Listeners

For batch listeners, test a failing record located in the middle of a batch:

- Does the error handler retry just that record or the entire batch?
- How are offsets committed for records before/after the failing record?
- Is `BatchListenerFailedException` or an equivalent mechanism used properly?
- Does the failing record go to the DLT with the required metadata?

Behavior depends on the Spring Kafka version, acknowledgment mode, and error handler. Tests must match the actual configuration.

## 7. Testing Retries, Backoff, and Dead Letter Topics

A retry test should check both eventual success and terminal failure paths:

1. Send a valid record.
2. Send a record that causes the handler to fail transiently.
3. Verify the retry count and backoff intervals fall within allowed bounds.
4. Verify the record is eventually processed or moved to the DLT per policy.
5. Verify headers contain required exception/retry information.
6. Verify the DLT record preserves key, value, and correlation ID.

Do not use long fixed sleeps to wait for retries. Use Awaitility or polling with a deadline:

~~~java
await()
    .atMost(Duration.ofSeconds(15))
    .untilAsserted(() ->
        assertThat(deadLetterProbe.received())
            .extracting(ConsumerRecord::key)
            .contains("order-poison")
    );
~~~

`await()` in the example is Awaitility's API; add the corresponding test dependency if the project does not already have it. Set a timeout large enough for CI without turning the test into an infinite wait.

Verify the DLT:

- Topic name matches the naming policy.
- Record is written to the right partition/key.
- Retry count, original topic/partition/offset, and exception metadata headers are present when configured.
- The application's ACLs allow publishing to the DLT.
- DLT consumers can deserialize the failing payload or store raw bytes for investigation.
- There is no infinite DLT-to-main loop.

## 8. Testing Transactions and Processing Guarantees

For producer transactions, verify that a consumer configured with `read_committed` sees only records belonging to committed transactions.

Scenarios to include:

- Transaction commit: output records appear.
- Transaction abort: output records do not appear under `read_committed`.
- Producer fencing: an old producer cannot keep writing after being replaced by a new producer with the same transactional identity.
- Consume-transform-produce: outputs and input offsets are committed in the same transaction when using Kafka Streams EOS or an appropriate transactional consume-process-produce pattern.

Do not infer end-to-end exactly-once just because a producer transaction test passes. Side effects in databases or HTTP APIs require idempotency, outbox/inbox, or separate transaction coordination.

Transaction tests should use a broker version/config compatible with production, appropriate topics, and a consumer with `isolation.level=read_committed`. A single broker can verify many transaction semantics, but does not verify fault tolerance across multi-broker replication factors.

## 9. Testing Schemas and Serialization

**Unit/compatibility tests** should verify:

- Avro/JSON/Protobuf objects serialize and deserialize properly.
- Default fields, nullability, enums, and logical types are accurate.
- Schema evolution is compatible per policy.
- Subject naming strategy is correct.
- Message keys and values use the right serializers.

**Integration tests with Schema Registry** should verify:

- Serializers register or look up schemas under the right subject.
- Consumers can resolve schema IDs.
- Schema references are handled.
- Compatibility mode rejects incompatible schemas.
- Records written with older versions still decode properly.

Testcontainers Kafka does not provide Schema Registry automatically. If the application uses Confluent Schema Registry or another registry, start an additional compatible container/service or use a dedicated test registry. Pin the image version and configure auth/TLS if testing security contracts.

Do not mock Schema Registry in your only test and conclude the wire format works. Records carrying schema IDs in payloads require a matching registry for consumers to decode them.

## 10. Testing Consumer Groups, Rebalances, and Concurrency

Tests should include:

- One consumer reading multiple partitions.
- Multiple consumers in the same group sharing partitions.
- A new consumer joining and triggering a rebalance.
- A consumer leaving the group or missing heartbeats.
- Listener concurrency exceeding the number of partitions.
- Partitions being revoked/assigned while listeners finish in-flight work per policy.
- Offset commits and record processing during a rebalance.

Use multiple consumer instances with a shared group ID to test assignment. Use `ConsumerRebalanceListener` or Spring application events to observe partition assignment/revocation when needed.

Do not assume concurrency higher than the partition count scales throughput linearly. A consumer group cannot have more active partition-owning consumers than partitions; excess consumers remain idle.

For rebalance tests, use Awaitility to wait for assignments to stabilize and check partition ownership. Avoid asserting exact millisecond rebalance durations because CI load varies.

## 11. Testing AdminClient and Topic Configuration

Provisioning tests should verify:

- Topics are created with the expected partition count.
- Replication factor matches the environment.
- `cleanup.policy`, `retention.ms`, `retention.bytes`, `min.insync.replicas`, and `max.message.bytes` are applied.
- Already-existing topics are handled idempotently.
- ACL/authorization errors are reported clearly.

Example inspecting metadata with AdminClient:

~~~java
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import org.apache.kafka.clients.admin.Admin;
import org.apache.kafka.clients.admin.AdminClientConfig;

try (Admin admin = Admin.create(Map.of(
        AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG,
        kafka.getBootstrapServers()))) {
    var description = admin.describeTopics(
        List.of("orders.events")
    ).allTopicNames().get(10, TimeUnit.SECONDS);

    assertThat(description.get("orders.events").partitions())
        .hasSize(3);
}
~~~

The `describeTopics` API may return slightly different `KafkaFuture`/map methods depending on the Kafka client version. Use the API matching your project's dependency and wait on futures with a finite timeout.

## 12. Security Testing

Embedded brokers suit logic and listener tests, but do not fully represent production TLS/SASL/ACL setups. For security integration:

- Start a broker/container with the corresponding listeners and SASL mechanisms.
- Use test certificates or credentials with no access to real data.
- Test both successful and failed handshakes.
- Verify principals only have required permissions.
- Verify producers cannot write to out-of-scope topics.
- Verify consumers cannot read forbidden groups/topics.
- Verify secrets are not printed in logs or exception messages.

Do not place production private keys, real passwords, or long-lived tokens in test fixtures. Generate temporary credentials in CI and delete them after tests.

A good security test has both positive and negative assertions: valid clients perform required operations, while clients lacking ACLs are rejected.

## 13. Testcontainers for Multiple Services

When a pipeline uses Kafka alongside a database and Schema Registry, Testcontainers can create a production-like integration environment:

~~~mermaid
flowchart LR
    TEST["JUnit test"] --> APP["Spring Boot app"]
    APP --> KAFKA["Kafka container"]
    APP --> SCHEMA["Schema Registry container"]
    CONNECT["Connect worker container"] --> KAFKA
    CONNECT --> DB["Database container"]
    APP --> DB
~~~

Organize containers using `@Container` or container composition matching the test lifecycle. Use a shared Docker network when services call each other via internal aliases; do not construct hostnames/ports manually before containers start.

A multi-container integration test should verify:

- Kafka is ready before the app or Connect starts.
- Schema Registry connects to the right Kafka cluster or storage backend per configuration.
- The database has the required schemas, tables, replication slots, or log retention.
- Connect plugins are installed and connector tasks transition to RUNNING.
- Producers/consumers can serialize/deserialize and read/write.
- Test data is cleaned up or uses separate namespaces to prevent test-order dependencies.

Do not start the full stack for every test. Split suites into groups so CI runtime and resource usage stay manageable.

## 14. Comparing Embedded Kafka and Testcontainers

| Criterion | Embedded Kafka | Testcontainers Kafka |
|---|---|---|
| Startup | Inside the test JVM | Docker container |
| Speed | Usually faster | Slower due to container pull/start |
| Docker | Not required | Requires Docker or compatible runtime |
| Network/port mapping | Local embedded model | Closer to how clients connect to external brokers |
| Broker version | Coupled to Spring Kafka dependency | Select a specific Kafka image |
| Multiple services | Limited; must set up manually | Convenient multi-container composition |
| TLS/SASL/ACL | Configurable, though not the default goal | Better suited for security integration tests |
| Multi-broker/failure tests | Possible but complex | Possible to build clusters, resource-intensive |
| Environment cleanup | Follows Spring context lifecycle | Containers cleaned up by lifecycle |
| Best suited for | Listeners, producers, consumers, and Spring wiring | Protocols, broker configs, networking, and service integration |

Neither option automatically proves production readiness. Single-broker Testcontainers still does not verify replica failover, ISR, or rack awareness of a multi-broker cluster.

## 15. Organizing Test Suites in CI

A CI pipeline can be split into:

1. Unit tests running on every commit.
2. Embedded Kafka tests running with the fast integration suite.
3. Testcontainers Kafka running on runners with Docker.
4. Schema/Connect/DB contract suites running when relevant dependencies change.
5. Performance, multi-broker, and chaos tests running on a schedule or before major releases.

### Maven Surefire/Failsafe Configuration

By Maven convention, unit tests usually run via Surefire; integration tests can use Failsafe with `*IT` class names. Example:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>${maven-failsafe-plugin.version}</version>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

The plugin version must be pinned per your project's Maven/build policy. Run the integration suite with:

~~~bash
mvn verify
~~~

If CI splits stages, ensure `verify` runs after `integration-test` so Failsafe aggregates results and fails the build when integration tests fail.

### What CI Needs Prepared

- Docker daemon available for Testcontainers.
- Permissions to pull images from the registry.
- Sensible image/dependency caching to reduce runtime.
- CPU/RAM limits and startup timeouts.
- Dynamically mapped ports; no hardcoded shared ports.
- Test reports and container logs archived on failure.
- Temporary test credentials; no production secrets.
- Parallel execution must not share conflicting topics or group IDs.

When running tests in parallel, make topic and group IDs unique per test run or test class. Never allow two tests to reset the same consumer group or delete a topic another test is actively using.

## 16. Avoiding Flaky Tests

| Cause | Mitigation |
|---|---|
| Sending records before consumer subscribes/assigns | Initialize consumer, poll until assignment is ready, then send |
| Consumer group uses stale offsets | Use a dedicated group ID and explicit reset policy |
| Waiting with `Thread.sleep()` | Use Awaitility, latches, or polling with a deadline |
| Unstable auto-created topics | Create topics explicitly via AdminClient/KafkaAdmin |
| Tests sharing a topic | Use unique topic namespaces or controlled cleanup |
| Container not ready | Use proper wait strategies and startup timeouts |
| Fixed port already in use | Use dynamic bootstrap servers and port mapping |
| Tests depend on execution order | Each test prepares its own data and state |
| Assertions only check `send()` | Verify records are actually consumed or side effects complete |
| Timeouts too short in CI | Pick environment-appropriate deadlines and log state on timeout |

Do not increase timeouts indefinitely to mask bugs. When a test times out, capture topic, partition, group, offset, container logs, and listener errors for diagnosis.

## 17. Test Data and Cleanup

Kafka has no operation to delete a specific record from a topic. Therefore, test data should use dedicated namespaces:

- Topics scoped to the test class or UUID.
- Keys prefixed by test run.
- Dedicated consumer group IDs.
- Dedicated database schemas/tables or transaction rollbacks where appropriate.
- Cleaning up topics/containers after the suite instead of trying to delete individual records per test.

If using fixed topics to reduce startup cost, tests must control offsets and correlation IDs. Avoid asserting "the first record" when a topic might contain records from an earlier run.

For listeners writing to a database, inspect the database only after confirming the transaction has committed. Use Awaitility to wait for final state rather than assuming synchronous listener completion when `KafkaTemplate.send()` returns.

## 18. Testing Failure and Recovery

A production-like suite should include scenarios such as:

- Broker container restarts while a consumer is reading.
- Producer retries when a broker is temporarily unavailable.
- Consumer stops mid-processing and restarts.
- Rebalance when instances join or leave the group.
- DLT unavailable or DLT publish rejected.
- Schema Registry temporarily unavailable.
- Connect task restarts and resumes source offsets.
- Kafka Streams restores state from changelogs.
- Topic retention expires or consumer lag exceeds retention.

These tests may require multiple brokers, network fault injection, or a staging environment. Do not cram all of them into a unit/integration suite running on every commit.

When testing broker failures, measure:

- Detection and recovery time.
- Produce/consume error rates.
- Consumer lag and catch-up duration.
- Partition leader/ISR after recovery.
- Duplicates/missing records against business invariants.
- Actual RPO/RTO compared against targets.

## 19. Tool Selection and Test Review Checklist

### Before Writing Tests

- [ ] Identify the behavior to prove and the appropriate test layer.
- [ ] Choose Embedded Kafka or Testcontainers based on dependencies.
- [ ] Pin Spring Kafka, Kafka client, Testcontainers, and broker image versions.
- [ ] Define test topics, partitions, group IDs, and retention.
- [ ] Decide whether the test requires a single broker or multiple brokers.
- [ ] Create test data with correlation IDs and a cleanup strategy.

### While Writing Tests

- [ ] Configure bootstrap servers dynamically.
- [ ] Create topics explicitly when needed.
- [ ] Do not use `Thread.sleep()` as the primary synchronization mechanism.
- [ ] Wait for outcomes with finite timeouts.
- [ ] Verify keys, values, headers, partitions, and required side effects.
- [ ] Verify retry, DLT, offset, and transaction semantics.
- [ ] Close consumers, producers, and containers per lifecycle.

### Before Merging

- [ ] Unit and integration suites run reliably across multiple runs.
- [ ] Testcontainers tests run cleanly on CI runners.
- [ ] Tests do not depend on execution order or leftover data.
- [ ] Logs and reports contain sufficient diagnostic detail.
- [ ] Security tests contain no production secrets.
- [ ] Single-broker limitations are documented clearly.

## 20. Self-Check Exercises

1. How does Embedded Kafka differ from Testcontainers Kafka in lifecycle and networking?
2. When do unit tests not need to start a broker?
3. Why must `@DynamicPropertySource` be used for a container's bootstrap server?
4. Why can't a single broker test replication factor 3?
5. How do you test a Spring `@KafkaListener`?
6. What else must be verified beyond `KafkaTemplate.send()` completing?
7. How do you test retries, DLT, and offset commits?
8. Why does Schema Registry need to be tested separately alongside the broker?
9. How do you prevent consumers from accidentally reading records from an earlier test run?
10. When are multi-broker or production-like failure tests needed?

## Conclusion

Embedded Kafka and Testcontainers are complementary tools for testing Java/Spring Kafka applications. Embedded Kafka fits fast tests for Spring wiring, listeners, producers, and consumers. Testcontainers fits tests needing a containerized broker, more realistic networking, pinned image versions, and multi-service coordination.

Choose tools according to the behavior you need to prove. Keep pure Java unit tests fast; use integration tests to verify brokers, listeners, serialization, retries, DLTs, transactions, and offsets; use contract/E2E tests to verify Schema Registry, Connect, Streams, and downstream systems. A reliable suite requires dynamic bootstrap servers, dedicated topics/groups, timeout-bounded async waits, isolated test data, and stable execution in CI. For replication, security, performance, and broker failures, use a multi-broker production-like environment instead of extrapolating from a single embedded broker or container.