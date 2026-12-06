# @KafkaListener, Container Factories, and Consumer Groups

Spring Kafka integrates Kafka into Spring applications by managing consumer lifecycles, the poll loop, listener threads, offset commits, and error handling. Instead of creating a KafkaConsumer and writing a poll loop yourself, the application declares a listener method with @KafkaListener. Spring creates a listener container to invoke that method whenever records arrive.

The container factory defines how the listener operates: which ConsumerFactory is used, the number of consumer instances, record vs. batch mode, acknowledgment mode, error handler, and other container properties. Consumer groups determine how instances share partitions and how each group maintains independent read progress.

Three concepts must be understood together:

- **@KafkaListener:** declares the record-receiving endpoint and processing method.
- **Listener container factory:** creates containers and consumers from shared configuration.
- **Consumer group:** defines how partitions and offsets are shared among consumers.

If these three components are configured inconsistently, an application can spawn too many consumers, read duplicates across groups, commit offsets at the wrong time, or fail to achieve the intended concurrency.

## 1. Spring Kafka Processing Flow

In a Spring Kafka application, the listener container manages KafkaConsumer. The container calls poll, receives records, passes data to the listener method, handles acknowledgment, and coordinates with the error handler.

~~~mermaid
flowchart TD
    A["Kafka broker"] --> B["KafkaConsumer"]
    B --> C["Listener container"]
    C --> D["Poll records"]
    D --> E["@KafkaListener method"]
    E --> F{"Processed successfully?"}
    F -->|Yes| G["Acknowledgment / offset commit"]
    F -->|No| H["CommonErrorHandler"]
    H --> I["Retry or recover / DLT"]
    I --> G
    G --> C
~~~

The application does not need to call poll inside the listener method. The container is responsible for maintaining the consumer loop and dispatching incoming records.

For each listener endpoint, Spring creates a container. If the container has concurrency greater than one, it creates child containers/consumer instances to join the group. Each consumer instance runs its own poll loop.

### 1.1. Responsibilities Managed by Spring

Spring Kafka helps manage:

- Creating and closing KafkaConsumer.
- Subscribing to topics or assigning partitions.
- Polling records as configured.
- Passing records or payloads into the listener method.
- Invoking the listener per record or per batch.
- Committing offsets according to the acknowledgment mode.
- Handling exceptions through the error handler.
- Pausing/resuming containers or partitions.
- Rebalance callbacks and container lifecycle.
- Creating consumer concurrency per factory or endpoint.

The application must still determine business logic, idempotency, retry policy, ordering, transaction boundaries, and error data recovery.

## 2. Adding Dependencies and Enabling Listener Annotations

With Spring Boot, the standard dependency is the Kafka starter:

~~~xml
<dependency>
    <groupId>org.springframework.kafka</groupId>
    <artifactId>spring-kafka</artifactId>
</dependency>
~~~

When using Spring Boot dependency management, you normally do not specify a separate version for spring-kafka. Let the Spring Boot BOM manage compatible versions of Spring Kafka and the Kafka client.

A Spring application can enable listener annotations with @EnableKafka:

~~~java
@SpringBootApplication
@EnableKafka
public class OrderApplication {

    public static void main(String[] args) {
        SpringApplication.run(
            OrderApplication.class,
            args
        );
    }
}
~~~

In many Spring Boot versions/configurations, annotation-driven infrastructure is auto-configured. If using plain Spring configuration or a custom application context, ensure @EnableKafka is declared so listener endpoints are registered.

Do not create a KafkaConsumer directly inside a listener bean. Let the listener container manage the consumer and its lifecycle.

## 3. Basic Kafka Configuration in application.yml

Minimal Spring Boot configuration:

~~~yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    consumer:
      group-id: order-service
      auto-offset-reset: earliest
      enable-auto-commit: false
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.springframework.kafka.support.serializer.JsonDeserializer
      properties:
        spring.json.value.default.type: com.example.orders.OrderEvent
        spring.json.trusted.packages: com.example.orders
    listener:
      ack-mode: record
      concurrency: 3
~~~

Meaning:

| Property | Meaning |
|---|---|
| bootstrap-servers | Broker addresses used to initialize connections |
| consumer.group-id | Default consumer group |
| auto-offset-reset | Policy when the group has no valid offset |
| enable-auto-commit | Disables auto-commit so the container manages acknowledgment |
| key-deserializer | Converts key bytes into a Java type |
| value-deserializer | Converts value bytes into a Java object |
| spring.json.value.default.type | Target type when using JsonDeserializer |
| spring.json.trusted.packages | Packages allowed for deserialization |
| listener.ack-mode | How the container acknowledges offsets |
| listener.concurrency | Number of consumer instances for the default listener |

Verify exact property names against the Spring Boot/Spring Kafka version in use. Do not put overly broad package wildcards in trusted packages unnecessarily. For systems with multiple event types, use type mapping or a shared event envelope rather than relying purely on class names in headers.

### 3.1. auto-offset-reset Does Not Reset Offsets on Every Restart

auto-offset-reset is only used when the group has no committed offset or the committed offset is no longer valid due to retention/truncation. It does not make the consumer read from the beginning on every application startup.

Common values:

- earliest: read from the earliest offset still available.
- latest: read from the end of the log when no valid offset exists.
- none: throw an error if no valid offset is found.

In production, choose the policy intentionally. Using earliest can cause a new group to re-read large amounts of historical data; latest can skip history produced before the group started.

## 4. ConsumerFactory: Where KafkaConsumers Are Created

ConsumerFactory creates KafkaConsumers configured with bootstrap servers, group ID, deserializers, security, and other consumer properties.

In Spring Boot, Boot can auto-configure ConsumerFactory from spring.kafka.*. When custom behavior is needed, you can declare a factory explicitly.

Example using JSON deserializer:

~~~java
@Configuration
public class KafkaConsumerConfiguration {

    @Bean
    public ConsumerFactory<String, OrderEvent> orderConsumerFactory() {
        Map<String, Object> properties = new HashMap<>();
        properties.put(
            ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
            "localhost:9092"
        );
        properties.put(ConsumerConfig.GROUP_ID_CONFIG, "order-service");
        properties.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
        properties.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);

        return new DefaultKafkaConsumerFactory<>(
            properties,
            new StringDeserializer(),
            new JsonDeserializer<>(OrderEvent.class, false)
        );
    }
}
~~~

This example targets a Spring Kafka version with the corresponding JsonDeserializer constructor. For other versions, use the constructor or property binding supported by that version's documentation.

Do not declare the same consumer property in multiple places with conflicting values. Clarify which settings are application defaults and which are overridden for a specific listener.

### 4.1. One ConsumerFactory Can Be Shared Across Multiple Listeners

If listeners share the same deserializers, security, and most consumer properties, they can share a ConsumerFactory.

If a listener needs a different group ID, deserializer, or isolation level, create a separate ConsumerFactory or share a factory with appropriate settings. Consider connection management overhead and the actual number of consumers created.

### 4.2. Never Share One KafkaConsumer Across Listener Threads

ConsumerFactory creates consumer instances as required by the container. KafkaConsumer is not thread-safe. Spring Kafka manages each consumer instance on its own thread; applications must not extract internal consumers and use them from arbitrary threads.

## 5. ConcurrentKafkaListenerContainerFactory

The container factory creates listener containers for @KafkaListener methods. For record listeners, the factory is typically ConcurrentKafkaListenerContainerFactory.

Example:

~~~java
@Configuration
public class OrderListenerConfiguration {

    @Bean
    public ConcurrentKafkaListenerContainerFactory<String, OrderEvent>
            kafkaListenerContainerFactory(
                ConsumerFactory<String, OrderEvent> orderConsumerFactory) {

        var factory =
            new ConcurrentKafkaListenerContainerFactory<String, OrderEvent>();

        factory.setConsumerFactory(orderConsumerFactory);
        factory.setConcurrency(3);

        factory.getContainerProperties().setAckMode(
            ContainerProperties.AckMode.RECORD
        );

        return factory;
    }
}
~~~

This factory configures:

- The ConsumerFactory used to create consumers.
- Default concurrency of 3.
- Acknowledgment mode set to RECORD.

Each listener can select a factory by bean name:

~~~java
@KafkaListener(
    topics = "order-events",
    groupId = "order-projection",
    containerFactory = "kafkaListenerContainerFactory"
)
public void consume(OrderEvent event) {
    // Process event.
}
~~~

If containerFactory is omitted, Spring Kafka looks for a default factory named kafkaListenerContainerFactory. When an application has multiple factories, name them clearly and specify containerFactory on listeners to avoid picking the wrong one.

### 5.1. Creating Multiple Container Factories for Different Processing Styles

Multiple factories may be needed for:

- Synchronous record listeners with RECORD acknowledgment.
- Batch listeners receiving multiple records per poll.
- Listeners needing different concurrency.
- Listeners with dedicated error handlers or transaction managers.
- Listeners using different deserializers or consumer properties.

Example factory for batch mode:

~~~java
@Bean
public ConcurrentKafkaListenerContainerFactory<String, OrderEvent>
        batchKafkaListenerContainerFactory(
            ConsumerFactory<String, OrderEvent> consumerFactory) {

    var factory =
        new ConcurrentKafkaListenerContainerFactory<String, OrderEvent>();

    factory.setConsumerFactory(consumerFactory);
    factory.setBatchListener(true);
    factory.setConcurrency(2);

    factory.getContainerProperties().setAckMode(
        ContainerProperties.AckMode.BATCH
    );

    return factory;
}
~~~

A batch factory must be paired with a listener method whose signature supports batches. Do not enable batchListener on a factory while writing a listener method that expects only a single payload.

## 6. Basic @KafkaListener

A simple listener:

~~~java
@Component
public class OrderEventListener {

    private final OrderService orderService;

    public OrderEventListener(OrderService orderService) {
        this.orderService = orderService;
    }

    @KafkaListener(
        topics = "order-events",
        groupId = "order-service"
    )
    public void onOrderEvent(OrderEvent event) {
        orderService.process(event);
    }
}
~~~

When a record arrives, Spring Kafka deserializes the value into OrderEvent and invokes onOrderEvent.

Important attributes:

| Attribute | Role |
|---|---|
| topics | List of topics the listener subscribes to |
| topicPattern | Subscribes to topics matching a regex |
| groupId | Group ID for the listener |
| id | Listener container endpoint ID |
| containerFactory | Container factory bean name |
| concurrency | Overrides consumer instance count for the endpoint |
| autoStartup | Whether to auto-start the container when the context starts |
| clientIdPrefix | Prefix for consumer client.id |
| properties | Additional consumer properties for the endpoint |
| errorHandler | Endpoint-specific error handler if supported by the version |

A listener usually selects topics or topicPattern. topicPartitions is used when explicit partition assignment is needed and has different semantics from regular group subscriptions.

### 6.1. topics and topicPattern

Use topics when topic names are fixed:

~~~java
@KafkaListener(
    topics = {"order-created", "order-cancelled"},
    groupId = "order-audit"
)
public void audit(OrderEvent event) {
    auditService.record(event);
}
~~~

Use topicPattern when subscribing to topics created following a naming convention:

~~~java
@KafkaListener(
    topicPattern = "tenant-.*-events",
    groupId = "tenant-audit"
)
public void auditTenantEvent(String event) {
    // Process events from topics matching the pattern.
}
~~~

Pattern subscriptions can discover new topics when metadata refreshes. Control the regex carefully so it does not inadvertently subscribe to internal, retry, or DLT topics.

### 6.2. topicPartitions for Explicit Assignment

Specific partitions can be assigned:

~~~java
@KafkaListener(
    id = "partition-0-listener",
    groupId = "manual-partition-reader",
    topicPartitions = @TopicPartition(
        topic = "order-events",
        partitions = {"0", "1"}
    )
)
public void readSelectedPartitions(OrderEvent event) {
    process(event);
}
~~~

Explicit assignment uses manual partition assignment rather than letting the group coordinator distribute partitions via subscribe/rebalance. You must manage partition distribution across listener instances and handle partition topology changes yourself. Do not configure multiple instances assigning the same partition unless intentional.

## 7. Distinguishing id, groupId, and clientId

These three values serve different purposes:

- id identifies the listener endpoint/container within Spring.
- groupId identifies the consumer group in Kafka.
- clientId identifies the client instance in logs, metrics, and broker requests.

Example:

~~~java
@KafkaListener(
    id = "order-projection-listener",
    groupId = "order-projection",
    clientIdPrefix = "order-projection-client",
    topics = "order-events"
)
public void consume(OrderEvent event) {
    projection.apply(event);
}
~~~

A listener endpoint has a stable id, while with concurrency greater than one, Spring may append suffixes to generate distinct client IDs for each consumer instance.

### 7.1. id Is Not groupId

If no separate groupId is declared, Spring Kafka may use id as the group ID when idIsGroup is enabled by default. This often causes confusion if developers assume id is only a container name.

When separating the two roles, declare groupId explicitly. If you want to keep the group ID from consumer properties and prevent id from overriding it, check the idIsGroup attribute in your Spring Kafka version.

Do not use the same group ID for two applications with different processing logic if each needs to receive all data. Applications in different groups maintain independent read progress.

## 8. Consumer Groups and Partition Assignment

A consumer group is a set of consumers sharing a group ID to divide partitions. Within the same group, each partition is assigned to at most one member at a time.

Example: topic order-events has six partitions and group order-service has three consumers:

~~~text
order-events:
  P0  P1  P2  P3  P4  P5

Group order-service:
  Consumer A -> P0, P1
  Consumer B -> P2, P3
  Consumer C -> P4, P5
~~~

If the group has six consumers, each consumer can receive one partition. If there are eight consumers, two consumers will receive no partitions.

### 8.1. Same Group Shares Data

~~~text
Topic orders
    |
    +--> Group billing
    |       Consumer B1 -> P0, P1
    |       Consumer B2 -> P2, P3
    |
    +--> Group analytics
            Consumer A1 -> P0, P1
            Consumer A2 -> P2, P3
~~~

Billing and analytics can both read the entire topic at their own offsets because they belong to different groups. Consumers within the same group split partitions among themselves.

### 8.2. Different Groups Each Receive the Full Stream

Creating a new audit group does not take partitions away from billing. It gets independent assignments and offsets.

This is typically used when multiple applications react independently to the same events:

- billing processes payments.
- analytics updates metrics.
- audit records trails.
- notification sends alerts.

Do not share one group when each application must process every record independently.

## 9. Concurrency and Partition Count

Concurrency is the number of consumer instances a listener container creates. It can be set on the factory:

~~~java
factory.setConcurrency(4);
~~~

Or overridden on the listener:

~~~java
@KafkaListener(
    topics = "order-events",
    groupId = "order-service",
    concurrency = "4"
)
public void consume(OrderEvent event) {
    orderService.process(event);
}
~~~

Suppose a topic has three partitions:

| Concurrency | Consumers That Can Receive Partitions | Idle Consumers |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 3 | 0 |
| 4 | 3 | 1 |
| 6 | 3 | 3 |

Concurrency higher than the partition count does not increase read parallelism for that topic. Extra consumers still join the group but receive no partitions in the current assignment.

If a listener subscribes to multiple topics, total partitions and group subscriptions affect assignment. Do not assume every consumer receives the exact same number of partitions.

### 9.1. Concurrency Is Not a Per-Record Worker Pool

Concurrency creates additional KafkaConsumer instances and poll loops. It does not spawn a thread per record or allow a single partition to be read simultaneously by multiple consumers in the same group.

If parallel processing of records within a single partition is needed, you must manage the worker pool, completion ordering, and offset commits yourself. That is a separate problem from listener concurrency.

### 9.2. Impact of Rebalances

When consumer instances join or leave a group, partition assignments may change. Deployments, autoscaling, or repeated crashes can trigger frequent rebalances.

You should:
- Choose concurrency aligned with the partition count.
- Avoid rapid scaling oscillations.
- Set poll intervals compatible with processing time.
- Monitor rebalance rate and consumer lag.
- Handle revoke/assign safely if the application holds state or worker pools.

## 10. What Parameters Can a Listener Method Receive?

Spring Kafka supports multiple method signatures. Choose based on the level of metadata your application needs.

### 10.1. Payload Only

~~~java
@KafkaListener(
    topics = "order-events",
    groupId = "order-service"
)
public void listen(OrderEvent event) {
    orderService.process(event);
}
~~~

This is simplest when business logic only needs the event content.

### 10.2. Receiving ConsumerRecord

~~~java
@KafkaListener(
    topics = "order-events",
    groupId = "order-audit"
)
public void listen(ConsumerRecord<String, OrderEvent> record) {
    log.info(
        "topic={}, partition={}, offset={}, key={}",
        record.topic(),
        record.partition(),
        record.offset(),
        record.key()
    );

    auditService.record(record.value());
}
~~~

ConsumerRecord provides:
- topic.
- partition.
- offset.
- key and value.
- timestamp.
- headers.
- serialized key/value sizes.

This is a useful option for tracing, auditing, offset inspection, and logic depending on Kafka metadata.

### 10.3. Receiving Headers

~~~java
@KafkaListener(
    topics = "order-events",
    groupId = "order-audit"
)
public void listen(
        @Payload OrderEvent event,
        @Header(KafkaHeaders.RECEIVED_KEY) String key,
        @Header(KafkaHeaders.RECEIVED_PARTITION) int partition,
        @Header(KafkaHeaders.OFFSET) long offset) {

    auditService.record(event, key, partition, offset);
}
~~~

Header names and data types must match the Spring Kafka version. When needing all headers or handling duplicate header names, receiving ConsumerRecord is usually clearer.

### 10.4. Receiving Acknowledgment

~~~java
@KafkaListener(
    topics = "order-events",
    groupId = "order-service"
)
public void listen(
        OrderEvent event,
        Acknowledgment acknowledgment) {

    orderService.process(event);
    acknowledgment.acknowledge();
}
~~~

Acknowledgment is only appropriate when the container is configured with a manual acknowledgment mode. With automatic modes like RECORD or BATCH, calling acknowledge manually is unnecessary.

Do not acknowledge before business side effects complete. If the offset is committed before the database transaction succeeds, a consumer crash can prevent the record from being redelivered.

## 11. Record Listeners and Batch Listeners

By default, listeners process one record at a time. A batch listener receives a list of records from a single poll.

### 11.1. Record Listener

~~~java
@KafkaListener(
    topics = "order-events",
    groupId = "order-service",
    containerFactory = "kafkaListenerContainerFactory"
)
public void listen(ConsumerRecord<String, OrderEvent> record) {
    orderService.process(record.value());
}
~~~

Advantages:
- Per-record error handling and retries are easy to reason about.
- Can commit per record with AckMode.RECORD.
- Single-record business logic is easy to test.

Conversely, per-record listener invocation overhead can be higher at very high throughput.

### 11.2. Batch Listener

Batch factory:

~~~java
@Bean
public ConcurrentKafkaListenerContainerFactory<String, OrderEvent>
        batchFactory(
            ConsumerFactory<String, OrderEvent> consumerFactory) {

    var factory =
        new ConcurrentKafkaListenerContainerFactory<String, OrderEvent>();

    factory.setConsumerFactory(consumerFactory);
    factory.setBatchListener(true);
    factory.setConcurrency(2);

    return factory;
}
~~~

Listener receiving a batch:

~~~java
@KafkaListener(
    topics = "order-events",
    groupId = "order-batch",
    containerFactory = "batchFactory"
)
public void listenBatch(
        List<ConsumerRecord<String, OrderEvent>> records) {

    orderService.processBatch(records);
}
~~~

Batch size is influenced by available data, max.poll.records, and fetch limits. Each poll is not guaranteed to return the maximum number of records.

### 11.3. Notes on Errors in a Batch

If one record in a batch fails, the error handler needs to know which record failed and which ones were already processed. Batch listeners can use BatchListenerFailedException to indicate the failing index/record in supported Spring Kafka versions.

If the batch is written to a database in a single transaction, the entire batch can roll back. If records are processed individually, progress and commits must be managed so failed records are not skipped.

Do not adopt batch listeners purely to go faster. Measure throughput, latency, and recovery complexity before switching.

## 12. Acknowledgment Modes and Offset Commits

The Spring Kafka container manages offset commits based on the acknowledgment mode. Understand the active mode before writing a listener.

| Ack Mode | General Behavior |
|---|---|
| RECORD | Commits after each record listener invocation succeeds |
| BATCH | Commits after all records returned in a poll finish processing |
| TIME | Commits at configured time intervals |
| COUNT | Commits after a configured count of processed records |
| COUNT_TIME | Combines count and time conditions |
| MANUAL | Listener calls acknowledge; container commits using batch semantics |
| MANUAL_IMMEDIATE | Listener calls acknowledge to request immediate commit when possible |

The common default ack mode of the container is BATCH. RECORD applies only to record listeners, not batch listeners.

### 12.1. RECORD Example

~~~java
factory.getContainerProperties().setAckMode(
    ContainerProperties.AckMode.RECORD
);
~~~

After the listener processes one record successfully and returns, the container acknowledges the corresponding offset under this mode. If the listener throws an exception, the error handler governs retries/recovery and commit progress.

### 12.2. MANUAL Example

~~~java
factory.getContainerProperties().setAckMode(
    ContainerProperties.AckMode.MANUAL
);
~~~

Listener:

~~~java
@KafkaListener(
    topics = "order-events",
    groupId = "order-manual"
)
public void listen(
        OrderEvent event,
        Acknowledgment acknowledgment) {

    orderService.process(event);
    acknowledgment.acknowledge();
}
~~~

Only call acknowledge after the work being confirmed is complete. If acknowledgment is invoked from another thread or asynchronously, check async acknowledgments configuration and version constraints for your Spring Kafka release. By default, acknowledge on the listener thread after processing finishes.

### 12.3. enable.auto.commit

With listener containers, let the container manage commits instead of enabling KafkaConsumer auto-commit. Configure:

~~~yaml
spring:
  kafka:
    consumer:
      enable-auto-commit: false
~~~

If auto-commit runs independently of business processing, offsets can advance before side effects finish, increasing the risk of lost processing on a crash.

### 12.4. Offset Is the Next Position to Read

Kafka stores the next offset to read, not the last processed offset. If record offset 10 is processed, commit offset 11.

With asynchronous processing, do not commit past unfinished records. For example, if offset 10 is still in flight while offset 11 finishes, you cannot safely commit offset 12.

## 13. Error Handlers and Retries in the Container Factory

Listener methods can throw exceptions. Spring Kafka uses CommonErrorHandler to handle errors from listener containers.

Example using DefaultErrorHandler and a DLT recoverer:

~~~java
@Bean
public DefaultErrorHandler kafkaErrorHandler(
        KafkaTemplate<Object, Object> template) {

    DeadLetterPublishingRecoverer recoverer =
        new DeadLetterPublishingRecoverer(
            template,
            (record, exception) ->
                new TopicPartition(
                    record.topic() + ".DLT",
                    record.partition()
                )
        );

    FixedBackOff backOff = new FixedBackOff(
        1_000L,
        2L
    );

    DefaultErrorHandler handler =
        new DefaultErrorHandler(recoverer, backOff);

    handler.addNotRetryableExceptions(
        IllegalArgumentException.class
    );

    return handler;
}
~~~

Attach the handler to the factory:

~~~java
factory.setCommonErrorHandler(kafkaErrorHandler);
~~~

In this example, the record is retried a bounded number of times with backoff. Once retries are exhausted, the recoverer publishes to the DLT using the matching topic and partition. The DLT needs a matching partition count if preserving the source partition mapping.

This is a general configuration example. Check your Spring Kafka version, KafkaTemplate serializers, and actual exception policy.

### 13.1. Deserialization Errors Occur Before the Listener

If JSON or Avro deserialization fails, the listener method may never be invoked. Configure ErrorHandlingDeserializer or an equivalent mechanism so deserialization exceptions are routed to the error handler.

Example JSON deserializer delegate:

~~~yaml
spring:
  kafka:
    consumer:
      key-deserializer: org.springframework.kafka.support.serializer.ErrorHandlingDeserializer
      value-deserializer: org.springframework.kafka.support.serializer.ErrorHandlingDeserializer
      properties:
        spring.deserializer.key.delegate.class: org.apache.kafka.common.serialization.StringDeserializer
        spring.deserializer.value.delegate.class: org.springframework.kafka.support.serializer.JsonDeserializer
        spring.json.value.default.type: com.example.orders.OrderEvent
        spring.json.trusted.packages: com.example.orders
~~~

When deserialization fails, Spring Kafka passes error details in headers for the error handler/recoverer to handle. Design the DLT publisher to preserve raw bytes when the value cannot be materialized into an OrderEvent.

### 13.2. Blocking Retry and Retry Topics

DefaultErrorHandler can retry within the current processing flow. Spring Kafka also provides @RetryableTopic to move records to retry topics and retry after a delay.

Retry topics allow the main listener to continue, but later events for the same key may be processed before the event being retried. If strict ordering is needed, use bounded blocking retries or aggregate version/holdback checks to prevent out-of-order updates.

Never retry indefinitely on the listener thread. Retries need exception classification, attempt limits, backoff, DLT, and alerting.

## 14. Per-Endpoint Listener Configuration

Consumer properties can be overridden for an individual listener via properties:

~~~java
@KafkaListener(
    topics = "priority-orders",
    groupId = "priority-order-service",
    properties = {
        "max.poll.records=20",
        "max.poll.interval.ms=300000"
    }
)
public void listenPriority(OrderEvent event) {
    priorityService.process(event);
}
~~~

These properties add to or override consumer properties per the rules of your Spring Kafka version. Avoid scattering undocumented overrides across listeners.

If an endpoint needs a different deserializer or batch mode, a dedicated container factory is usually easier to manage.

## 15. Managing Listener Containers with KafkaListenerEndpointRegistry

Spring Kafka registers listener containers so applications can manage their lifecycle.

Example:

~~~java
@Component
public class ListenerControlService {

    private final KafkaListenerEndpointRegistry registry;

    public ListenerControlService(
            KafkaListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public void pauseOrderListener() {
        MessageListenerContainer container =
            registry.getListenerContainer("order-listener");

        if (container != null) {
            container.pause();
        }
    }

    public void resumeOrderListener() {
        MessageListenerContainer container =
            registry.getListenerContainer("order-listener");

        if (container != null) {
            container.resume();
        }
    }
}
~~~

The listener needs a matching id:

~~~java
@KafkaListener(
    id = "order-listener",
    topics = "order-events",
    groupId = "order-service"
)
public void listen(OrderEvent event) {
    orderService.process(event);
}
~~~

Pause/resume is useful when downstream is overloaded or maintenance is needed. Pausing a container does not close the consumer; the container still polls to maintain group membership and process group state. Do not invoke KafkaConsumer operations directly from arbitrary threads.

### 15.1. autoStartup

You can defer starting a listener:

~~~java
@KafkaListener(
    id = "delayed-listener",
    topics = "order-events",
    groupId = "order-delayed",
    autoStartup = "false"
)
public void listen(OrderEvent event) {
    process(event);
}
~~~

Then control it via KafkaListenerEndpointRegistry. Only use this when startup sequencing is genuinely required; a stopped listener accumulates lag.

## 16. Creating Topics with NewTopic Beans

Spring Kafka supports declaring topics via KafkaAdmin and NewTopic:

~~~java
@Bean
public NewTopic orderEventsTopic() {
    return TopicBuilder.name("order-events")
        .partitions(6)
        .replicas(3)
        .build();
}
~~~

The replication factor must match the number of brokers in the cluster. For instance, 3 replicas cannot succeed on a single-broker cluster.

In production, topics may be managed by platform teams or infrastructure-as-code workflows. If applications create topics themselves, align ACL permissions and prevent multiple services from conflicting over topic configs.

Do not arbitrarily alter partition counts in startup code if doing so disrupts key-based ordering/partition mapping.

## 17. Transactions and Acknowledgment in Spring Kafka

Spring Kafka supports a transaction manager so producers can send multiple records in a single Kafka transaction. Listener containers can participate in Kafka transactions when configured with a transaction-capable producer factory and the corresponding transaction manager.

Concepts to distinguish:

- Acknowledgment/offset commit records consumer progress.
- A Kafka transaction can combine output records and input offsets in the same transaction.
- A database transaction is not automatically part of a Kafka transaction.
- Kafka exactly-once does not automatically cover external HTTP or database side effects.

For Kafka-to-Kafka consume-transform-produce processing, transactions can make outputs and offsets commit atomically. Downstream consumers need isolation.level=read_committed if they should only read committed transactions.

If a listener updates a database and then commits a Kafka offset, you still need idempotency or inbox/outbox patterns to handle crashes between the two systems. Do not acknowledge early just because the producer sent output; understand the transaction boundary and container configuration.

## 18. Observing Consumer Groups and Listeners

A healthy listener needs observability at both the Spring and Kafka layers.

Important signals:

- Listener endpoint ID.
- Group ID and client ID.
- Topic, partition, and offset.
- Consumer lag per partition.
- Records received and successfully processed.
- Processing latency p95/p99.
- Commit latency and commit failures.
- Retry count and DLT count.
- Rebalance count and duration.
- Consumer poll interval and heartbeat health.
- Number of running child containers.

You can use the kafka-consumer-groups CLI:

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group order-service
~~~

Inspect members, assignments, current offsets, log end offsets, and lag. Exact JMX or Micrometer metric names depend on the Kafka client, Spring Kafka, and exporter versions in use.

### 18.1. clientIdPrefix Helps Identify Consumer Instances

With high listener concurrency, setting clientIdPrefix helps distinguish individual consumer instances in logs and metrics.

~~~java
@KafkaListener(
    id = "order-listener",
    clientIdPrefix = "order-worker",
    topics = "order-events",
    groupId = "order-service",
    concurrency = "3"
)
public void listen(OrderEvent event) {
    orderService.process(event);
}
~~~

Monitoring per client helps pinpoint which instance has slow polls, slow processing, or high lag.

## 19. Testing @KafkaListener

Do not test a listener merely by calling its method directly. You must test publishing records, deserialization, container delivery, and the resulting side effects.

### 19.1. Testing with EmbeddedKafka

Spring Kafka provides spring-kafka-test and EmbeddedKafka to run an embedded broker during tests.

Example test dependency:

~~~xml
<dependency>
    <groupId>org.springframework.kafka</groupId>
    <artifactId>spring-kafka-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

A test can use @EmbeddedKafka and KafkaTemplate to send an event, then wait for the listener to persist results.

~~~java
@SpringBootTest
@EmbeddedKafka(
    partitions = 1,
    topics = {"order-events"}
)
class OrderListenerTest {

    @Autowired
    private KafkaTemplate<String, OrderEvent> kafkaTemplate;

    @Autowired
    private OrderRepository repository;

    @Test
    void shouldProcessOrderEvent() {
        OrderEvent event = new OrderEvent(
            "evt-1",
            "order-42",
            "CREATED"
        );

        kafkaTemplate.send(
            "order-events",
            event.orderId(),
            event
        );

        await().atMost(Duration.ofSeconds(10))
            .untilAsserted(() ->
                assertThat(repository.existsById("order-42"))
                    .isTrue()
            );
    }
}
~~~

This is an illustrative example; provide the beans, serializers, repository, and awaitility library matching your project. Avoid long Thread.sleep calls for test synchronization when conditional waiting is possible.

### 19.2. Testing with Testcontainers

Testcontainers is useful when testing against a real Kafka broker in a container with production-like settings. Tests should verify:

- Group ID and assignment.
- Key/value deserialization.
- Record listeners and batch listeners.
- Ack modes and offsets after restarts.
- Retries and DLT.
- Rebalances when a consumer stops.
- Concurrency across multiple partitions.
- Transactional listeners if the application uses Kafka transactions.

EmbeddedKafka is fast for in-process integration tests; Testcontainers is helpful when verifying real broker and container environment behavior.

## 20. Comprehensive Example: Record and Group Order Listener

A basic setup includes application properties:

~~~yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    consumer:
      group-id: order-service
      enable-auto-commit: false
      auto-offset-reset: earliest
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.springframework.kafka.support.serializer.JsonDeserializer
      properties:
        spring.json.value.default.type: com.example.orders.OrderEvent
        spring.json.trusted.packages: com.example.orders
    listener:
      concurrency: 3
      ack-mode: record
~~~

Listener:

~~~java
@Component
public class OrderListener {

    private final OrderService orderService;

    public OrderListener(OrderService orderService) {
        this.orderService = orderService;
    }

    @KafkaListener(
        id = "order-listener",
        topics = "order-events",
        groupId = "order-service",
        clientIdPrefix = "order-consumer"
    )
    public void onMessage(
            ConsumerRecord<String, OrderEvent> record) {

        orderService.process(
            record.key(),
            record.value()
        );
    }
}
~~~

With a six-partition topic and concurrency of three, the group assigns roughly two partitions per consumer under balanced assignment. Events with the same key go to the same partition if the producer uses consistent key bytes and partitioning rules. The listener processes sequentially on each consumer thread; there is no global order across partitions.

If an endpoint needs different concurrency, declare the concurrency attribute on @KafkaListener or create a dedicated container factory.

## 21. Common Configuration Mistakes

- **Omitting group ID:** consumers may lack group.id and fail to join groups as intended.
- **Confusing id with groupId:** id manages the endpoint; groupId identifies the consumer group.
- **Setting concurrency higher than partition count:** extra consumers do not increase topic parallelism.
- **Using the wrong containerFactory:** listener receives data types incompatible with the deserializer or batch mode.
- **Enabling batch listener on a single-payload method:** incompatible listener signature.
- **Committing offsets before side effects:** crashes can lose business processing.
- **Accidentally enabling auto-commit:** offsets may advance before the listener completes.
- **Not configuring ErrorHandlingDeserializer:** deserialization errors occur before the listener and bypass expected error flows.
- **Sharing one group ID across two independent applications:** the two applications split partitions instead of each receiving the full stream.
- **Retrying indefinitely:** one failing record can block a partition and spike lag.
- **Using an overly broad topicPattern:** listeners may inadvertently subscribe to internal or DLT topics.
- **Creating topics with replication factor exceeding broker count:** topic creation fails.
- **Calling KafkaConsumer from external threads:** violates thread safety and container lifecycle.
- **Not monitoring rebalances:** deployments or autoscaling can repeatedly disrupt the group.

## 22. Pre-Production Listener Checklist

| Item | Question to Verify |
|---|---|
| Dependency | Are Spring Boot and Spring Kafka versions compatible? |
| Annotation | Is @EnableKafka or annotation infrastructure enabled? |
| ConsumerFactory | Are bootstrap servers, deserializers, security, and group properties correct? |
| Container factory | Are record/batch mode and error handler configured properly? |
| Listener | Does the method signature match the expected payload and metadata? |
| Group ID | Do independent services use separate consumer groups? |
| Concurrency | Does consumer count match partition count and downstream capacity? |
| Offset | Do ack mode and auto-commit align with side effects? |
| Retry | Are exceptions classified, retries bounded, and DLT configured? |
| Ordering | Do keys and listener concurrency preserve ordering requirements? |
| Lifecycle | Are pause/resume and shutdown behaviors appropriate? |
| Monitoring | Are lag, processing latency, rebalance, and DLT alerts in place? |
| Testing | Are deserialization, offsets, retries, concurrency, and restarts tested? |

## 23. Conclusion

@KafkaListener declares record processing; the listener container performs polling and manages consumer lifecycles; the container factory defines container creation, concurrency, acknowledgment, and error handling. Consumer groups determine how instances partition work and track read progress independently of other groups.

When designing listeners, distinguish listener ID from group ID, choose record or batch listeners appropriately, size concurrency by partition count, disable auto-commit when the container manages offsets, and acknowledge records only after side effects finish. For errors, configure bounded error handlers and DLTs; for operations, monitor lag, rebalances, and processing latency.

A production-ready listener must be tested as a complete integrated flow: the producer sends a record, serializers/deserializers produce the right types, the container invokes the listener, business logic completes, offsets commit, and errors recover per policy.
