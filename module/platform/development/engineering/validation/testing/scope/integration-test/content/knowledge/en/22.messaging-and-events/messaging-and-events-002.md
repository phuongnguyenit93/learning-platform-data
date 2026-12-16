# Initializing Topics, Queues, Subscriptions, and Consumer Groups

## 1. Why Must Integration Tests Initialize Messaging Resources Properly?

A learning platform may emit an **EnrollmentCreated** event after a learner enrolls. The learning-entitlement service receives the event, the analytics service receives a copy to update reports, and the notification service sends an email. Components communicate through a broker instead of calling one another directly.

An integration test can pass green even when messaging has not actually been tested:

- The producer sends to a hardcoded topic/queue from a developer environment; CI lacks that resource.
- The consumer listens on the wrong topic or queue, yet the test invokes the handler method directly and still passes.
- Two consumers share the same Kafka group ID, causing one test to receive another test's messages or only one instance to receive records.
- Kafka auto-creates a topic with a single default partition; production requires multiple partitions and different retention.
- A RabbitMQ exchange exists but lacks a binding to the queue, causing messages to be misrouted or dropped.
- The test sends a message and asserts immediately while the consumer has not yet subscribed or committed its offset/ack.
- A previous test leaves behind topics, queues, consumer group offsets, or DLQ entries, causing the next run to read stale data.

**Initializing topics, queues, subscriptions, and consumer groups is part of test design**, not just a broker setup step. Resources must be created before producers/consumers use them, configured to match the contract, isolated per test, and managed alongside the container/application context lifecycle.

This lesson belongs to the **Messaging and Events** chapter of the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module. The module teaches how to design integration tests for real interactions across APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to create stable test suites in CI.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish topics, partitions, queues, exchanges, bindings, subscriptions, and consumer groups by broker.
2. Identify which resources must be declared upfront and which are created when a consumer registers.
3. Initialize appropriate Kafka topics/partitions and consumer groups in integration tests.
4. Initialize RabbitMQ exchanges, queues, bindings, DLQs, and consumers with Spring AMQP.
5. Use Testcontainers and Spring TestContext to supply dynamic broker endpoints.
6. Test real producers/consumers through the broker without calling handlers directly to bypass messaging.
7. Isolate topics, queues, group IDs, offsets, message IDs, and fixtures across parallel tests.
8. Analyze acks, offset commits, retries, duplicate delivery, ordering, and dead-letters.
9. Verify database side effects only after the consumer has processed the message.
10. Structure messaging tests with explicit readiness, timeouts, and cleanup in CI.

## 2. Messaging Vocabulary Differs Across Brokers

Terms like "topic", "queue", "subscription", and "consumer group" are often used interchangeably. They describe different parts of brokers and clients.

| Concept | Kafka | RabbitMQ | General Meaning |
| --- | --- | --- | --- |
| **Topic** | Resource storing partitioned log records | A topic-type exchange receives and routes messages by routing key | Stream/destination name for messages; not identical across both brokers |
| **Partition** | Ordered log segment with its own offsets | No direct equivalent in standard classic queues | Unit of parallelism and ordering in Kafka |
| **Queue** | No queue resource like RabbitMQ; consumers read the log by offset | Buffer holding messages routed into the queue | Where messages wait for consumers in queue models |
| **Exchange** | No equivalent exchange resource | Receives messages and routes via bindings | RabbitMQ's message routing point |
| **Binding** | Not a RabbitMQ-style exchange/queue routing resource | Rule connecting an exchange to a queue via routing key/arguments | Routing rule |
| **Subscription** | Consumer calls `subscribe(topics)` or pattern; subscription is usually client state | Consumer registers to consume from a queue; durable topic subscriptions have distinct semantics in other protocols | Intent/registration to receive messages |
| **Consumer group** | Group of consumers sharing partitions and offsets by group ID | Not the same concept; multiple consumers on one queue compete for messages | Consumption coordination identity/unit |
| **Offset/ack** | Consumer position/committed offset per partition and group | Broker delivery tag + ack/nack/reject per channel | Confirmation of consumption progress |

**Specifically:** A Kafka topic is not a RabbitMQ topic exchange. A Kafka consumer group is not a RabbitMQ queue. In Kafka, each consumer group can independently read the same topic; consumers within the same group split partitions. In RabbitMQ, multiple consumers on the same queue typically compete for messages from that queue.

### Visualizing the Two Models

```mermaid
flowchart LR
    subgraph Kafka
        KP["Producer"] --> KT["Topic"]
        KT --> P0["Partition 0"]
        KT --> P1["Partition 1"]
        P0 --> G1A["Consumer A<br/>Group G1"]
        P1 --> G1B["Consumer B<br/>Group G1"]
        P0 --> G2["Consumer<br/>Group G2"]
        P1 --> G2
    end
    subgraph RabbitMQ
        RP["Producer"] --> EX["Exchange"]
        EX -->|binding key| Q1["Queue A"]
        EX -->|binding key| Q2["Queue B"]
        Q1 --> RC1["Consumer A"]
        Q1 --> RC2["Consumer B<br/>competing"]
        Q2 --> RC3["Consumer C"]
    end
```

The diagram highlights different distribution models: a Kafka group splits partitions; two independent groups can both read the same topic. A RabbitMQ exchange routes messages to queues via bindings; consumers on the same queue typically compete for messages.

## 3. Identify Resources to Create Before Testing

Before writing code, list resources by broker and owner.

### Kafka

- Broker/container and listener endpoint.
- Topic with partition count, replication factor, and appropriate topic configs.
- Producer serializer, key serializer, acks, and delivery settings.
- Consumer `group.id`, subscription topics/pattern, deserializer, and offset reset policy.
- Offset/commit semantics and listener concurrency.
- Retry topic/DLT or error handler if used by the application.
- Message key, event ID, schema/version, and correlation ID.

### RabbitMQ

- Broker/container and credentials/vhost.
- Exchange type (direct, topic, fanout, headers) and durability.
- Queue type/durability/exclusive/auto-delete/arguments.
- Binding from exchange to queue with routing key.
- Consumer registration, ack mode, prefetch, and concurrency.
- Dead-letter exchange/queue, TTL, and retry topology if present.
- Message properties: content type, delivery mode, message ID, correlation ID.

### Resource Ownership Checklist

| Question | Reason |
| --- | --- |
| Does the application or test create the resource? | Avoids duplicate declarations or overriding production config |
| Who deletes the resource? | Container teardown, admin API, or test cleanup |
| Are names unique per test? | Prevents collisions and leftover messages from prior runs |
| Is the consumer ready before publishing? | Avoids missing messages due to not yet subscribing |
| Do tests run in parallel? | Determines resource namespace and group ID |
| How are offsets/acks managed? | Defines when the test may assert side effects |
| Are retry/DLQ in scope? | Requires verifying both topology and final state |

Not every resource must be created per test method. They can be created once per class/container if shared by multiple tests, provided **ownership, isolation, and lifecycle** are clearly defined.

## 4. Kafka: Topics, Partitions, and Consumer Groups

Kafka stores records in topics. A topic has one or more partitions; each partition is an ordered log. Records receive monotonically increasing offsets per partition. Consumer groups use a group ID to coordinate assignment and store committed offsets.

### 4.1. Topics and Partitions

| Property | Impact | What Tests Should Verify |
| --- | --- | --- |
| Topic name | Event stream namespace | Producer/consumer use the same name |
| Partition count | Parallelism and per-partition ordering | Keys route consistently to partitions; concurrency fits |
| Replication factor | Fault tolerance in a cluster | Do not configure RF higher than broker count in single-broker tests |
| `cleanup.policy` | Time/size retention or compaction | Event replay still retains data per contract |
| `retention.ms`/`retention.bytes` | Log retention duration/size | Stale cursors, replay, and test data |
| `min.insync.replicas` | Write condition when producer requires it | Compatible with test cluster |
| `auto.create.topics.enable` | Whether topics auto-create on client access | Do not rely on implicit creation to mask provisioning errors |

**Ordering is only guaranteed within a single partition**, not across the entire topic when multiple partitions exist. If business rules require events for the same enrollment/job to be ordered, producers usually use a stable business key so they land in the same partition.

### 4.2. A Consumer Group Is Not a Topic Resource to Pre-Create

A Kafka consumer group is identified by `group.id`. The broker tracks the group when consumers join and/or commit offsets. In a test, you typically need to:

1. Create the topic/partitions before the consumer operates.
2. Configure a unique or test-controlled `group.id`.
3. Configure `auto.offset.reset` explicitly if the group has no offsets yet.
4. Start the consumer and wait for assignment/readiness.
5. Publish the record.
6. Wait for the listener to process and commit offsets/ack per semantics.

There is no need to pre-create a "consumer group object" with `AdminClient` the way you create a topic. You can query the group/offsets via the Admin API after the consumer joins. If a consumer group persists from a previous test run, committed offsets may prevent the test from reading old records; hence isolated group IDs are crucial.

### 4.3. Subscription Is a Consumer Action

A Kafka consumer registers for topics via `subscribe(...)` or a regex pattern. Spring Kafka typically does this from `@KafkaListener(topics=...)`/container configuration. A subscription is not like a RabbitMQ binding resource. The consumer must start and finish partition assignment before the test emits messages if you want to avoid relying on accidental timing.

## 5. RabbitMQ: Exchanges, Queues, Bindings, and Consumers

RabbitMQ typically requires a topology of exchanges, queues, and bindings:

1. Producer publishes a message to an exchange.
2. Exchange inspects its type and routing key.
3. Bindings determine which queues receive the message.
4. Queues hold messages until a consumer receives and acks them, or until they are dead-lettered/expired by policy.

### 5.1. Exchange Types

| Type | Routing Behavior | Example |
| --- | --- | --- |
| `direct` | Routing key must match binding key | `enrollment.created` |
| `topic` | Patterns `*` / `#` match routing key segments | `enrollment.*`, `course.#` |
| `fanout` | Routes to all bound queues, ignoring routing key | Broadcast invalidation |
| `headers` | Based on header arguments and match mode | Route by event type/header |

### 5.2. Queues and Bindings

A queue can be declared durable, exclusive, or auto-delete, with arguments for TTL, max length, dead-letter exchange, or queue type. Parameters must match broker version and policy. A durable queue does not automatically make every message durable: message delivery mode/persistence and broker guarantees also matter.

### 5.3. Consumer Subscriptions

Consumers subscribe to consume from a queue; the broker delivers messages according to prefetch/ack/concurrency. If two consumers share a queue, they typically **compete** for messages. To give two independent services copies of every message, you normally create **two separate queues** bound to the same exchange rather than Kafka-style consumer groups.

### 5.4. Dead-Letter Topology

When a consumer rejects/nacks a message without requeue, or a message expires/exceeds limits per configuration, the broker can route it to a dead-letter exchange/queue. Tests must verify the exact trigger and routing; merely asserting that the handler threw an exception does not prove the message reached the DLQ.

## 6. Initializing Kafka Topics with Spring Kafka

Spring Kafka can declare topics via `NewTopic` beans; `KafkaAdmin` uses the broker connection to create resources during context startup.

### 6.1. Topic Configuration

```java
import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.config.TopicBuilder;

@Configuration
class MessagingTopicConfiguration {

    @Bean
    NewTopic enrollmentEventsTopic() {
        return TopicBuilder.name("enrollment-events")
            .partitions(3)
            .replicas(1)
            .build();
    }
}
```

The example uses three partitions and replication factor one, suitable for a single-broker test. Production may require higher replication. If the topic name comes from a dynamic property, use `@Value`/configuration properties instead of hardcoded strings. Do not declare a topic bean conflicting with a resource whose lifecycle is managed by another test.

### 6.2. Inspecting Topics via `AdminClient`

```java
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.TimeUnit;
import org.apache.kafka.clients.admin.Admin;
import org.apache.kafka.clients.admin.AdminClientConfig;
import org.apache.kafka.clients.admin.TopicDescription;

Map<String, Object> config = Map.of(
    AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG,
    bootstrapServers
);

try (Admin admin = Admin.create(config)) {
    Set<String> names = admin.listTopics()
        .names()
        .get(10, TimeUnit.SECONDS);
    assertThat(names).contains(topicName);

    TopicDescription description = admin.describeTopics(
        List.of(topicName)
    ).allTopicNames().get(10, TimeUnit.SECONDS).get(topicName);
    assertThat(description.partitions()).hasSize(3);
}
```

This is a metadata verification pattern requiring `bootstrapServers`, `topicName`, and AssertJ in the test. In a Spring application, you can inject `KafkaAdmin` or use `Admin` with the container's bootstrap URL. Do not query metadata immediately after calling asynchronous topic creation without waiting for the future to complete.

### 6.3. Why Not Rely on Auto-Create?

If the broker enables auto-create, a producer sending to a misspelled topic name can accidentally create a new topic with default partitions/config, causing messages never to reach the intended consumer while the producer still succeeds. Integration tests should explicitly create topics and may disable auto-create in test broker configs to catch provisioning errors. Default behavior varies by image/config/version; verify configuration instead of assuming.

## 7. Spring Kafka Producer and Consumer

### 7.1. Producer

```java
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Component;

@Component
class EnrollmentEventPublisher {
    private final KafkaTemplate<String, EnrollmentCreated> kafka;

    EnrollmentEventPublisher(
            KafkaTemplate<String, EnrollmentCreated> kafka) {
        this.kafka = kafka;
    }

    void publish(EnrollmentCreated event) {
        kafka.send(
            "enrollment-events",
            event.enrollmentId().toString(),
            event
        );
    }
}
```

The example assumes a JSON serializer is configured for `EnrollmentCreated`. Keying by enrollment ID ensures events for the same enrollment generally route to the same partition under the default key partitioner. Do not rely on topic-wide ordering.

### 7.2. Consumer

```java
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
class EnrollmentProjectionListener {
    private final EnrollmentProjectionService service;

    EnrollmentProjectionListener(EnrollmentProjectionService service) {
        this.service = service;
    }

    @KafkaListener(
        topics = "${app.messaging.enrollment-topic}",
        groupId = "${app.messaging.projection-group}"
    )
    void onEnrollmentCreated(EnrollmentCreated event) {
        service.apply(event);
    }
}
```

`EnrollmentProjectionService` is an assumed business bean. In tests, topic/group IDs can be supplied via `@DynamicPropertySource`. Do not hardcode the same `groupId` across all test classes if classes share a broker and may run in parallel.

### 7.3. Consumer Groups and Concurrency

`groupId` determines group offset/partition assignment. Spring listener container concurrency creates multiple consumer instances in the group, but useful consumers cannot exceed assigned partitions. With a three-partition topic and concurrency of five, at least two consumers will have no partitions assigned in the group at any given time.

Tests should verify the actual required topology: partition count, group ID, concurrency, and key. You do not need to test every production parameter in every method; a dedicated topology test can cover them.

## 8. RabbitMQ Topology with Spring AMQP

Spring AMQP lets you declare exchanges, queues, and bindings as beans. `RabbitAdmin` can automatically declare them when the context connects to the broker.

### 8.1. Exchange, Queue, Binding

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RabbitTopologyConfiguration {

    @Bean
    TopicExchange enrollmentExchange() {
        return new TopicExchange("enrollment.events", true, false);
    }

    @Bean
    Queue projectionQueue() {
        return QueueBuilder.durable("enrollment.projection")
            .build();
    }

    @Bean
    Binding projectionBinding(
            Queue projectionQueue,
            TopicExchange enrollmentExchange) {
        return BindingBuilder
            .bind(projectionQueue)
            .to(enrollmentExchange)
            .with("enrollment.created");
    }
}
```

The example creates a durable topic exchange, a durable queue, and a binding. `QueueBuilder` can add a dead-letter exchange, TTL, or length limits if the contract requires them. Do not declare a queue with the same name but different arguments between test and application: RabbitMQ can return `PRECONDITION_FAILED` on incompatible redeclaration.

### 8.2. Consumer

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class RabbitEnrollmentListener {
    private final EnrollmentProjectionService service;

    RabbitEnrollmentListener(EnrollmentProjectionService service) {
        this.service = service;
    }

    @RabbitListener(queues = "enrollment.projection")
    void receive(EnrollmentCreated event) {
        service.apply(event);
    }
}
```

The `@RabbitListener` container registers a consumer for the queue when the Spring context starts. **Queues/exchanges/bindings are broker resources**; consumer subscription is a runtime registration. Tests must wait for listener container startup/queue binding to complete before publishing.

### 8.3. Producer and Routing Key

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
class RabbitEnrollmentPublisher {
    private final RabbitTemplate rabbit;

    RabbitEnrollmentPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    void publish(EnrollmentCreated event) {
        rabbit.convertAndSend(
            "enrollment.events",
            "enrollment.created",
            event
        );
    }
}
```

If an exchange/queue/binding is missing or the routing key is wrong, the producer may publish successfully while no queue receives the message. When detecting unroutable messages is required, configure publisher returns/mandatory or an alternate exchange and test the return/callback—do not merely check that `convertAndSend` did not throw an exception.

## 9. Initializing Kafka with Testcontainers

Testcontainers runs a real broker in a container, enabling tests for serialization, metadata, consumer groups, offsets, and protocols that mock brokers cannot prove.

### 9.1. Dependencies and Versions

Common dependencies:

- `org.springframework.kafka:spring-kafka`
- `org.springframework.boot:spring-boot-starter-test`
- `org.testcontainers:junit-jupiter`
- The Kafka Testcontainers module matching the Testcontainers version in use.

Testcontainers changed its Kafka API across generations; projects may encounter the older `org.testcontainers.containers.KafkaContainer` or the newer `org.testcontainers.kafka.KafkaContainer`. Pin dependencies via the repository's BOM/version catalog and use compatible packages/images without mixing both APIs in the same snippet.

### 9.2. Illustrative `KafkaContainer`

```java
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.utility.DockerImageName;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class EnrollmentKafkaIT {

    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(
            DockerImageName.parse("apache/kafka-native:3.8.0")
        );
}
```

This example uses the newer Testcontainers Kafka API; image/version must be compatible with the library version pinned by the project. Some projects use Confluent images or the older container API; choose a verified compatible package/image pair. Testcontainers provides the dynamically port-mapped bootstrap servers.

### 9.3. Dynamic Properties for Spring

```java
@DynamicPropertySource
static void kafkaProperties(DynamicPropertyRegistry registry) {
    registry.add(
        "spring.kafka.bootstrap-servers",
        kafka::getBootstrapServers
    );
    registry.add(
        "spring.kafka.consumer.auto-offset-reset",
        () -> "earliest"
    );
}
```

`auto-offset-reset=earliest` only takes effect when the group has no valid committed offset for the partition. It does not rewind an existing group to the beginning. Therefore, isolated group IDs remain necessary.

### 9.4. Container Lifecycle and Spring Context Cache

`static @Container` normally lives for the duration of the test class. Spring TestContext may cache `ApplicationContext` across classes; if a context holds Kafka connections to a stopped container, subsequent tests will fail. Keep containers alive long enough for the context, isolate contexts, or use `@DirtiesContext` intentionally. Do not use `@DirtiesContext` indiscriminately just to clear messages.

## 10. A Kafka Integration Test for Broker Delivery

The following test illustrates verifying a message traversing a real Kafka broker to a consumer group. It uses a test probe listener to focus on topology and delivery; a separate test should verify the production business listener and database side effects.

### 10.1. Provide Unique Topic/Group Names per Class

```java
static final String TOPIC =
    "it-enrollment-" + UUID.randomUUID();
static final String GROUP =
    "it-projection-" + UUID.randomUUID();
```

Names with UUIDs reduce collisions when multiple test classes share a broker. If names exceed broker limits or naming policies, use a short prefix and hash; avoid putting user data into resource names.

### 10.2. Pass Resource Names into the Spring Context

```java
@DynamicPropertySource
static void messagingProperties(DynamicPropertyRegistry registry) {
    registry.add("app.messaging.topic", () -> TOPIC);
    registry.add("app.messaging.group", () -> GROUP);
}
```

Place this method in the test class owning the `TOPIC` and `GROUP` constants. Import `KafkaProbeConfiguration` and `KafkaTopicTestConfiguration` via `@Import` so Spring registers the probe listener and `NewTopic` bean. Properties must resolve before `ApplicationContext` initializes the listener container.

### 10.3. Declare the Topic via Test Configuration

```java
@TestConfiguration
class KafkaTopicTestConfiguration {
    @Bean
    NewTopic integrationTopic(
            @Value("${app.messaging.topic}") String topic) {
        return TopicBuilder.name(topic)
            .partitions(1)
            .replicas(1)
            .build();
    }
}
```

Spring Boot/Spring Kafka's `KafkaAdmin` processes the `NewTopic` bean when configured in the context. A single-partition topic suits simple delivery/ordering tests; partitioning tests should have a dedicated suite with multiple partitions and keys.

### 10.4. Probe Consumer

```java
@TestConfiguration
class KafkaProbeConfiguration {

    @Bean
    KafkaProbe kafkaProbe() {
        return new KafkaProbe();
    }
}

class KafkaProbe {
    private final BlockingQueue<ConsumerRecord<String, String>> records =
        new LinkedBlockingQueue<>();

    @KafkaListener(
        topics = "${app.messaging.topic}",
        groupId = "${app.messaging.group}"
    )
    void receive(ConsumerRecord<String, String> record) {
        records.add(record);
    }

    ConsumerRecord<String, String> awaitRecord(Duration timeout)
            throws InterruptedException {
        return records.poll(timeout.toMillis(), TimeUnit.MILLISECONDS);
    }
}
```

This is a test-only configuration for verifying broker delivery. Required imports include Kafka `ConsumerRecord`, `BlockingQueue`, `LinkedBlockingQueue`, `Duration`, `TimeUnit`, `@Bean`, and `@KafkaListener`. The probe queue should be bounded if tests emit high volume; this example uses only a few records.

### 10.5. Send and Receive Test

```java
@Test
void publishesRecordAndConsumerReceivesIt() throws Exception {
    String key = UUID.randomUUID().toString();
    String payload = """
        {"eventId":"evt-123","type":"EnrollmentCreated"}
        """;

    kafkaTemplate.send(TOPIC, key, payload)
        .get(10, TimeUnit.SECONDS);

    ConsumerRecord<String, String> record =
        kafkaProbe.awaitRecord(Duration.ofSeconds(10));

    assertThat(record).isNotNull();
    assertThat(record.key()).isEqualTo(key);
    assertThat(record.value()).contains("EnrollmentCreated");
    assertThat(record.topic()).isEqualTo(TOPIC);
}
```

This test requires injecting `KafkaTemplate<String,String>` and `KafkaProbe`; dynamic properties must supply the right topic/group/bootstrap URL, test configs must be imported, and the consumer must be started. `send().get()` waits for the producer send result, **not for consumer processing**; `awaitRecord` is a separate synchronization point. Do not replace `awaitRecord` with sleep.

### 10.6. Wait for Listener Assignment Before Publishing

If the producer sends immediately as the context starts, the listener may not have joined the group or received partition assignments yet. With Spring Kafka's `KafkaListenerEndpointRegistry` and container lifecycle, you can wait for the container to be running/assigned:

```java
@Autowired KafkaListenerEndpointRegistry registry;

void awaitListenerReady(String listenerId) {
    MessageListenerContainer container =
        registry.getListenerContainer(listenerId);

    await()
        .atMost(Duration.ofSeconds(10))
        .until(() ->
            container != null
            && container.isRunning()
            && container.getAssignedPartitions() != null
            && !container.getAssignedPartitions().isEmpty()
        );
}
```

This pattern applies when the listener declares an explicit `id` and the Spring Kafka version provides the corresponding APIs. Import Awaitility; `container.isRunning()` alone does not always guarantee partition assignment has completed. With other versions, use `ContainerTestUtils.waitForAssignment(...)` if supported by the API/dependencies.

## 11. Consumer Groups: Isolating Offsets and Understanding Distribution

### 11.1. Unique Group IDs

If two tests share a `group.id`, the second consumer may:

- Join the group alongside the first consumer and split partitions.
- Read from committed offsets left behind by the previous test.
- Trigger a rebalance when another test starts or finishes.
- Miss records sent by its own test because they were delivered to the other instance.

**Simple rule:** each test class gets its own group ID; for parallel test methods, consider separate groups/topics or a single listener with correlation filtering. Do not create a new group per message if you want to test a stable production-like consumer group; tests must reflect the target topology.

### 11.2. Two Consumers in the Same Group Split Partitions

Suppose a topic has two partitions and a group has two consumers:

```mermaid
flowchart TD
    T["Topic: enrollment-events"] --> P0["Partition 0"]
    T --> P1["Partition 1"]
    P0 --> C1["Consumer 1<br/>group projection"]
    P1 --> C2["Consumer 2<br/>group projection"]
```

Within the same group, a partition is assigned to at most one consumer member at a time. If there are two consumers on a single-partition topic, the extra consumer remains idle. When consumers join/leave, a rebalance may reassign partitions.

### 11.3. Two Independent Groups Both Read the Same Record

```mermaid
flowchart TD
    T["Topic: enrollment-events"] --> P["Partitions"]
    P --> G1["Group: projection"]
    P --> G2["Group: analytics"]
    G1 --> C1["Projection consumer"]
    G2 --> C2["Analytics consumer"]
```

Each group has its own offsets. This is how Kafka supports multiple independent logical subscribers. If a test needs to prove both consumer groups receive a record, create **two different group IDs** and wait for both to receive the same event ID.

### 11.4. Offset Reset Is Not Cleanup

`auto.offset.reset=earliest` or `latest` only determines the initial position when a group has no valid committed offset. It does not erase old offsets. For test isolation, use a unique group ID or delete groups/offsets in a controlled way via Admin API in a dedicated broker; do not rely on changing that property to rewind an existing group.

## 12. Partition Keys and Ordering

Kafka only guarantees record order within a single partition. If `EnrollmentCreated`, `PaymentConfirmed`, and `AccessGranted` for the same enrollment must be processed in order, use a stable aggregate key:

```java
kafkaTemplate.send(
    topic,
    event.enrollmentId().toString(),
    event
);
```

### Testing Partition Routing

A test can send multiple events with the same key and inspect consumer/partition or metadata to verify they land in the same partition. Do not hardcode a partition index if the partitioner/config can change; what needs proving is normally **same key → same partition under the same topic config**.

### Ordering Does Not Mean Global Order

With multiple partitions, two events with different keys can be consumed concurrently and complete in a different order. If business logic requires global ordering, consider a single partition, aggregate sequence/versioning, or other coordination; do not assert a topic-wide order that Kafka does not guarantee.

## 13. RabbitMQ Testcontainers and Spring Boot

### 13.1. Container

```java
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class EnrollmentRabbitIT {
    @Container
    static final RabbitMQContainer rabbit =
        new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:3.13-management-alpine")
        );
}
```

The example uses a RabbitMQ image with the management plugin for diagnostics; tests needing only the AMQP port can use an image without the management UI. Pin image versions/digests per project policy; avoid the `latest` tag.

### 13.2. Dynamic Properties

```java
@DynamicPropertySource
static void rabbitProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.rabbitmq.host", rabbit::getHost);
    registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
    registry.add("spring.rabbitmq.username", rabbit::getAdminUsername);
    registry.add("spring.rabbitmq.password", rabbit::getAdminPassword);
}
```

The Spring context receives the dynamic port. If tests use a custom vhost, TLS, or custom connection factory, provide the matching properties. Container readiness must be ensured before `RabbitAdmin` declares topology.

### 13.3. Verifying Exchanges, Queues, and Bindings

```java
@Autowired RabbitAdmin rabbitAdmin;

@Test
void topologyIsDeclared() {
    QueueInformation queue =
        rabbitAdmin.getQueueInfo("enrollment.projection");

    assertThat(queue).isNotNull();
}
```

`getQueueInfo` checks queue existence/metadata at the `RabbitAdmin` level; to verify exchanges/bindings, you can use the management HTTP API in container tests or test publishing/consuming by routing key. Do not assert only that a queue exists and conclude bindings are right.

### 13.4. Publishing and Consuming Through a Real Broker

```java
@Autowired RabbitTemplate rabbitTemplate;

@Test
void routesMessageToBoundQueue() {
    String eventId = UUID.randomUUID().toString();
    EnrollmentCreated event = new EnrollmentCreated(
        eventId, UUID.randomUUID(), UUID.randomUUID()
    );

    rabbitTemplate.convertAndSend(
        "enrollment.events",
        "enrollment.created",
        event
    );

    Object received = rabbitTemplate.receiveAndConvert(
        "enrollment.projection",
        5000
    );

    assertThat(received).isInstanceOf(EnrollmentCreated.class);
    assertThat(((EnrollmentCreated) received).eventId())
        .isEqualTo(eventId);
}
```

The example uses `receiveAndConvert` as a synchronous test consumer to check routing and message conversion; it **does not** test the production `@RabbitListener` container, ack policy, or business service. To test the real consumer, run the listener bean and await the DB/business effect with a timeout. Avoid having an automatic listener consuming a queue while calling `receiveAndConvert` on the same queue in one test, as the two consumers will compete for messages.

## 14. RabbitMQ Ack, Requeue, and Dead-Lettering

RabbitMQ delivery acknowledgment differs from Kafka committed offsets:

| Mechanism | RabbitMQ | Kafka |
| --- | --- | --- |
| Confirmation | `basic.ack`, `basic.nack`, `basic.reject` per delivery/channel | Commit offset for record/partition |
| Redelivery | Unacked messages can be requeued on channel/connection close or nack with requeue | Records can be re-read if offset is uncommitted |
| Retry | Requeue, TTL + DLX, retry queue, app policy | Consumer retry, retry topic, error handler/DLT |
| Dead-letter | Dead-letter exchange routes to DLQ | DLT is a topic/stream published by app/framework |
| Parallelism | Consumers compete for messages on a queue, prefetch | Consumers in a group split partitions |

### Testing Ack/Requeue

To verify messages are not lost when a handler fails:

1. Publish a message with a unique event ID.
2. Have the consumer process it and throw an exception at a controlled step.
3. Verify the policy: requeue, retry queue, or DLQ.
4. Wait for the final state via management API/queue probe/DB record.
5. Verify attempt count and absence of duplicate side effects.

Do not just assert that the listener method throws an exception. If the container error handler swallows errors or requeues endlessly, the test must catch infinite redelivery.

### Illustrative Dead-Letter Topology

```java
@Bean
Queue enrollmentDlq() {
    return QueueBuilder.durable("enrollment.dlq").build();
}

@Bean
DirectExchange deadLetterExchange() {
    return new DirectExchange("enrollment.dlx", true, false);
}

@Bean
Binding dlqBinding(
        Queue enrollmentDlq,
        DirectExchange deadLetterExchange) {
    return BindingBuilder.bind(enrollmentDlq)
        .to(deadLetterExchange)
        .with("failed");
}

@Bean
Queue enrollmentQueue() {
    return QueueBuilder.durable("enrollment.projection")
        .deadLetterExchange("enrollment.dlx")
        .deadLetterRoutingKey("failed")
        .build();
}
```

These are illustrative beans; bean ordering and `RabbitAdmin` declaration must ensure exchanges/queues/bindings are created compatibly. If the application configures DLX via broker policy instead of queue arguments, tests must verify that actual policy.

## 15. Subscription Readiness: Waiting for Consumers Before Publishing

A common cause of flaky tests is publishing messages before the consumer finishes subscribing or binding its queue.

### Kafka

- Wait for listener container `isRunning`.
- For partitioned topics, wait for assignment completion.
- Publish records only afterward.
- Use correlation/event IDs to select the test's record.

### RabbitMQ

- Wait for broker container readiness.
- Wait for `RabbitAdmin` to declare exchanges/queues/bindings.
- Wait for listener container start and consumer registration.
- Publish afterward.

### Why `Thread.sleep` Does Not Solve It

`Thread.sleep(1000)` merely guesses that the consumer will be ready after one second. Slow CI may need longer; fast machines waste time. Use a readiness condition with a timeout, such as Awaitility or listener container APIs.

### Readiness Tests Can Be Separated

A topology test verifies:

1. Topic/queue exists.
2. Partitions/bindings are configured properly.
3. Listener container started and group/consumer joined.
4. A probe event is received within timeout.

Subsequent business tests can reuse fixture/resource lifecycles, but must avoid order dependencies between test methods.

## 16. Consumer Groups and Queue Subscriptions in Multi-Consumer Scenarios

### Kafka: Competing Consumers in One Group

Two consumers in the same group split partitions. They are not two independent subscribers receiving copies of every record. Tests should verify:

- Partition count supports target concurrency.
- Each record is processed by one member in the group under current assignment (aside from retry/rebalance duplicates).
- When a consumer leaves the group, partitions can be reassigned.
- Group offsets commit according to policy.

### Kafka: Fan-Out Across Multiple Groups

If both projection and analytics need every event, each application uses a different group ID. Tests publish one record and wait for both groups to receive the corresponding event ID. Using the same group for both applications causes them to split partitions rather than fan out.

### RabbitMQ: Fan-Out Across Multiple Queues

A fanout or topic exchange can route one message to two queues. Each queue keeps an independent copy; projection and analytics consumers read separate queues. If both consumers read the same queue, they compete for messages.

### Topology Selection Table

| Requirement | Kafka | RabbitMQ |
| --- | --- | --- |
| Multiple consumers sharing load | Same consumer group, partition assignment | Multiple consumers on the same queue |
| Multiple independent systems each receiving every event | Multiple consumer groups | Multiple queues bound to the same exchange |
| Replay by position | Offsets/retention | Typically needs queue/message retention or separate event storage; acked queue messages do not auto-replay |
| Per-entity ordering | Key → partition | Queue/routing/concurrency must be designed; a single queue preserves enqueue order, though parallel consumers alter completion order |
| Dead-lettering | DLT topic per app/framework | DLX + DLQ |

## 17. Test Isolation: Topics, Groups, Queues, and Message IDs

### 17.1. Dedicated Namespaces

```java
String suffix = UUID.randomUUID().toString().replace("-", "");
String topic = "it-enrollment-" + suffix;
String group = "it-projection-" + suffix;
String queue = "it-projection-" + suffix;
```

Resource names must comply with broker limits and conventions. Use recognizable prefixes for debugging; do not embed user emails, tenant secrets, or personal data in topic/queue names.

### 17.2. Kafka Cleanup

- Unique topics per class/test avoid stale offsets and stale records.
- Unique group IDs avoid committed offsets from previous runs.
- If using fixed topics, establish an offset/message cleanup strategy and do not run tests in parallel on the same resource.
- Admin topic deletion is asynchronous; wait for completion and metadata refresh before recreating the same name.
- Do not assume changing `auto.offset.reset` deletes committed offsets.

### 17.3. RabbitMQ Cleanup

- Exclusive/auto-delete queues should only be used when semantics permit; durable business queues have different lifecycles.
- Delete test-namespaced queues/exchanges while the container is still alive.
- Purging a queue does not remove exchanges/bindings; deleting and redeclaring a queue may require redeclaring bindings.
- Never purge production queues or queues shared across tests.

### 17.4. Correlation IDs Matter More Than Just Counting Messages

Each test event should have its own `eventId`, `requestId`, or `correlationId`. When multiple tests share a broker, do not assert "received any message"; assert the **test's exact event ID**. If another test's message leaks in, the test should ignore it within bounds or fail for isolation violation rather than accidentally passing.

## 18. Serialization and Message Contracts

Producer and consumer may run in the same JVM and share the same DTO, yet that does not guarantee the wire schema is right. Brokers store bytes; serializer/deserializer configuration is part of the contract.

### Check These Points

- Topic/queue receives the right content type/encoding.
- JSON field names, enum representations, timestamps/timezones, and null semantics.
- Schema version, compatibility, and unknown fields.
- Kafka key and headers (correlation ID, event type, schema ID if present).
- RabbitMQ properties: content type, delivery mode, message ID, correlation ID, expiration.
- Payloads do not accidentally serialize JPA entities/lazy proxies or sensitive data.

### Golden Payloads

A contract test can publish an independent JSON fixture:

```json
{
  "eventId": "evt-1001",
  "eventType": "EnrollmentCreated",
  "schemaVersion": 1,
  "enrollmentId": "33333333-3333-4333-8333-333333333333",
  "occurredAt": "2027-03-01T08:00:00Z"
}
```

Then the real consumer reads the bytes/record and deserializes into the contract DTO. Do not merely serialize a DTO with the mapper under test and deserialize with the exact same mapper; both sides could share the same field-name bug.

### Kafka Keys and Headers

Keys typically govern partition routing; headers may carry trace/correlation/schema metadata. Tests should assert them when part of the contract. Do not hardcode partition numbers without checking partitioner/config; prefer asserting the right key and that identical keys route consistently within the same topic config.

### RabbitMQ Message Properties

`RabbitTemplate.convertAndSend` can use a `MessagePostProcessor` to set message ID, correlation ID, delivery mode, and headers. Consumers must read properties properly, especially if retries/DLQ rely on metadata.

## 19. Transactional Outbox and Publish Timing

A business operation often needs to write to the DB and emit an event. A database transaction and a Kafka/RabbitMQ publish do not automatically become a single ACID transaction.

### The Dual-Write Problem

```text
BEGIN DB
  INSERT enrollment
COMMIT DB
PUBLISH EnrollmentCreated

If publish fails after DB commit:
  Enrollment exists, but no event was emitted.

Or:
PUBLISH event succeeds
DB ROLLBACK
  Consumer saw an event for uncommitted data.
```

### Outbox Pattern

```mermaid
flowchart TD
    API["Enrollment service"] --> TX["DB transaction"]
    TX --> E[("enrollments")]
    TX --> O[("outbox_events")]
    O --> P["Outbox publisher"]
    P --> K[("Kafka topic / Rabbit exchange")]
    K --> C["Consumer"]
    C --> DB2[("Projection DB")]
```

Within the same DB transaction, insert both the enrollment and the outbox row. The publisher only picks up committed outbox rows, sends the message, and marks it published per policy. Consumers must be idempotent because publishing can repeat if the publisher sends successfully and crashes before updating the outbox.

### Test Each Boundary Properly

| Test | Boundary | Oracle |
| --- | --- | --- |
| Service atomicity | Service + PostgreSQL | Enrollment and outbox commit/roll back together |
| Publisher | Outbox row → real broker | Message has right event ID/key/payload |
| Consumer | Broker → real listener → DB | Right side effect, idempotent |
| Failure between publish and mark | Publisher + broker + DB | Duplicate may occur, but consumer creates no double side effect |

Do not assert the broker received the event immediately after `saveAndFlush()` inside an uncommitted transaction. Do not use test-managed transaction rollback to test an `AFTER_COMMIT` publisher; invoke a real application transaction and observe the broker/consumer.

## 20. Ack, Offset Commit, and Assertion Timing

### Kafka

A Kafka consumer reads a record at an offset; the committed offset typically indicates the next position to read. Auto-commit or manual ack/container mode governs commit timing. If a consumer updates the DB and then commits the offset:

- Committing the offset before DB side effects risks losing processing if the process crashes after commit.
- Committing the DB before the offset can cause redelivery, so the handler needs idempotency.
- Exactly-once semantics have specific scopes and preconditions; they do not by default include an external database outside Kafka.

### RabbitMQ

With manual ack, the consumer acknowledges after processing. If the process crashes before ack, the message may be redelivered. If it acks before DB commit, side effects may be lost. If the DB commits before ack, duplicates may occur.

### Do Not Assert Too Early

`KafkaTemplate.send(...).get()` only awaits the producer send result; it does not wait for the listener to commit offsets or DB transactions. `RabbitTemplate.convertAndSend(...)` likewise does not prove consumer processing. Tests should wait for:

1. Event ID appearing in a probe/listener or DB side effect.
2. Consumer processing completion via signal/ack semantics if needed.
3. Independent DB query seeing the commit when the business contract requires it.

Use Awaitility, `CountDownLatch`, or a bounded probe. Do not use `Thread.sleep` and guess.

## 21. Retries, Duplicates, and Dead-Lettering

### Kafka Retries

Spring Kafka provides error handlers/retry configurations and DLT patterns depending on version and configuration. Tests must verify:

- Maximum retry count.
- Whether blocking retries or non-blocking retry topics are used.
- How offsets/acks behave on each failure attempt.
- Whether records finally reach DLT with the right key/headers/error metadata.
- That the consumer group is not stuck on a partition due to a poison message.

### RabbitMQ Retries

Common patterns:

- Immediate requeue (risks a hot loop).
- Retry queue with TTL that dead-letters back to the main queue.
- Dead-lettering to DLQ after attempt limit.
- Application retry with backoff followed by ack/reject.

Tests must observe the message in the target queue after waiting for topology routing to complete. Do not assert immediately after nack that the DLQ has the message if broker routing/TTL has not elapsed yet.

### Idempotency

Consumers can receive duplicates due to retries/rebalances/redeliveries. A unique event ID and unique constraint in the projection DB prevent repeated side effects. Integration tests should:

1. Send the same event ID twice.
2. Wait for both deliveries to be processed per contract.
3. Assert the business row is created/updated only once.
4. Verify duplicates are acked/ignored or handled per policy without infinite retries.

## 22. Testcontainers and Spring TestContext: Lifecycles Must Align

A commonly used container setup:

```java
@Testcontainers
@SpringBootTest
class MessagingIntegrationIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }
}
```

This is only a PostgreSQL example; Kafka/RabbitMQ have their own containers and dynamic properties as shown in earlier sections. Use `@ServiceConnection` if your Spring Boot/Testcontainers version supports it and the project includes the dependency; do not configure both mechanisms simultaneously with conflicting values.

### Context Cache

Spring TestContext caches contexts across test classes with identical configurations. However, the Testcontainers extension may stop a static container after a class finishes. If a cached context still holds producer/consumer connections to a stopped broker, subsequent test classes can fail.

Choose one strategy:

- Containers live for the entire context/suite lifecycle.
- Separate context per container topology.
- `@DirtiesContext` at the exact boundary where a context cannot be reused.

Do not use `@DirtiesContext` as a substitute for cleaning up topics/queues/offsets when the broker stays alive and resources should be cleaned up individually.

### Readiness and Startup Order

Wait for the container to be ready before Spring initializes clients. Wait for `KafkaAdmin` to create topics or `RabbitAdmin` to declare topology. Wait for consumer listeners to subscribe/assign before publishing. A running container does not guarantee all application resources are ready.

## 23. Running Multiple Brokers or Multiple Instances in Tests

### When Is a Cluster Needed?

A single Kafka broker suffices for most producer/consumer, serialization, topic/partition, and group-basics tests. A multi-broker cluster is needed when testing replication, leader election, broker failure, or `min.insync.replicas`. A single RabbitMQ node suffices for basic exchanges/queues/bindings and consumer acks; cluster/quorum queue behavior needs a dedicated environment.

### Multiple Application Instances

If production runs multiple instances, a single Spring context does not prove group rebalancing/fan-out. You can spin up two listener containers or two application contexts against the same broker:

- Same Kafka group: test partition assignment and competing consumers.
- Different groups: test that both logical subscribers receive the same record.
- RabbitMQ same queue: test competing delivery.
- RabbitMQ different queues bound to the same exchange: test fan-out.

Do not start two instances and assume both receive every message; topology determines that.

### Rebalance Tests

A rebalance test can start consumer A, wait for assignment, start B, wait for rebalance, and verify partition assignment changed. This is a concurrency/time-sensitive test; use listener/container events and timeouts rather than fixed sleeps. Only write it if rebalancing is a key risk; do not force every CRUD test to spin up multiple consumers.

## 24. Hands-On Exercise: `EnrollmentCreated` from Producer to Projection

### Scenario

When a learner enrolls, the application writes an enrollment and an outbox row. The publisher emits `EnrollmentCreated` to Kafka topic `enrollment-events`. The projection service uses group `enrollment-projection` to receive the event and write `course_memberships`.

### Requirements

1. Stand up Kafka with Testcontainers.
2. Create the topic before the listener subscribes, with a defined partition count.
3. Configure a dedicated group ID for the test; wait for listener assignment.
4. Send an event with a unique event ID, enrollment ID, and key.
5. Verify the consumer receives the right topic/key/payload.
6. Verify the DB projection commits by event ID.
7. Send a duplicate event ID and verify idempotency.
8. Trigger controlled consumer failures and verify retry/DLT per policy.
9. Run tests in parallel with isolated topic/group namespaces.

### Given–When–Then Matrix

| Test | Given | When | Then |
| --- | --- | --- | --- |
| Topic provisioning | Broker ready, topic absent | Spring `KafkaAdmin` creates topic | Right topic/partition count |
| Basic delivery | Listener group assigned | Producer sends event | Probe receives right key/topic/value |
| Group fan-out | Two different groups ready | Publish one event | Both groups receive event |
| Competing consumers | Two consumers in same group, multiple partitions | Publish records | Partitions are split; do not assume each consumer gets every record |
| Projection | Valid DB fixture, real listener | Publish event | Projection row commits |
| Duplicate | Same event ID sent twice | Consumer processes both | Business side effect happens once |
| Retry/DLT | Consumer fails repeatedly | Publish poison event | Retry budget and DLT match policy |
| Isolation | Two separate test namespaces | Run in parallel | Neither reads the other's messages/offsets |

### Self-Assessment Questions

1. How do a Kafka topic and a RabbitMQ topic exchange differ?
2. Why doesn't a Kafka consumer group need to be created like a topic resource?
3. Does `auto.offset.reset=earliest` erase old committed offsets?
4. Do two consumers in the same Kafka group receive copies or split partitions?
5. If two independent applications both need every record, which topology should be used?
6. What roles do RabbitMQ exchanges, queues, and bindings play?
7. How do two RabbitMQ consumers on the same queue normally receive messages?
8. Why does a successful producer send not prove the consumer processed the message?
9. Why must listener readiness/partition assignment be awaited before publishing?
10. Is `Thread.sleep` a reliable way to wait for a consumer?
11. Within what scope is Kafka ordering guaranteed?
12. How does RabbitMQ ack differ from Kafka offset commit?
13. Why can DB commit before Kafka offset commit cause duplicates?
14. How does the transactional outbox solve dual writes?
15. How do you test DLQ instead of just asserting the handler throws an exception?
16. Why do unique group IDs/topics/queues enable parallel tests?
17. How can Spring context caching hold connections to a stopped container?
18. Which boundaries does a test bypass when it calls a listener method directly?

## 25. Failure and Diagnostic Matrix

| Symptom | Possible Cause | First Thing to Check |
| --- | --- | --- |
| Producer succeeds, consumer never receives | Wrong topic/group, listener not subscribed, offset at end | Topic name, assignment, group offsets |
| Kafka creates topic with wrong partition count | Auto-create or `NewTopic` config not applied | Topic metadata, broker auto-create |
| Consumer receives old records from earlier test | Shared group ID/offsets | Committed offsets, unique group |
| Only one of two apps receives event | Shared Kafka group | Group IDs and partition assignment |
| Rabbit producer no error, queue empty | Wrong exchange/binding/routing key | Binding metadata, mandatory returns |
| Rabbit consumer receives nothing | Queue not declared, listener not started | Queue info, container state |
| Message processed multiple times | Redelivery, uncommitted offset, retry | Event ID, ack/commit, handler idempotency |
| Message disappears after consumer error | Acked too early or wrong error handler | Ack mode, transaction ordering |
| DLQ has no message | Wrong DLX/binding/TTL/reject policy | Queue arguments, DLX, routing key |
| Test passes alone, fails in suite | Shared resource/offset/queue | Topic/group/queue namespace |
| `connection refused` after another class | Cached Spring context points to stopped container | Container lifecycle/context cache |
| Test hangs waiting on latch | Consumer did not start or event did not match | Startup logs, group assignment, topic |
| Projection DB missing row though probe received | Listener/service failed or transaction uncommitted | Consumer exceptions, DB transaction |
| Duplicate projection row | Missing idempotency/unique constraint | Event ID and DB uniqueness |
| Unexpected ordering | Multiple partitions/different keys/concurrency | Partition key and consumer concurrency |

### Triage Procedure

1. Confirm broker/container readiness and correct bootstrap/AMQP URL.
2. Check resource names, partition/queue arguments, exchanges/bindings.
3. Check listener container startup, subscription/assignment/consumer registration.
4. Verify producer sent to the right topic/exchange/routing key, key, and headers.
5. Check group ID/offsets or queue ack state.
6. Read consumer logs and error handler/retry/DLT state.
7. Query the database by event ID/correlation ID after consumer completion.
8. Compare isolated run vs suite run; check resource naming, parallelism, and lifecycle.

## 26. Messaging Integration Test Review Checklist

- [ ] Identified the actual broker and topology (Kafka vs RabbitMQ, without mixing concepts).
- [ ] Topics/queues/exchanges/bindings are created before use.
- [ ] Partition count/replication or queue durability/arguments fit the scope.
- [ ] Kafka group ID and subscription are explicitly configured; group is not confused with pre-created resources.
- [ ] RabbitMQ exchange type, queue, binding, and routing key are verified.
- [ ] Consumer listener is actually subscribed/assigned/ready before publishing.
- [ ] Producer/consumer use a real broker in Testcontainers when testing broker integration.
- [ ] Dynamic properties fetch endpoints/ports from the container; no hardcoded localhost ports.
- [ ] Events have unique IDs/keys/correlation IDs; tests assert their own messages.
- [ ] Offset/ack semantics and commit timing are clearly understood.
- [ ] Tests await consumer completion/DB commit using latches/Awaitility with timeouts.
- [ ] No `Thread.sleep` used to guess readiness or delivery.
- [ ] Partition/key ordering tested if required by business rules.
- [ ] Duplicate/idempotency tested when broker can redeliver.
- [ ] Retry budget, poison messages, and DLQ tested when in scope.
- [ ] Outbox/publish/consumer DB side effects verified at each boundary.
- [ ] Test-managed transactions are not used to mask application commits.
- [ ] Topic/group/queue names and fixtures are isolated for parallel execution.
- [ ] Cleanup does not delete shared resources belonging to other tests.
- [ ] Spring TestContext cache is compatible with container lifecycle.
- [ ] CI actually runs the tests and saves logs, test counts, and masked diagnostics without sensitive data.

## 27. Summary

**Properly initializing topics, queues, subscriptions, and consumer groups is the foundation of reliable messaging integration tests.** Kafka topics/partitions, consumer group IDs, and client subscriptions are distinct concepts; RabbitMQ exchanges, queues, bindings, and consumer registrations also have distinct lifecycles. Conflating them into a single concept of "queue" easily produces tests with broken topology that still pass green.

Define resource ownership, create topology before producers/consumers use it, run a real broker via Testcontainers when protocol and routing must be proven, wait for listener readiness before publishing, and verify messages by event ID and post-commit business side effects. Isolate topics/groups/queues/offsets, manage ack/retry/DLQ, and align Spring TestContext with container lifecycles. Combining JUnit, Spring Kafka/Spring AMQP, Testcontainers, dedicated fixtures, and bounded oracles lets your integration suite catch provisioning, routing, consumer coordination, and event-processing bugs reliably in CI.
