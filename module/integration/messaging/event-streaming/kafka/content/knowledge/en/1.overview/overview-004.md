# Roles and Relationships Between Producer, Broker, Topic, and Consumer

Apache Kafka organizes event exchange around a durably stored data stream. Producers create and send records into Kafka; brokers accept requests, store records, and serve read operations; topics name event streams; consumers read records to perform application work. The four components collaborate while maintaining distinct responsibilities.

In an event streaming system, the order service may emit an `OrderCreated` event, the payment service reads that event to process payment, and the analytics service reads the same stream to update reports. Services do not need to call each other directly. Kafka acts as an intermediary that stores and distributes events, allowing producers and consumers to operate more independently in time and processing capacity.

## Lesson Objectives

After this lesson, you can:

- Explain the responsibilities of producer, broker, topic, and consumer.
- Describe the path of a record from the sending application to the reading application.
- Distinguish a topic from a broker and understand why a topic can span multiple brokers.
- Explain how partitions, keys, and offsets participate in storing, routing, and reading data.
- Identify the boundary between Kafka and the business logic of a Java or Spring Kafka application.

## 1. The Four Core Components

### 1.1. Producer: The Application That Emits Events

A producer is an application or application component that creates records and sends them to a topic. Producers typically emit events after a business change has occurred, such as an order being created, a payment completing, or inventory arriving.

The producer is responsible for deciding the event content and how it is represented. A record can contain:

- **Topic:** the stream name to which the application wants to send data, such as `orders`.
- **Key:** a value that helps group related records, typically an entity ID like `orderId`.
- **Value:** the event payload, such as JSON describing the newly created order.
- **Headers:** auxiliary metadata such as correlation ID or trace context.
- **Timestamp:** the record's timestamp according to the active timestamp policy.

The producer must also configure serializers, bootstrap server addresses, send acknowledgement levels, and error handling. The producer can specify a partition explicitly, but typically lets the Kafka client's partitioner choose based on the key and topic metadata.

The producer does not need to know which consumers will receive the record. It simply sends records to Kafka according to the chosen topic and configuration. One producer can serve multiple streams, or multiple independent consumers can read the same stream.

### 1.2. Broker: The Server That Stores Data and Serves Requests

A broker is a Kafka server process participating in a cluster. Brokers receive requests from producers and consumers, store records in partition logs, return topic and partition metadata, serve read requests, and participate in replication and cluster operations.

A cluster typically consists of multiple brokers. Each broker manages a subset of topic partitions. For each partition, one broker serves as the leader to handle normal write and read requests; other brokers may hold replicas for fault tolerance. This distribution enables Kafka to scale capacity and throughput by adding brokers and distributing partitions.

Brokers do not execute business logic such as calculating order totals, authorizing payments, or sending emails. Brokers manage storage and record transport. The business meaning of the payload belongs to producers, consumers, and the event contract agreed upon by the applications.

### 1.3. Topic: Logical Name of an Event Stream

A topic is a logical name used to categorize and organize records. For example:

| Topic | Types of Events It May Contain |
|---|---|
| `orders` | Orders created, updated, or cancelled |
| `payments` | Payments requested, accepted, or declined |
| `inventory-events` | Inventory increased, decreased, or adjusted |

A topic is not a single file, nor is it synonymous with a broker. A topic is divided into one or more partitions; partitions can be distributed across multiple brokers in the cluster. Each partition is an ordered log of its own.

A topic has configurations that affect how data is stored and served, such as partition count, replication factor, retention, and cleanup policy. These settings impact scalability, durability, ordering, and data lifecycle.

### 1.4. Consumer: The Application That Reads and Processes Events

A consumer is an application or application component that reads records from one or more topics. Consumers typically use received data to update databases, call other services, build read models, send notifications, or produce analytics data.

The consumer is responsible for configuring deserializers, choosing topics or subscriptions, processing payloads, managing errors, and deciding when to commit offsets. Consumers read data from Kafka by partition position; Kafka does not delete a record simply because a consumer has read it. Data lifecycle is primarily governed by retention or cleanup policies.

A consumer can re-read data if its offset is adjusted to an earlier position and the records are still present in the log. This replay capability is useful when rebuilding read models, recovering from incidents, or deploying a new processing version.

## 2. How Do the Components Connect?

The basic flow proceeds in the following sequence:

1. A business action occurs in the producer application, such as a customer creating an order.
2. The producer creates a record containing the topic, key, value, and necessary headers.
3. The Kafka producer client fetches cluster metadata, serializes the key/value, and determines the target partition if the application did not specify one.
4. The producer sends the request to the leader broker for that partition.
5. The broker appends the record to the partition log and handles replication according to configuration. Once write acknowledgement conditions are satisfied, the broker returns the result to the producer.
6. The consumer sends fetch requests to the broker to read records from the partitions it is assigned to read.
7. The consumer deserializes the data, executes application logic, and manages offsets so it can resume reading later.

```mermaid
flowchart LR
    P[Producer\nEvent-emitting application] -->|Send record to topic| B[Broker cluster\nReceives requests & stores logs]
    B --- T[Topic\nLogical stream of partitions]
    T -->|Fetch record| C[Consumer\nReading & processing application]
    C --> D[(Target database / service)]
```

The diagram depicts logical relationships. In reality, a topic is implemented by partitions residing on brokers; producers and consumers use cluster metadata to send requests to the appropriate brokers. Producers do not send records directly to consumers, and consumers do not need to maintain connections to producers.

## 3. Topics, Partitions, and Brokers in a Cluster

A topic is the naming layer for a data stream. A partition is the ordered log unit inside a topic. A broker is the server process that stores and serves those partitions.

For example, the topic `orders` has three partitions. The cluster may distribute the partitions as follows:

```text
Kafka cluster

Broker 1                 Broker 2                 Broker 3
+------------------+     +------------------+     +------------------+
| orders-0 (leader)|     | orders-1 (leader)|     | orders-2 (leader)|
| orders-1 (replica)|    | orders-2 (replica)|    | orders-0 (replica)|
+------------------+     +------------------+     +------------------+

Topic: orders = partition 0 + partition 1 + partition 2
```

This is an example illustrating one way replicas may be distributed, not a mandatory layout for every cluster. The leader of each partition can reside on a different broker; replicas are placed according to the replication factor and the cluster's placement policy.

When a producer sends a record, the client uses metadata to know which broker is currently the leader of the target partition. When a leader changes, the client can refresh metadata and retry the request according to its retry mechanism. Consumers also fetch from the broker serving the corresponding partition.

### 3.1. Why Do Topics Need Partitions?

Partitions allow a topic to be split into multiple logs to distribute storage and processing. As a result, multiple producer requests can be handled on different partitions and consumer groups can read multiple partitions in parallel.

Kafka guarantees ordering within a single partition. If a producer writes record A and then record B to the same partition, a consumer reading that partition in log order will see A before B. Kafka does not provide a global order across different partitions.

If events for the same order need to be processed in order, producers typically use `orderId` as the key. The default partitioner can use the key to route records with the same key to the same partition, provided partitioning conditions do not change. This is an important basis for designing ordering in event streams.

### 3.2. Replication Makes Brokers Fault-Tolerant

A partition can have multiple replicas across different brokers. One replica is elected leader; replicas keeping up with the leader belong to the ISR (in-sync replicas) set. Replication allows the cluster to continue serving when a broker fails, provided remaining live replicas and write acknowledgement conditions meet configuration requirements.

Producers can configure `acks` to choose the required level of acknowledgement. With `acks=all`, the leader broker waits for replicas in the ISR to acknowledge according to Kafka's rules before returning success. `min.insync.replicas` sets the minimum ISR threshold for certain write operations. Both settings should be designed together with the replication factor to balance durability, write availability under failure, and latency.

Replication does not mean every consumer receives a separate copy. Consumers read the logical stream of a topic; Kafka manages replicas at the storage layer to protect data and maintain availability.

## 4. Consumer Groups and How Multiple Consumers Share Work

A consumer can operate standalone, but in real systems there are usually multiple instances reading the same topic. Consumer groups allow instances to coordinate processing. In a traditional group, each partition at any given time is assigned to at most one consumer in that group. A consumer can be assigned multiple partitions if there are fewer consumers than partitions.

For example, if the topic `orders` has six partitions and the group `order-projection` has three consumers, Kafka can assign two partitions to each consumer. If the group has eight consumers, some consumers will not be assigned any partition because there are only six partitions.

Different groups can read the same topic independently. For example, `order-projection` updates the order database, `fraud-detection` checks risks, and `analytics` aggregates data. One group reading a record does not make the record disappear for another group.

A consumer group stores reading progress per partition via committed offsets. An offset indicates the position from which the group intends to resume reading. Committing after successful processing helps the consumer resume from confirmed progress after a restart. If the application finishes processing without committing, records may be re-read; if it commits before processing finishes, the application risks skipping work after a crash. Therefore, offsets must be designed alongside retries, idempotency, and processing semantics.

## 5. Order Event Flow Example

Suppose an e-commerce system has three applications:

- `order-service` creates orders and emits `OrderCreated` to the `orders` topic.
- `shipping-service` reads `orders` to prepare shipments.
- `analytics-service` reads `orders` to update sales metrics.

When a customer creates order `ORD-2026-00421`, `order-service` creates a record whose key is the order ID and whose value describes the event. Kafka stores the record in the corresponding partition. Two consumer groups can read that record independently: one group handles shipping, and the other handles analytics.

```text
order-service (producer)
        |
        | key=ORD-2026-00421
        | value=OrderCreated
        v
   Topic: orders
        |
        +------------------------------+
        |                              |
        v                              v
shipping-service                analytics-service
group: shipping                 group: analytics
        |                              |
        v                              v
Create shipping request         Update reports
```

The producer does not need to call the APIs of the two consumer services to notify them about the order. Each consumer can read at its own pace, deploy independently, and replay data when needed, provided the records remain in Kafka and offsets are managed appropriately.

This example also shows that a topic is an exchange contract between applications. Producers and consumers must agree on schemas, event meanings, keys, and compatibility policies. Kafka transports and stores records; it does not automatically ensure that payloads make valid business sense.

## 6. Illustration with the Java Kafka Client

### 6.1. Producer Sending a Record

The following example sends an order event to the `orders` topic. The producer uses `orderId` as the key and a JSON string as the value. `bootstrap.servers` is the initial address for the client to discover cluster metadata; after receiving metadata, the client can send requests to the appropriate leader broker.

```java
import java.util.Properties;
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.producer.RecordMetadata;
import org.apache.kafka.common.serialization.StringSerializer;

public class OrderProducer {
    public static void main(String[] args) throws Exception {
        Properties props = new Properties();
        props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
        props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName());
        props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName());

        try (KafkaProducer<String, String> producer =
                 new KafkaProducer<>(props)) {
            ProducerRecord<String, String> record = new ProducerRecord<>(
                "orders",
                "ORD-2026-00421",
                "{\"eventType\":\"OrderCreated\","
                    + "\"orderId\":\"ORD-2026-00421\","
                    + "\"totalAmount\":1250000}"
            );

            RecordMetadata metadata = producer.send(record).get();
            System.out.printf(
                "topic=%s partition=%d offset=%d%n",
                metadata.topic(), metadata.partition(), metadata.offset()
            );
        }
    }
}
```

`send()` is asynchronous and returns a future. Calling `get()` in the example waits for the result to illustrate the metadata confirmed by Kafka; high-throughput applications typically handle callbacks or futures asynchronously rather than blocking the thread per record. Exceptions must be handled because timeouts or network errors can prevent the producer from receiving an acknowledgement, even when the write state on the broker needs further verification.

### 6.2. Consumer Reading and Processing Records

The consumer subscribes to the topic and calls `poll()` to fetch available records. The example uses a consumer group and commits manually after successfully processing a batch of records:

```java
import java.time.Duration;
import java.util.List;
import java.util.Properties;
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.serialization.StringDeserializer;

public class OrderConsumer {
    public static void main(String[] args) {
        Properties props = new Properties();
        props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
        props.put(ConsumerConfig.GROUP_ID_CONFIG, "shipping-service");
        props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName());
        props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName());
        props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");
        props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");

        try (KafkaConsumer<String, String> consumer =
                 new KafkaConsumer<>(props)) {
            consumer.subscribe(List.of("orders"));

            while (true) {
                ConsumerRecords<String, String> records =
                    consumer.poll(Duration.ofMillis(500));

                for (ConsumerRecord<String, String> record : records) {
                    System.out.printf(
                        "orderKey=%s partition=%d offset=%d value=%s%n",
                        record.key(), record.partition(),
                        record.offset(), record.value()
                    );
                    // Perform business processing and verify results here.
                }

                if (!records.isEmpty()) {
                    consumer.commitSync();
                }
            }
        }
    }
}
```

This is an illustrative example of the reading flow. In a real application, commit only after all required operations in the batch succeed and ensure appropriate exception handling. If processing produces side effects in another system, design idempotency or coordination mechanisms to handle redelivered records.

`auto.offset.reset=earliest` is only used when the group has no valid committed offset or the old offset is no longer present in the log. It does not force the consumer to re-read from the beginning on every startup. `commitSync()` saves progress for the consumer group; it does not delete records from the topic.

## 7. Spring Kafka Expresses the Same Model

Spring Kafka provides a more convenient API, yet the architectural roles remain the same. `KafkaTemplate` helps producers send records; the listener container manages the consumer loop and invokes `@KafkaListener` methods when records arrive.

Producer example:

```java
@Service
public class OrderEventPublisher {
    private final KafkaTemplate<String, String> kafkaTemplate;

    public OrderEventPublisher(KafkaTemplate<String, String> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public void publish(String orderId, String payload) {
        ProducerRecord<String, String> record =
            new ProducerRecord<>("orders", orderId, payload);

        kafkaTemplate.send(record).whenComplete((result, error) -> {
            if (error != null) {
                // Log the error and hand off to an appropriate retry policy.
                return;
            }
            RecordMetadata metadata = result.getRecordMetadata();
            // Topic, partition, and offset can be logged for tracking.
        });
    }
}
```

Consumer example:

```java
@Component
public class OrderEventListener {
    @KafkaListener(topics = "orders", groupId = "shipping-service")
    public void onOrderCreated(ConsumerRecord<String, String> record) {
        String orderId = record.key();
        String payload = record.value();
        // Validate payload and execute shipping business logic.
    }
}
```

The Spring snippets assume the application has already configured the Kafka client, serializers/deserializers, and compatible dependencies. The Spring Kafka version determines return types and API details; verify against the project's library version when integrating. Whether using the Java client directly or Spring Kafka, producers still send records to topics and consumers still read records from brokers.

## 8. Responsibility Boundaries and Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| A topic is a broker | A topic is a logical stream; a topic's partitions are stored across one or more brokers. |
| Producers send directly to consumers | Producers send records to brokers; consumers read records from brokers. The two applications do not need each other's direct addresses. |
| Brokers understand business content | Brokers handle bytes, metadata, logs, and replication; applications define and interpret payloads. |
| Once a consumer reads a record, it is deleted | Records persist according to retention/cleanup policies; consumer groups store reading progress via offsets. |
| Every consumer receives the same record in the same group | In a traditional consumer group, each partition is assigned to at most one consumer at a time; different groups can read the same record independently. |
| Kafka guarantees topic-wide ordering | Kafka guarantees ordering within each partition. To keep entity order, design keys and partitions appropriately. |
| A successful send means all consumers have finished processing | Producer acknowledgement reflects write completion per configuration; consumer processing and progress commits occur at a separate stage. |

A well-designed Kafka system separates responsibilities clearly: producers create events matching the contract; topics organize streams; brokers store, replicate, and serve requests; consumers process events and manage progress. Decisions about schemas, keys, partitions, retries, transactions, and idempotency belong to application design and system operations.

## 9. When to Consider Additional Kafka Components

Producers, brokers, topics, and consumers form the foundational model. As the system grows, other features expand how they coordinate:

- **Consumer groups and rebalances:** dividing partitions across consumer instances and adjusting when membership changes.
- **Replication and KRaft:** maintaining partition replicas and managing cluster metadata.
- **Retries, dead-letter topics, and transactions:** handling errors, controlling side effects, and coordinating data writes.
- **Spring Kafka:** integrating producers, listeners, acknowledgements, and error handlers into Spring applications.
- **Kafka Connect and Kafka Streams:** integrating Kafka with external systems or building event stream processing.
- **Metrics and operations:** monitoring throughput, latency, consumer lag, replicas, and broker health.

These features do not alter the fundamental relationships: applications emit records to topics, brokers manage partition logs, and consumer applications read records from Kafka.

## 10. Self-Check Exercise

A system has a topic `payments`, three brokers, and two consumer applications: `accounting-service` and `notification-service`. Answer the following:

1. Which application plays the producer role when emitting the `PaymentCompleted` event?
2. Does the `payments` topic have to reside on a single broker? Explain the role of partitions.
3. If the two consumer services need to process the same event for two different purposes, should they share the same consumer group or use different ones?
4. A consumer read a record but stopped before committing its offset. When it restarts, what can happen?
5. If events must be kept in order per account, which key should be considered and why?
6. Does a producer receiving a successful write acknowledgement prove that `notification-service` has sent the notification? Why or why not?

Hint: producer and consumer are application roles; brokers store and serve partitions; a topic is a stream name; consumer groups govern work sharing and offset tracking. Write success and processing success are two separate milestones.

## Conclusion

Producers emit records, topics name event streams, brokers store and serve partitions, and consumers read and process records at their own pace. Multiple brokers form a cluster to distribute partitions and replicas; multiple consumer groups can read the same topic independently. Understanding these relationships enables you to design Java/Spring Kafka event streams with clearer responsibility boundaries, ordering, replayability, and error handling.
