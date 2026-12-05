# Topic Testing

A Kafka topic is where producers send records and consumers read them. A topic has a name, a partition count, a replication factor, and its own storage configurations. Topic testing must verify both the broker structure and the actual behavior of producers and consumers: whether the topic exists, records are written properly, keys are routed accurately, payloads deserialize properly, and consumers process according to the designed semantics.

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events can be externalized to Kafka through the corresponding integration. Testing needs to go through the exact mapping path from an event or logical target to a physical topic. Checking annotations alone or mocking producer calls does not prove that the record was received by the broker or readable by consumers.

## 1. Identifying what to test

A topic has many aspects. Before writing tests, identify the contract and the properties that need to be verified:

| Scope | What to verify |
|---|---|
| Topic lifecycle | The topic is created, exists, and can be described |
| Topic configuration | Partitions, replication, retention, cleanup policy, and critical configs |
| Producer | Records are sent to the right topic, key, value, and headers |
| Consumer | Consumer group receives records and deserializes them properly |
| Partitioning | Keys are mapped to partitions as expected |
| Ordering | Records with the same key preserve order within the same partition |
| Delivery | Acknowledgement, retry, redelivery, and offsets work properly |
| Schema | Payloads are compatible with the contract and consumers |
| Failure handling | Broker unavailable, serialization failure, timeout, and dead-letter |
| Externalization | Spring Modulith target maps to the right topic and publication lifecycle is tracked |

Not every test needs to check every configuration. Choose the attributes that directly affect the contract or SLA. For example, partitioning tests matter when per-aggregate ordering is required; retention tests matter when consumers need to replay within a defined window.

## 2. Using a dedicated broker per test suite

Integration tests should use an isolated broker, typically via Testcontainers. A dedicated broker prevents tests from depending on topics, offsets, or consumer groups from development or production environments.

An illustrative Spring Boot test configuration:

~~~java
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
class StockReservedTopicIT {

    @Container
    static final KafkaContainer KAFKA =
        new KafkaContainer(
            DockerImageName.parse("apache/kafka-native:3.8.0")
        );

    @DynamicPropertySource
    static void kafkaProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.kafka.bootstrap-servers",
            KAFKA::getBootstrapServers
        );
    }

    @Test
    void applicationContextStartsWithTestBroker() {
        // Spring context uses the Testcontainers broker.
    }
}
~~~

This example uses Testcontainers Kafka and Spring Boot. The package, image, and constructor of KafkaContainer may differ by Testcontainers version; use the API matching your selected dependency and pin the image version explicitly. Testcontainers requires Docker or a compatible container runtime.

Use a static container per test class or suite to avoid starting a broker for each test method. If tests run in parallel, each test should have its own topic and consumer group or use a unique namespace to avoid reading each other's records.

Do not point integration tests at production Kafka or a shared cluster with important data. Tests that create/delete topics, change configs, or reset offsets can affect other consumers.

## 3. Creating topics and verifying topic existence

Topics can be created via a NewTopic bean through KafkaAdmin or created directly using AdminClient in tests. If the application manages topics with beans, tests should verify that this exact configuration is applied on the broker.

Example topic declaration:

~~~java
@Bean
NewTopic stockReservedTopic() {
    return TopicBuilder.name("inventory.stock-reserved.v1")
        .partitions(3)
        .replicas(1)
        .build();
}
~~~

This example uses Spring Kafka. KafkaAdmin may create topics from NewTopic beans at application startup, depending on admin configuration and version behavior. Do not assume a topic was created merely because the bean exists; query the broker to verify.

You can use AdminClient to describe a topic:

~~~java
try (Admin admin = Admin.create(
        Map.of(
            AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG,
            bootstrapServers
        ))) {

    admin.createTopics(List.of(
        new NewTopic("inventory.stock-reserved.v1", 3, (short) 1)
    )).all().get(10, TimeUnit.SECONDS);

    Map<String, TopicDescription> topics =
        admin.describeTopics(
            List.of("inventory.stock-reserved.v1")
        ).allTopicNames().get(10, TimeUnit.SECONDS);

    TopicDescription description =
        topics.get("inventory.stock-reserved.v1");

    assertThat(description.partitions()).hasSize(3);
}
~~~

This is a Kafka Admin API example. If the topic already exists, createTopics may throw TopicExistsException; tests can handle that case or create uniquely named topics per test. Do not swallow all exceptions, because permission, configuration, or broker errors must still fail the test.

## 4. Verifying partitions and replication factor

Partition count affects consumer group parallelism and how records are distributed. Tests should verify the actual partition count rather than only checking properties in application config.

Points to verify:

- The topic has the exact partition count specified by the contract.
- Valid partition IDs fall within 0 to partition count minus 1.
- Records with the same key are routed according to the configured partitioner.
- A consumer group can process in parallel up to the number of assigned partitions.
- Increasing partitions can alter key-to-partition mapping and must be treated as an operational change.

Replication factor determines how many replicas each partition has. A single test broker typically only supports a replication factor of 1. You cannot use a single broker to prove failover behavior or a replication factor greater than 1. To test ISR, leader election, or broker failure, you need a multi-broker test cluster with matching replica configuration.

If the test environment only has one broker, test a replication factor compatible with that broker and move HA checks into a separate suite.

## 5. Verifying topic configuration

A topic may have configs that directly affect resilience:

| Config | Meaning | How to verify |
|---|---|---|
| retention.ms | Record retention duration | Describe topic config |
| retention.bytes | Retained storage size limit | Describe topic config |
| cleanup.policy | delete, compact, or combined | Verify config value |
| min.insync.replicas | Minimum replicas in ISR for the matching acknowledgement level | Verify alongside replication factor |
| segment.bytes | Log segment size | Verify if the application depends on it |
| max.message.bytes | Maximum record size accepted by the topic | Verify payload limit |

Example reading topic config with AdminClient:

~~~java
ConfigResource resource = new ConfigResource(
    ConfigResource.Type.TOPIC,
    topicName
);

Config config = admin.describeConfigs(
    List.of(resource)
).all().get(10, TimeUnit.SECONDS).get(resource);

ConfigEntry retention = config.get("retention.ms");
assertThat(Long.parseLong(retention.value()))
    .isEqualTo(expectedRetentionMs);
~~~

Some configs may be inherited from broker defaults and not appear as topic-level overrides. When checking, distinguish effective configuration from configuration set directly on the topic. If the contract requires an effective value, read broker defaults or the appropriate API/configuration as well.

Do not test that records are deleted immediately after a short retention period using a fixed sleep. Kafka deletes segments periodically based on log retention conditions; checking the config is usually far more stable. If you need to test cleanup behavior, use a dedicated test with controlled timing, segments, and log cleaner settings.

## 6. Testing producer record publishing

Producer tests must verify that the broker actually receives the record. With Spring Kafka, KafkaTemplate.send() returns an asynchronous result; awaiting the future allows the test to inspect metadata from the broker.

~~~java
@Test
void publishesRecordToExpectedTopic() throws Exception {
    StockReserved event = sampleStockReserved();

    SendResult<String, StockReserved> result =
        kafkaTemplate.send(
            "inventory.stock-reserved.v1",
            event.reservationId().toString(),
            event
        ).get(10, TimeUnit.SECONDS);

    assertThat(result.getRecordMetadata().topic())
        .isEqualTo("inventory.stock-reserved.v1");
    assertThat(result.getRecordMetadata().partition())
        .isBetween(0, 2);
    assertThat(result.getRecordMetadata().offset())
        .isGreaterThanOrEqualTo(0);
}
~~~

This example uses Spring Kafka 3.x, where send returns a CompletableFuture. Return types and overloads may differ in older versions. The test must configure key/value serializers matching the real application.

A successful send result confirms that the broker acknowledged the record under the producer configuration. It does not prove that a consumer processed the business logic. These two conditions must be verified separately.

With an asynchronous producer, the test must wait for the future or callback to complete. Do not merely verify that KafkaTemplate.send() was called, because serialization errors, timeouts, or broker rejections can occur after the call.

## 7. Verifying key and partition routing

Kafka commonly uses keys to route records to partitions. If events for the same aggregate must preserve order, tests must verify that the same key goes to the same partition under the active partitioner.

Example:

~~~java
@Test
void recordsWithSameAggregateKeyUseSamePartition() throws Exception {
    String key = "reservation-100";

    RecordMetadata first = kafkaTemplate.send(
        topic, key, eventAtVersion(1)
    ).get(10, TimeUnit.SECONDS).getRecordMetadata();

    RecordMetadata second = kafkaTemplate.send(
        topic, key, eventAtVersion(2)
    ).get(10, TimeUnit.SECONDS).getRecordMetadata();

    assertThat(second.partition()).isEqualTo(first.partition());
    assertThat(second.offset()).isGreaterThan(first.offset());
}
~~~

This example assumes both records are sent to the same topic with the same producer configuration. Do not assert that offsets across different partitions can be compared to infer global ordering. Kafka guarantees ordering within a single partition.

If using a custom partitioner, tests must verify the actual rules of that partitioner. When partition count increases, the same key may map to a different partition than before; do not hardcode a fixed partition ID in tests if the contract only requires the same key to stay on the same partition under the same configuration.

## 8. Testing consumer record consumption

Consumer integration tests need to verify that records are received and converted to the expected type. With KafkaListener, you can push received records into a test queue or assert durable side effects of the consumer.

Example listener putting received events into a queue:

~~~java
@Component
class TestStockReservedListener {

    private final BlockingQueue<StockReserved> received =
        new LinkedBlockingQueue<>();

    @KafkaListener(
        topics = "${test.stock-topic}",
        groupId = "${test.consumer-group}"
    )
    void on(StockReserved event) {
        received.add(event);
    }

    StockReserved awaitEvent(Duration timeout)
            throws InterruptedException {
        return received.poll(timeout.toMillis(), TimeUnit.MILLISECONDS);
    }
}
~~~

A test can send a record and wait:

~~~java
@Test
void consumerReceivesDeserializedEvent() throws Exception {
    StockReserved expected = sampleStockReserved();

    kafkaTemplate.send(topic, expected.reservationId().toString(), expected)
        .get(10, TimeUnit.SECONDS);

    StockReserved actual =
        listener.awaitEvent(Duration.ofSeconds(10));

    assertThat(actual).isEqualTo(expected);
}
~~~

This example requires configuring the test listener bean, topic property, and appropriate JSON deserializer. In production-like tests, verify consumer side effects in the database rather than only checking an in-memory event-receiving queue.

Use a dedicated consumer group per test or suite. Reusing an old group ID and offset may cause a consumer to start at an unintended position or receive records from a prior test.

## 9. Verifying consumer groups and offsets

A consumer group determines how instances share partitions and maintain offsets. Scenarios to verify:

- Two instances in the same group split partitions instead of each instance receiving all records.
- Two independent groups can both read the same topic.
- A new consumer starts from the offset defined by auto.offset.reset when no committed offset exists.
- After successful processing, offsets are committed according to the acknowledgement policy.
- When a process stops before committing, records may be redelivered.
- Rebalancing does not lose durably stored data.

Do not share one fixed group ID across multiple parallel tests. Use a unique suffix or per-test group configuration to avoid offsets and partition assignments interfering with one another.

When testing redelivery, intentionally create a window between business processing and offset commit. Verify that inbox/idempotency prevents duplicate side effects. Do not only check that the listener was called twice; what matters is that the final business state reflects only a single processing.

## 10. Verifying serialization and headers

Topics store bytes, so producers and consumers must agree on serializers/deserializers. Payload testing should cover:

- Field names and types per contract.
- ISO-8601 timestamps or epochs with defined units.
- Decimals and currencies in exact representations.
- Enums and nullable fields.
- Event type and schema version if a topic carries multiple event types.
- Event ID, correlation ID, and trace context if required.

Beyond the value, verify Kafka headers:

- Content type or schema identifier.
- Event type/version.
- Correlation ID and causation ID.
- W3C traceparent/tracestate when tracing is enabled.
- Routing headers used by the integration.

Do not let headers carry secrets or sensitive payloads. Tests should verify headers are injected/extracted properly without depending on header order unless the contract requires it.

If using Schema Registry, verify schema registration, compatibility mode, and that consumers can read payloads under published schema versions. Tests that only deserialize with the same Java class on both producer and consumer can miss compatibility issues with systems in other languages.

## 11. Verifying retention and compaction

Retention and compaction affect replay capability:

- With cleanup policy delete, records are kept according to retention time/size and then become eligible for deletion.
- With cleanup policy compact, Kafka keeps the latest value per key during compaction.
- With compact,delete, both compaction and retention can take effect according to configuration.

Checking config with AdminClient is a fast, stable way to verify the contract. If you need to verify behavior, understand that compaction is a background task and does not run immediately after sending records. Tests must configure appropriate segment/cleanup settings, wait for observable conditions, and use a finite timeout.

Tombstones with a null value have special meaning in compacted topics. Tests must verify that consumers interpret tombstones as state deletions per contract, rather than treating them as empty JSON payloads or deserialization errors.

Do not treat a compacted topic as a complete historical event store. If you need to replay every change, use a topic/log with appropriate retention or a separate archive/event store.

## 12. Testing Spring Modulith externalization to a topic

With Spring Modulith, events can use @Externalized to declare a logical target:

~~~java
@Externalized("inventory.stock-reserved.v1")
public record StockReserved(
    UUID eventId,
    UUID reservationId,
    int quantity,
    Instant occurredAt
) {}
~~~

The target in the annotation is a logical externalization identifier. The active integration determines how the target maps to a physical topic. Do not assume @Externalized automatically creates the Kafka topic or configures the broker.

An end-to-end integration test should:

1. Publish the event inside a business transaction.
2. Commit the transaction.
3. Verify the externalization listener is invoked according to configuration.
4. Verify the target is mapped to the right topic.
5. Read the record from the broker and verify key, payload, and headers.
6. Verify the publication lifecycle under the adapter's acknowledgement semantics.
7. Simulate a send failure to verify the publication remains recoverable.
8. Resubmit the publication and verify the consumer handles redelivery idempotently.

The Event Publication Registry tracks publications to application-side listeners. It is not a Kafka consumer offset and does not prove downstream consumers have completed business processing. Tests must separate broker acknowledgement, publication completion, and consumer processing.

## 13. Testing missing or misconfigured topics

Failures to actively induce:

- Producer sends to a non-existent topic when auto topic creation is disabled on the broker.
- Producer lacks permission to write to the topic.
- Consumer lacks permission to read the topic or join the group.
- Topic has a lower partition count than expected by configuration.
- Value serializer is incompatible with consumer deserializer.
- Message exceeds max.message.bytes.
- Topic retention or cleanup policy fails to meet replay requirements.

Expected outcomes depend on policy: the producer receives a clear error, listener publications are not falsely marked complete, consumers do not silently drop records, and the system emits appropriate metrics/alerts.

If the broker auto-creates topics, tests might accidentally pass with a topic created using wrong default partitions/configs. In tests verifying topic provisioning, disable auto topic creation or verify the actual config once the topic appears.

## 14. Testing retry and dead-letter

When a consumer fails to process a record, test the retry and dead-letter policy:

- Transient errors are retried with backoff.
- Permanent errors or exhausted retries are routed to the DLT per policy.
- DLT records preserve keys, payloads, required headers, and source metadata.
- The original record's offset is committed only after the DLT write succeeds.
- Replaying from the DLT preserves the event ID and does not cause duplicate side effects.
- Retry topics do not break ordering if business logic requires per-key ordering.

You can test the DLT using a dedicated consumer group and waiting for a record with the expected event ID. Do not merely check that the recoverer method was called; verify the broker actually stored the failed record.

## 15. Isolating tests and cleaning up topics

Topic tests often fail intermittently when sharing topic names or group IDs. Some principles:

- Use topic names namespaced by test suite or test case.
- Use dedicated consumer groups.
- Only create topics in a dedicated test broker.
- Clean up resources after tests when needed, without deleting shared topics before other consumers finish.
- Do not rely on test execution order.
- Set finite timeouts on send, receive, and AdminClient calls.
- Wait for specific conditions instead of fixed Thread.sleep().
- Retain broker logs and record metadata when tests fail.

If tests run in parallel, you can create a topic once per suite and partition by test ID. Avoid creating excessive unnecessary topics because brokers incur metadata and partition overhead.

## 16. Interpreting results when topic tests fail

When a test fails, categorize by stage:

| Symptom | Possible cause | Where to check |
|---|---|---|
| Topic not found | Topic not provisioned or wrong name | AdminClient, KafkaAdmin, target mapping |
| Send timeout | Broker not ready, metadata, or network failure | Bootstrap servers, broker logs, producer future |
| SerializationException | Serializer or payload mismatch | Producer config, schema, DTO |
| Consumer receives no records | Group offset, subscription, deserializer, or listener error | Consumer logs, group ID, topic/partition |
| Wrong partition | Key or partitioner differs from expectation | Producer key, partition count, custom partitioner |
| Record processed multiple times | Offset commit, retry, or consumer restart | Inbox, idempotency, acknowledgement |
| Flaky retention test | Cleanup is a background task | Topic config, segments, and log cleaner |
| AuthorizationException | ACL or credentials lack permission | Principal and topic/group ACLs |

Read the root exception and record metadata before increasing timeouts. A consumer test not receiving records may be caused by the offset sitting at the end of the log or the group having committed offsets from an earlier test, not necessarily a producer send failure.

## 17. Testing in CI

CI needs to run broker tests with a version compatible with production. Control:

- Docker/container runtime is available with sufficient resources.
- Broker image version is pinned.
- Topics and groups are created in isolation.
- Ports and bootstrap endpoints come dynamically from the container, never hardcoded.
- Tests have CI-appropriate timeouts.
- Containers are shut down after the suite.
- Parallel tests do not accidentally share topics or offsets.
- Broker logs and test reports are archived on failure.

If the CI environment does not support Docker, you can use an alternative test broker or a separate test profile, while clearly documenting the limitations. Mock producers/consumers are only appropriate for unit tests; they do not replace integration tests with a real broker for contracts covering topics, partitions, offsets, and acknowledgements.

## 18. Topic testing checklist

Before considering a topic thoroughly tested, confirm:

- The topic is created or provisioned the way the application expects.
- Topic names and mappings from logical targets are accurate.
- Partition count and replication factor fit the test environment.
- Retention, cleanup, message size, and ISR configs are verified.
- Producers receive proper broker acknowledgements and metadata.
- Consumers read records and deserialize according to contract.
- Keys and ordering are tested within a single partition scope.
- Consumer groups and offsets are isolated across tests.
- Headers, event IDs, correlation IDs, and trace contexts are propagated accurately.
- Externalization publication lifecycle is tested separately from consumer offsets.
- Retries, DLT, replay, and idempotency have tests for critical failure cases.
- Tests have timeouts, cleanup, and do not depend on execution order.
- CI uses a compatible broker image and preserves enough logs on failure.

Topic testing must go beyond confirming that a topic exists. By verifying broker configuration, record metadata, partition keys, serialization, consumer offsets, and failure handling against an isolated broker, the development team gains evidence that application events move through Kafka according to contract and can recover when faults occur.
