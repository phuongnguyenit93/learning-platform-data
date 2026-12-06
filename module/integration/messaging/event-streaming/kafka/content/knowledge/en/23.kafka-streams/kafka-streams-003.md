# StreamsBuilder, Serdes, and Application Configuration

Kafka Streams is a Java library for building stream processing applications directly on top of Kafka. An application describes the steps to read, transform, group, aggregate, and write data using a topology. StreamsBuilder is the entry point for declaring a topology with the DSL; Serdes define how keys/values convert between bytes in Kafka and Java objects; StreamsConfig provides the configuration needed to launch and operate the application.

This lesson builds an order aggregation application: reading JSON events from the orders.events topic, grouping by orderId, computing event count and total amount, storing results in a state store, and writing updates to orders.summary. Through this example, you will learn how to choose KStream/KTable, attach Serdes at each boundary, configure application.id, brokers, state directory, processing guarantees, and manage the KafkaStreams lifecycle.

## 1. Three Core Components

| Component | Role | Question It Answers |
|---|---|---|
| StreamsBuilder | Declares sources, processors, state stores, and sinks to build a topology | Which steps does the data pass through? |
| Serdes | Provides serializers and deserializers for keys/values | Which Java types convert to and from Kafka bytes? |
| StreamsConfig | Configures application, consumer, producer, state, and processing guarantees | With what identity, brokers, and semantics does the app run? |

How the three components fit together:

~~~mermaid
flowchart TD
    A[StreamsConfig<br/>application.id, brokers, Serdes defaults] --> D[KafkaStreams]
    B[StreamsBuilder<br/>source, operators, state store, sink] --> C[Topology]
    C --> D
    E[Serdes<br/>key/value byte conversion] --> B
    D --> F[Kafka topics]
    D --> G[Local state + changelog]
~~~

StreamsBuilder only describes how to process data. KafkaStreams starts the topology, creates internal consumers/producers, joins the consumer group, distributes tasks, and manages state stores.

## 2. What Is a Topology?

A topology is a processing graph consisting of:

- **Source:** reads records from one or more Kafka topics.
- **Processor/operator:** filters, maps, branches, groups, aggregates, joins, or transforms records.
- **State store:** saves local state needed by processors for aggregations or lookups.
- **Sink:** writes results to a Kafka topic.

Example order aggregation flow:

~~~text
orders.events
     |
     v
KStream<String, OrderEvent>
     |
  filter valid events
     |
  groupByKey(orderId)
     |
  aggregate
     |
  KTable<String, OrderSummary>
     |
  toStream()
     |
     v
orders.summary
~~~

A topology can be inspected before startup via builder.build() and topology.describe(). Describing the topology lets you check sources, sinks, processors, and repartition topics prior to deployment.

## 3. StreamsBuilder and Topology Declaration Operations

Create a builder:

~~~java
import org.apache.kafka.streams.StreamsBuilder;

StreamsBuilder builder = new StreamsBuilder();
~~~

Commonly used APIs:

| API | Result | When to Use |
|---|---|---|
| builder.stream(topic) | KStream<K,V> | Reading events as a stream of records |
| builder.table(topic) | KTable<K,V> | Reading a topic as a key/value table changelog |
| builder.globalTable(topic) | GlobalKTable<K,V> | Replicating an entire reference table to every instance |
| builder.build() | Topology | Finalizing the graph for execution |

Use the overload taking Consumed.with(keySerde, valueSerde) to explicitly define deserialization right at the source:

~~~java
KStream<String, OrderEvent> events = builder.stream(
        "orders.events",
        Consumed.with(Serdes.String(), orderEventSerde));
~~~

When sources carry multiple data types, declaring Serdes per source is clearer and less error-prone than relying solely on application default Serdes.

## 4. Distinguishing KStream, KTable, and GlobalKTable

KStream represents a stream of events. Each record is treated as an independent event; multiple records with the same key are still separate events.

KTable represents the latest state per key. A new record for a key updates that key's value; a record with a null value is typically interpreted as a tombstone deleting the key from the table.

GlobalKTable also represents a table by key, but is fully replicated to every instance of the application. It is convenient for lookups/joins against small reference tables, in exchange for every instance receiving all data from the global table topic.

| Characteristic | KStream | KTable | GlobalKTable |
|---|---|---|---|
| Model | Event stream | Keyed changelog/table | Full table on every instance |
| Multiple records with same key | Each record is an event | New value updates previous value | New value updates local table |
| Data distribution | By partition | By partition | Every instance receives all partitions |
| Common uses | Filter, map, event processing | Aggregations, materialized state | Lookups/joins with reference data |
| State cost | Depends on topology | Has state store when materialized | Larger memory/state footprint per instance |

Do not pick KTable merely because records have keys. Choose based on semantics: use KStream when processing every occurrence; use KTable when representing the latest state per key.

## 5. Serde, Serializer, and Deserializer

Kafka stores keys/values as bytes. Java applications work with objects, so conversion in both directions is needed:

- Serializer<T> converts a Java object into byte[] before writing to Kafka.
- Deserializer<T> converts byte[] into a Java object when reading from Kafka.
- Serde<T> packages a serializer and deserializer for the same data type.

Kafka provides built-in Serdes:

| Serde | Java Type |
|---|---|
| Serdes.String() | String |
| Serdes.ByteArray() | byte[] |
| Serdes.ByteBuffer() | ByteBuffer |
| Serdes.Integer() | Integer |
| Serdes.Long() | Long |
| Serdes.Short() | Short |
| Serdes.Double() | Double |
| Serdes.Float() | Float |
| Serdes.UUID() | UUID |

For domain types such as OrderEvent or OrderSummary, a custom Serde is required. You cannot assume Kafka Streams knows how to serialize Java records, POJOs, or collections automatically.

## 6. Default Serdes and Explicit Serdes

Default Serdes can be configured in StreamsConfig:

~~~java
properties.put(
        StreamsConfig.DEFAULT_KEY_SERDE_CLASS_CONFIG,
        Serdes.StringSerde.class);
properties.put(
        StreamsConfig.DEFAULT_VALUE_SERDE_CLASS_CONFIG,
        Serdes.StringSerde.class);
~~~

Default Serdes are used when the DSL does not receive an explicit Serde in certain operations. If a source parses JSON into Java objects while the default value Serde remains String, you must pass the JSON Serde via Consumed, Grouped, Materialized, or Produced accordingly.

Common places to attach Serdes:

| DSL API | Parameter | Purpose |
|---|---|---|
| Consumed.with(k, v) | Key/value Serde | Deserialize source topic |
| Produced.with(k, v) | Key/value Serde | Serialize sink topic |
| Grouped.with(k, v) | Key/value Serde | Serialize records during grouping/repartitioning |
| Materialized.with(k, v) | Key/value Serde | Store key/value in state store |
| Repartitioned.with(k, v) | Key/value Serde | Serialize repartition topic |

Pass explicit Serdes at critical boundaries. This is especially important when the topology handles multiple value types.

## 7. Creating a JSON Serde for Domain Types

Example using Jackson to convert Java objects to JSON bytes. For the Kafka Streams Java API, add the kafka-streams dependency matching the Kafka client version your project uses. Example:

~~~xml
<dependency>
    <groupId>org.apache.kafka</groupId>
    <artifactId>kafka-streams</artifactId>
    <version>3.9.1</version>
</dependency>
~~~

The record examples here use Java records; select JDK 17 or newer. If using Spring Boot dependency management, let Boot manage the compatible Kafka Streams version instead of pinning a separate version. Jackson databind:

~~~xml
<dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>2.18.2</version>
</dependency>
~~~

Define the event and aggregated summary:

~~~java
package com.example.streams.model;

import java.math.BigDecimal;

public record OrderEvent(
        String eventId,
        String orderId,
        BigDecimal amount
) {
}

public record OrderSummary(
        long eventCount,
        BigDecimal totalAmount
) {
}
~~~

In Java, each public top-level record should reside in its own file (OrderEvent.java and OrderSummary.java).

Shared JSON Serde:

~~~java
package com.example.streams.serde;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.kafka.common.errors.SerializationException;
import org.apache.kafka.common.serialization.Deserializer;
import org.apache.kafka.common.serialization.Serde;
import org.apache.kafka.common.serialization.Serializer;
import org.apache.kafka.common.serialization.Serdes;

import java.io.IOException;

public final class JsonSerdes {
    private JsonSerdes() {
    }

    public static <T> Serde<T> of(Class<T> type) {
        ObjectMapper mapper = new ObjectMapper();

        Serializer<T> serializer = (topic, data) -> {
            if (data == null) {
                return null;
            }
            try {
                return mapper.writeValueAsBytes(data);
            } catch (JsonProcessingException exception) {
                throw new SerializationException(
                        "Cannot serialize " + type.getName(), exception);
            }
        };

        Deserializer<T> deserializer = (topic, bytes) -> {
            if (bytes == null) {
                return null;
            }
            try {
                return mapper.readValue(bytes, type);
            } catch (IOException exception) {
                throw new SerializationException(
                        "Cannot deserialize " + type.getName(), exception);
            }
        };

        return Serdes.serdeFrom(serializer, deserializer);
    }
}
~~~

ObjectMapper is created once per Serde and reused. For types containing Instant, LocalDate, or LocalDateTime, register the Jackson Java Time module and standardize time formatting between producers and consumers.

The JSON Serde in this example is for learning and suits simple payloads. In multi-service systems, manage schema evolution systematically (for example, schema versions or a schema registry), define compatibility rules when adding/removing fields, and handle invalid payloads. Do not use Java class names as the data contract across independent systems.

## 8. Configuring StreamsConfig

StreamsConfig accepts a Properties object containing Kafka Streams settings along with forwarded consumer/producer properties. Important settings:

| Property | Meaning | Recommendation |
|---|---|---|
| application.id | Identity of the Kafka Streams application; also used as consumer group ID and prefix for internal topics | Keep stable for the same logical application |
| bootstrap.servers | Broker addresses to connect to the cluster | List multiple brokers for connection resilience |
| default.key.serde | Default key Serde | Serdes.StringSerde if keys are Strings |
| default.value.serde | Default value Serde | Choose a common type or configure explicitly per node |
| num.stream.threads | Number of stream threads per instance | Scale with CPU and runnable task count |
| state.dir | Local directory storing state stores and recovery data | Durable directory with sufficient space and write permissions |
| processing.guarantee | Processing semantics: at-least-once or exactly-once v2 | Choose based on requirements and overhead |
| replication.factor | Replication factor for internal repartition/changelog topics | Production typically uses 3 if the cluster allows |
| commit.interval.ms | Commit/flush interval under the Streams mechanism | Balance latency and overhead |
| cache.max.bytes.buffering | Record/state buffering cache capacity in supported versions | Tune according to memory and workload |
| auto.offset.reset | Policy when no valid offset exists | earliest, latest, or none per business need |

application.id is especially critical. Instances of the same logical Streams application must share the same ID to share tasks and state. Two independent topologies or dev/prod environments need distinct IDs so they do not share consumer groups and internal topics.

num.stream.threads is the number of processing threads in one instance, not the number of partitions. Kafka Streams creates tasks from source and repartition topic partitions; the number of concurrently runnable tasks is the practical topology limit. If you configure more threads than runnable tasks, some threads stay idle. To increase parallelism, examine partition counts, topology, and broker capacity before simply raising threads.

cache.max.bytes.buffering may appear in configurations of older Kafka Streams versions; in newer versions, check the supported state store cache property name (for example, statestore.cache.max.bytes). Verify against your exact Kafka Streams version rather than copying properties across versions.

## 9. Configuring the Application with Properties

Example configuration for a single-broker lab:

~~~java
Properties properties = new Properties();
properties.put(StreamsConfig.APPLICATION_ID_CONFIG, "order-summary-streams");
properties.put(StreamsConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
properties.put(StreamsConfig.DEFAULT_KEY_SERDE_CLASS_CONFIG,
        Serdes.StringSerde.class);
properties.put(StreamsConfig.DEFAULT_VALUE_SERDE_CLASS_CONFIG,
        Serdes.StringSerde.class);
properties.put(StreamsConfig.NUM_STREAM_THREADS_CONFIG, 2);
properties.put(StreamsConfig.STATE_DIR_CONFIG,
        Path.of("data/kafka-streams/order-summary").toAbsolutePath().toString());
properties.put(StreamsConfig.PROCESSING_GUARANTEE_CONFIG,
        StreamsConfig.AT_LEAST_ONCE);
properties.put(StreamsConfig.REPLICATION_FACTOR_CONFIG, (short) 1);
properties.put(StreamsConfig.COMMIT_INTERVAL_MS_CONFIG, 1000);
properties.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
~~~

replication.factor = 1 is suitable only for a single-broker lab. In a production cluster, configure internal topic replication factors appropriate to broker count and durability policy. With EXACTLY_ONCE_V2, brokers must also support transactions and internal transaction/offset topics must have corresponding replication/min ISR settings.

state.dir is a local path per instance, not a shared folder across machines. Do not allow two concurrent KafkaStreams instances to use the same state directory. If an instance is replaced, Kafka Streams can restore state from the changelog topic; fast local disks speed up restoration.

## 10. Configuring with application.properties

Basic settings can be stored in a properties file:

~~~properties
spring.kafka.streams.application-id=order-summary-streams
spring.kafka.bootstrap-servers=localhost:9092

# Kafka Streams native properties are nested under spring.kafka.streams.properties
spring.kafka.streams.properties.default.key.serde=org.apache.kafka.common.serialization.Serdes$StringSerde
spring.kafka.streams.properties.default.value.serde=org.apache.kafka.common.serialization.Serdes$StringSerde
spring.kafka.streams.properties.num.stream.threads=2
spring.kafka.streams.properties.processing.guarantee=at_least_once
spring.kafka.streams.properties.replication.factor=1
spring.kafka.streams.properties.commit.interval.ms=1000
~~~

This is Spring Boot application.properties syntax: Kafka Streams-specific settings go under the spring.kafka.streams.properties map. If using the Kafka Streams Java API directly, native properties are placed directly in Properties as in the previous section. Do not mix the two styles.

Spring Boot YAML example:

~~~yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    streams:
      application-id: order-summary-streams
      properties:
        default.key.serde: org.apache.kafka.common.serialization.Serdes$StringSerde
        default.value.serde: org.apache.kafka.common.serialization.Serdes$StringSerde
        num.stream.threads: 2
        processing.guarantee: at_least_once
        replication.factor: 1
        commit.interval.ms: 1000
~~~

The rest of this lesson uses the Kafka Streams Java API directly to clarify StreamsBuilder and the KafkaStreams lifecycle. With Spring Boot, you can declare a StreamsBuilderFactoryBean and configure the topology via beans; avoid manually creating a parallel KafkaStreams instance if the framework already manages the lifecycle.

## 11. Building the Order Aggregation Topology

Goal: each event is keyed by orderId; the application calculates total event count and total amount per order. This example uses a KStream as the source and a KTable as the aggregated state.

~~~java
package com.example.streams;

import com.example.streams.model.OrderEvent;
import com.example.streams.model.OrderSummary;
import com.example.streams.serde.JsonSerdes;
import org.apache.kafka.common.serialization.Serde;
import org.apache.kafka.common.serialization.Serdes;
import org.apache.kafka.common.utils.Bytes;
import org.apache.kafka.streams.StreamsBuilder;
import org.apache.kafka.streams.Topology;
import org.apache.kafka.streams.kstream.Consumed;
import org.apache.kafka.streams.kstream.Grouped;
import org.apache.kafka.streams.kstream.KStream;
import org.apache.kafka.streams.kstream.KTable;
import org.apache.kafka.streams.kstream.Materialized;
import org.apache.kafka.streams.kstream.Produced;
import org.apache.kafka.streams.state.KeyValueStore;

import java.math.BigDecimal;

public final class OrderSummaryTopology {
    public static final String INPUT_TOPIC = "orders.events";
    public static final String OUTPUT_TOPIC = "orders.summary";

    private OrderSummaryTopology() {
    }

    public static Topology build() {
        Serde<OrderEvent> orderEventSerde = JsonSerdes.of(OrderEvent.class);
        Serde<OrderSummary> summarySerde = JsonSerdes.of(OrderSummary.class);

        StreamsBuilder builder = new StreamsBuilder();

        KStream<String, OrderEvent> events = builder.stream(
                INPUT_TOPIC,
                Consumed.with(Serdes.String(), orderEventSerde));

        KTable<String, OrderSummary> summaries = events
                .filter((orderId, event) ->
                        orderId != null
                                && event != null
                                && event.amount() != null
                                && event.amount().signum() > 0)
                .groupByKey(Grouped.with(Serdes.String(), orderEventSerde))
                .aggregate(
                        () -> new OrderSummary(0L, BigDecimal.ZERO),
                        (orderId, event, current) -> new OrderSummary(
                                current.eventCount() + 1,
                                current.totalAmount().add(event.amount())),
                        Materialized.<String, OrderSummary,
                                KeyValueStore<Bytes, byte[]>>as("order-summary-store")
                                .withKeySerde(Serdes.String())
                                .withValueSerde(summarySerde));

        summaries.toStream().to(
                OUTPUT_TOPIC,
                Produced.with(Serdes.String(), summarySerde));

        return builder.build();
    }
}
~~~

Key points to note:

- The source declares Consumed.with to deserialize String keys and JSON values into OrderEvent.
- filter drops records missing a key or having an invalid amount before aggregating.
- groupByKey uses the existing key (orderId); if you change keys with selectKey or groupBy, Kafka Streams may need to repartition to route the same keys to the same partition.
- aggregate creates the order-summary-store state store and updates the summary per event.
- Materialized declares the state store Serdes; missing appropriate Serdes can cause errors when reading/writing state or restoring from the changelog.
- toStream().to(...) turns KTable updates into records written to the output topic.

orders.summary receives updates to the table by key, not a single final result. When an order receives another event, that order's summary is emitted again with the new count and total.

This example does not deduplicate by eventId. If a producer sends the same event twice at two different offsets, the aggregate adds it twice. To eliminate duplicates, add a state store/inbox keyed by eventId or ensure upstream emits idempotent events.

## 12. Starting KafkaStreams and Managing Its Lifecycle

builder.build() creates the topology; KafkaStreams combines the topology with configuration to execute:

~~~java
package com.example.streams;

import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.common.serialization.Serdes;
import org.apache.kafka.streams.KafkaStreams;
import org.apache.kafka.streams.StreamsConfig;
import org.apache.kafka.streams.Topology;

import java.nio.file.Path;
import java.time.Duration;
import java.util.Properties;

public final class OrderSummaryApplication {
    public static void main(String[] args) {
        Properties properties = new Properties();
        properties.put(StreamsConfig.APPLICATION_ID_CONFIG,
                "order-summary-streams");
        properties.put(StreamsConfig.BOOTSTRAP_SERVERS_CONFIG,
                System.getenv().getOrDefault(
                        "KAFKA_BOOTSTRAP_SERVERS", "localhost:9092"));
        properties.put(StreamsConfig.DEFAULT_KEY_SERDE_CLASS_CONFIG,
                Serdes.StringSerde.class);
        properties.put(StreamsConfig.DEFAULT_VALUE_SERDE_CLASS_CONFIG,
                Serdes.StringSerde.class);
        properties.put(StreamsConfig.NUM_STREAM_THREADS_CONFIG, 2);
        properties.put(StreamsConfig.STATE_DIR_CONFIG,
                Path.of("data/kafka-streams/order-summary")
                        .toAbsolutePath().toString());
        properties.put(StreamsConfig.PROCESSING_GUARANTEE_CONFIG,
                StreamsConfig.AT_LEAST_ONCE);
        properties.put(StreamsConfig.REPLICATION_FACTOR_CONFIG, (short) 1);
        properties.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");

        Topology topology = OrderSummaryTopology.build();
        System.out.println(topology.describe());

        KafkaStreams streams = new KafkaStreams(topology, properties);
        streams.setStateListener((newState, oldState) ->
                System.out.printf("Kafka Streams state: %s -> %s%n",
                        oldState, newState));

        Runtime.getRuntime().addShutdownHook(new Thread(
                () -> streams.close(Duration.ofSeconds(10)),
                "streams-shutdown"));

        streams.start();
    }
}
~~~

KafkaStreams states help monitor the lifecycle: CREATED, REBALANCING, RUNNING, PENDING_SHUTDOWN, and NOT_RUNNING. In production, pair a state listener with logging/metrics and handle thread errors according to application policy.

When stopping the process, call close(Duration) to close threads and resources gracefully. Do not delete the state directory while the application is running.

## 13. application.id and state.dir

application.id directly affects Kafka identity and resources:

- It is the consumer group ID Kafka Streams uses to coordinate instances.
- It is the prefix for internal repartition/changelog topics.
- It ties to committed offsets and topology processing progress.
- It determines whether the application resumes from old offsets or initializes as a new logical application.

Rules:

| Scenario | application.id |
|---|---|
| Multiple replicas of the same service/topology | Identical |
| Dev and production | Different |
| Two independent topologies | Different |
| Wanting to reprocess from scratch as a new logical app | Use a new ID intentionally or reset following proper procedure |

state.dir stores local state stores and recovery data per task. Each instance needs its own local directory with read/write permissions. In containers, mount an appropriate volume if you want to reduce recovery time after restarts. The changelog topic remains the source of state recovery when the local store is lost.

Do not delete the state directory or change application.id casually to "fix" an error. Doing so can cause the application to rebuild state, re-read data, or create new internal topics; evaluate the impact on offsets and output results first.

## 14. Repartition Topics and State Stores

When a topology needs to group records by a new key, Kafka Streams may create an internal repartition topic. Example:

~~~java
events
    .selectKey((oldKey, event) -> event.orderId())
    .groupByKey(Grouped.with(Serdes.String(), orderEventSerde))
    .count();
~~~

selectKey changes the key; the subsequent groupByKey requires records with the same key to sit on the same partition. Kafka Streams can insert a repartition node/topic between steps.

State stores hold aggregate, window, or join data. For persistent state stores, Kafka Streams typically creates a changelog topic to restore state after an instance failure. Internal topics are managed under application.id and require appropriate replication/retention.

You can name a state store with Materialized.as("store-name") for easier observability and querying via Interactive Queries when supported by the topology.

## 15. Processing Guarantees and Commit Configuration

Kafka Streams supports two primary semantics:

| Guarantee | Meaning | Configuration |
|---|---|---|
| At-least-once | Records may be reprocessed after a crash; app needs idempotency if side effects can repeat | StreamsConfig.AT_LEAST_ONCE |
| Exactly-once v2 | Kafka coordinates input offsets, output records, and state changelogs inside transactions | StreamsConfig.EXACTLY_ONCE_V2 |

Example enabling exactly-once v2:

~~~java
properties.put(
        StreamsConfig.PROCESSING_GUARANTEE_CONFIG,
        StreamsConfig.EXACTLY_ONCE_V2);
~~~

Exactly-once v2 applies to Kafka streams and state managed by Kafka Streams. It does not automatically include databases, HTTP calls, or external systems in the same transaction. External side effects still require inbox/outbox or idempotency.

commit.interval.ms affects the commit/flush cycle under the chosen processing guarantee. When EOS is enabled, transactions and commit semantics are managed by Kafka Streams; do not create separate producers/consumers to commit on behalf of the framework inside the same topology.

## 16. Security and Environment Configuration

In a secured cluster, add the corresponding settings to Properties:

~~~java
properties.put("security.protocol", "SASL_SSL");
properties.put("sasl.mechanism", "PLAIN");
properties.put("sasl.jaas.config", System.getenv("KAFKA_SASL_JAAS_CONFIG"));
~~~

This example only shows where settings go; mechanisms, JAAS modules, truststores, and certificates must match the cluster. Fetch secrets from a secret manager or environment variables—never hardcode them in source code or logs.

Kafka Streams principals need permissions to read source topics, write sink topics, use the corresponding consumer group, and create/read/write internal repartition/changelog topics. In ACL-enabled clusters, grant permissions scoped to application.id and required topic/group resources; do not grant broad administrative permissions if the application only processes streams.

## 17. Inspecting the Topology Before Deployment

Always print or save topology.describe() during verification:

~~~java
Topology topology = OrderSummaryTopology.build();
System.out.println(topology.describe());
~~~

Check:

- Source topics have the right names and key/value Serdes.
- Operators are in the right order.
- Repartition nodes/topics appear where expected.
- State stores have clear names and appropriate Serdes.
- Sink topics have the right names and key/value Serdes.
- No branch/filter accidentally drops business data.

A topology description shows processing structure, but does not prove runtime data validity. Test with representative records, malformed payloads, nulls/tombstones, and keys distributed across multiple partitions.

## 18. Testing Topologies with TopologyTestDriver

TopologyTestDriver lets you test the DSL without running a real Kafka broker. Add the test dependency matching the kafka-streams version:

~~~xml
<dependency>
    <groupId>org.apache.kafka</groupId>
    <artifactId>kafka-streams-test-utils</artifactId>
    <scope>test</scope>
</dependency>
~~~

Example testing an event producing a summary:

~~~java
import com.example.streams.model.OrderEvent;
import com.example.streams.model.OrderSummary;
import com.example.streams.serde.JsonSerdes;
import org.apache.kafka.common.serialization.Serdes;
import org.apache.kafka.streams.StreamsConfig;
import org.apache.kafka.streams.TestInputTopic;
import org.apache.kafka.streams.TestOutputTopic;
import org.apache.kafka.streams.TopologyTestDriver;
import org.apache.kafka.streams.KeyValue;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.util.Properties;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderSummaryTopologyTest {
    @Test
    void aggregatesOrderEvents() {
        Properties properties = new Properties();
        properties.put(StreamsConfig.APPLICATION_ID_CONFIG, "order-summary-test");
        properties.put(StreamsConfig.BOOTSTRAP_SERVERS_CONFIG, "dummy:9092");

        var orderSerde = JsonSerdes.of(OrderEvent.class);
        var summarySerde = JsonSerdes.of(OrderSummary.class);

        try (TopologyTestDriver driver = new TopologyTestDriver(
                OrderSummaryTopology.build(), properties)) {
            TestInputTopic<String, OrderEvent> input =
                    driver.createInputTopic(
                            OrderSummaryTopology.INPUT_TOPIC,
                            Serdes.String().serializer(),
                            orderSerde.serializer());

            TestOutputTopic<String, OrderSummary> output =
                    driver.createOutputTopic(
                            OrderSummaryTopology.OUTPUT_TOPIC,
                            Serdes.String().deserializer(),
                            summarySerde.deserializer());

            input.pipeInput("order-1",
                    new OrderEvent("evt-1", "order-1", new BigDecimal("120.00")));

            KeyValue<String, OrderSummary> result = output.readKeyValue();
            assertEquals("order-1", result.key);
            assertEquals(1L, result.value.eventCount());
            assertEquals(new BigDecimal("120.00"), result.value.totalAmount());
        }
    }
}
~~~

TopologyTestDriver verifies topology logic, serialization, and output in a test environment. It does not replace integration tests against real brokers to verify ACLs, partition assignment, internal topics, rebalances, transaction coordinators, or state recovery after crashes.

## 19. Common Configuration Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| ClassCastException or serialization error | Default Serde does not match node data type | Declare Consumed, Grouped, Materialized, Produced explicitly |
| Cannot deserialize JSON | Schema/payload does not match class or missing Jackson module | Check payload, type, and modules |
| State store fails to recover | Changelog/internal topic issue, incompatible state directory or Serde | Check internal topics, Serdes, and application.id |
| Two apps share offsets | Unintended duplicate application.id | Use distinct application.id values for independent apps |
| Instances contend for local state | Shared state.dir | Provide separate local directories for each instance |
| Lag grows despite simple topology | Threads/tasks, downstream sink, repartitioning, or broker bottleneck | Check task assignment, throughput, commits, and broker metrics |
| Output topic has no data | Filter drops all records, wrong sink topic, or Serde error | Print topology, inspect key/value and exceptions |
| Cannot create internal topic | Missing ACLs or replication factor exceeds broker count | Grant ACLs and configure replication matching the environment |
| Re-running produces different results | At-least-once replay or duplicate input | Use eventId deduplication/idempotency and choose suitable processing guarantee |

## 20. Lab: Running the Order Aggregation Application

### Step 1: Create Input and Output Topics

~~~bash
kafka-topics.sh --bootstrap-server localhost:9092 \
  --create --topic orders.events --partitions 3 --replication-factor 1

kafka-topics.sh --bootstrap-server localhost:9092 \
  --create --topic orders.summary --partitions 3 --replication-factor 1
~~~

Replication factor 1 is for a single-broker lab only. In a multi-broker cluster, pick an appropriate replication factor.

### Step 2: Start the Application

Build the project and run OrderSummaryApplication. Check logs for state transitioning to RUNNING and inspect the topology description to verify the source, aggregate state store, and sink.

### Step 3: Send JSON Events

Send three records keyed by orderId:

~~~text
key=order-1 value={"eventId":"evt-1","orderId":"order-1","amount":120.00}
key=order-1 value={"eventId":"evt-2","orderId":"order-1","amount":80.00}
key=order-2 value={"eventId":"evt-3","orderId":"order-2","amount":50.00}
~~~

You can use a Java producer or the console producer with parse.key=true and key.separator=: to produce keyed records.

### Step 4: Read the Results

Read the orders.summary topic and verify:

- order-1 has eventCount = 1, totalAmount = 120.00 after the first event.
- order-1 is updated to eventCount = 2, totalAmount = 200.00 after the second event.
- order-2 has eventCount = 1, totalAmount = 50.00.

The KTable emits updates; the output may contain multiple successive versions for the same key.

### Step 5: Test a Serde Error

Send an invalid JSON payload or an amount with the wrong type. Observe the deserialization error and decide on appropriate exception handling/quarantine. Do not let malformed payloads cause continuous app restarts without alerting.

### Step 6: Test Restart and State Recovery

Stop the application via the shutdown hook, then restart it with the same application.id and state.dir. Confirm the app resumes from committed offsets and recovers state. In a separate lab test, try deleting the local state directory while the app is stopped to observe state recovery from the changelog; do not do this in production.

### Step 7: Try Exactly-Once v2

Switch processing.guarantee to exactly_once_v2, ensuring brokers and internal topics support transactions. Re-run the lab and compare behavior on restarts. Kafka Streams exactly-once does not cover database/HTTP side effects.

## 21. Deployment Checklist

- application.id is stable for the same logical application and distinct across independent environments.
- bootstrap.servers points to listeners reachable by the application.
- Key/value Serdes are explicitly configured at sources, repartitions, state stores, and sinks.
- state.dir is an isolated local path with write permissions and sufficient capacity.
- Internal topic replication factor matches broker count.
- Input/output topics are provisioned with proper partition counts and retention.
- processing.guarantee is selected according to business needs and cluster capabilities.
- Graceful shutdown and KafkaStreams state monitoring are in place.
- Topology description and TopologyTestDriver tests exist.
- Integration tests cover brokers, ACLs, rebalances, and state recovery.
- Metrics exist for stream threads, tasks, consumer lag, processing latency, and state restoration.

## 22. Key Takeaways

| Concept | Takeaway |
|---|---|
| StreamsBuilder | Declares sources, operators, state stores, and sinks |
| Topology | Processing graph built from the builder |
| KStream | Event stream |
| KTable | Latest state per key |
| GlobalKTable | Table fully replicated to every instance |
| Serde | Combination of serializer and deserializer |
| Consumed / Produced | Declares Serdes at sources and sinks |
| Grouped / Materialized | Declares Serdes for grouping and state stores |
| application.id | Identifies the logical Streams application and internal resources |
| state.dir | Local state directory of an instance |
| KafkaStreams | Manages lifecycle and executes the topology |
| TopologyTestDriver | Tests topologies without a real broker |

StreamsBuilder describes the processing flow, Serdes ensure proper data type conversion, and StreamsConfig determines how the application joins the cluster and persists state. By declaring Serdes explicitly at sources, repartitions, state stores, and sinks while properly managing application.id and state.dir, your topology will be much easier to inspect, recover, and operate.
