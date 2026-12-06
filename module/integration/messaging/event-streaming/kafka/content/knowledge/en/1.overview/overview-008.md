# Core APIs and the Role of Connect and Streams in the Ecosystem

Apache Kafka provides several APIs for applications to write, read, administer, and process event streams. Alongside the core client APIs, Kafka also offers two components commonly used in data architectures: **Kafka Connect** and **Kafka Streams**. Both work with topics, yet they solve different problems: Connect moves data between Kafka and external systems; Streams processes, joins, and aggregates data flowing inside Kafka.

Understanding the boundaries between components helps you pick the right tool when building Java/Spring systems: use Producer and Consumer for event exchange between services, Streams for real-time data processing, Connect for source and sink data integration, and the Admin API to automate cluster administration.

## 1. Map of APIs in the Kafka Ecosystem

Kafka can be viewed across two layers:

- **Broker communication layer:** Kafka clients send requests over the Kafka wire protocol. Producer, Consumer, AdminClient, and Kafka Streams use this communication layer to interact with the cluster.
- **Integration and operations layer:** Kafka Connect runs in separate workers, providing a REST API to manage connectors. The connectors themselves use Kafka clients under the hood to read or write topics.

On the cluster side, KRaft manages Kafka's metadata and controller quorum. This is an internal mechanism for operating cluster metadata, not an API that services call to emit events. Applications still bootstrap via broker addresses and use the Producer, Consumer, Admin, or Streams APIs; administrative operations are sent by clients over the Kafka protocol.

The diagram below shows where each component sits in a typical data flow:

```mermaid
flowchart LR
    DB1["Database / SaaS / file"]
    DB2["Data warehouse / target system"]
    CONNECT["Kafka Connect workers"]
    REST["Connect REST API"]
    APP["Java / Spring application"]
    ADMIN["AdminClient"]
    STREAMS["Kafka Streams application"]
    T1[("Topic: orders")]
    T2[("Topic: orders.valid")]

    DB1 -->|Source connector| CONNECT
    CONNECT -->|Write events| T1
    T1 -->|Consumer API| APP
    APP -->|Producer API| T1
    T1 -->|Read and process| STREAMS
    STREAMS -->|Write results| T2
    T2 -->|Sink connector| CONNECT
    CONNECT -->|Write target data| DB2
    REST -->|HTTP manage connectors| CONNECT
    ADMIN -->|Kafka protocol: administer| T1
```

In the diagram, topics are where events are stored and distributed. Producer, Consumer, Streams, and Connect all interact with topics, but their purposes and operational models differ. The Connect REST API only controls workers and connectors; it is not the default API for applications to send or receive individual messages from brokers.

## 2. Core Kafka Client APIs

### Producer API — Writing Events

The Producer API lets an application construct a `ProducerRecord` and send it to a topic. A record can include a topic, key, value, timestamp, explicit partition, and headers. Applications commonly use a key to determine the target partition. With the default partitioner, records sharing the same key generally go to the same partition, thereby preserving their order within that partition.

`send()` operates asynchronously and returns a `Future<RecordMetadata>`. Applications can receive results via callbacks instead of blocking the processing thread for each send. The returned metadata indicates the topic, partition, and offset recorded by the broker.

Java example sending a simple event:

```java
Properties props = new Properties();
props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
props.put(ProducerConfig.ACKS_CONFIG, "all");
props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, "true");

try (KafkaProducer<String, String> producer =
        new KafkaProducer<>(props)) {
    ProducerRecord<String, String> record = new ProducerRecord<>(
            "orders",
            "order-123",
            "{\"status\":\"CREATED\"}");

    producer.send(record, (metadata, exception) -> {
        if (exception != null) {
            // Log error and forward to an appropriate handling mechanism.
            exception.printStackTrace();
            return;
        }

        System.out.printf("topic=%s partition=%d offset=%d%n",
                metadata.topic(), metadata.partition(), metadata.offset());
    });
}
```

The example sets `acks=all` to require in-sync replicas (ISR) to acknowledge writes, while enabling idempotence to reduce the risk of duplicate writes from producer retries. Actual durability also depends on topic/cluster replication and `min.insync.replicas` settings. Producer idempotence also does not automatically make external business logic outside Kafka idempotent.

When designing a producer, clearly define:

- **Key:** choose a key matching the entity requiring ordering, such as `orderId` or `accountId`. Unevenly distributed keys can create hot partitions.
- **Acknowledgements and retries:** balance durability, latency, and write availability when replicas experience failures.
- **Serialization:** key/value serializers must be compatible with the format consumers expect. In larger systems, manage schemas and compatibility instead of changing JSON structures arbitrarily.
- **Callbacks and errors:** distinguish retryable errors, invalid data errors, and configuration errors; avoid silently ignoring exceptions in callbacks.

### Consumer API — Reading and Processing Events

The Consumer API allows an application to subscribe to one or more topics, receive records via `poll()`, and manage offsets. When multiple consumers share the same `group.id`, Kafka distributes the topic's partitions among group members. At any given time, a partition is assigned to at most one consumer in the same group. Different groups can read the same topic independently.

Example consumer disabling auto-commit and committing only after finishing processing a batch:

```java
Properties props = new Properties();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ConsumerConfig.GROUP_ID_CONFIG, "order-service");
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");
props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");

try (KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props)) {
    consumer.subscribe(List.of("orders"));

    while (!Thread.currentThread().isInterrupted()) {
        ConsumerRecords<String, String> records =
                consumer.poll(Duration.ofMillis(500));

        for (ConsumerRecord<String, String> record : records) {
            // Execute business logic; only consider successful once fully processed.
            processOrder(record.key(), record.value());
        }

        if (!records.isEmpty()) {
            consumer.commitSync();
        }
    }
}
```

This is an illustrative example; `processOrder` represents application logic. If processing fails before commit, the batch may be re-read. If the application succeeds in processing but stops before committing, records may also be redelivered. Thus the common model is **at-least-once** combined with idempotent processing on the consumer side. If you commit before processing finishes, the application may lose the ability to re-read records upon error.

Several concepts to distinguish:

- **Offset:** position of a record within a partition. An offset is not a topic-wide global sequence number.
- **Committed offset:** position saved by a consumer group to resume reading after a restart or rebalance.
- **`auto.offset.reset`:** used only when a group has no valid committed offset for a partition. Setting `earliest` does not automatically rewind a group that already has committed offsets.
- **`subscribe()` and `assign()`:** `subscribe()` participates in group management and rebalances; `assign()` lets the application manually assign partitions and manage distribution itself.
- **`poll()`:** both fetches data and maintains group membership liveness. Taking too long to process a batch can exceed `max.poll.interval.ms` and cause the consumer to be kicked out of the group.

Active consumers in a group cannot achieve parallelism exceeding the number of partitions assigned to the group. To increase processing capacity, examine partition count, per-record processing time, and load balance together.

### Admin API — Administering Metadata and Resources

The Admin API, typically accessed via `AdminClient`, handles cluster administration operations: creating or deleting topics, describing topics and clusters, modifying configurations, inspecting consumer groups, and managing ACLs in supported versions. This API does not replace Producer or Consumer for transmitting business data.

Example creating a topic with six partitions and a replication factor of three:

```java
Properties props = new Properties();
props.put(AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");

try (AdminClient admin = AdminClient.create(props)) {
    NewTopic orders = new NewTopic("orders", 6, (short) 3);
    admin.createTopics(List.of(orders)).all().get();
}
```

The cluster must have enough brokers to satisfy the chosen replication factor. In production applications, handle cases where topics already exist, timeouts, permission errors, and partial failures when operating on multiple resources. Admin methods usually return asynchronous results; calling `get()` in the example only clarifies waiting for the operation to finish.

## 3. Where Does Spring Kafka Fit?

Spring Kafka is the Kafka integration layer for Spring applications. It provides familiar abstractions for configuring and operating producers, consumers, and admin operations within the Spring container:

| Spring Kafka Component | Underlying Kafka API | Role |
|---|---|---|
| `KafkaTemplate` | Producer | Sends records from Spring services or components |
| `@KafkaListener` and listener container | Consumer | Receives records, manages listener and container lifecycle |
| `KafkaAdmin` | AdminClient | Declares or manages Kafka resources from the application |
| Transaction and error handler support | Producer/Consumer and container mechanisms | Integrates error handling, retries, and transactions with Spring apps |

For example, a service can use `KafkaTemplate` to send events, while a listener uses `@KafkaListener` to receive events belonging to a consumer group. These abstractions integrate dependency injection, configuration, lifecycle, and error handling in the Spring style. However, Kafka concepts like topics, partitions, keys, offsets, groups, commits, and rebalances still apply as usual.

Therefore, when reading logs or investigating production errors, you need to understand the underlying Kafka APIs beneath the abstractions. For instance, a listener failure might involve deserialization, offset commits, rebalances, or processing duration; looking only at annotations is not enough to identify the root cause.

## 4. Kafka Streams API — Processing Data in Streams

Kafka Streams is a stream processing library for Java applications. An application embeds this library inside its own process and declares a **topology** consisting of input sources, processing steps, and output sinks. Kafka Streams uses Kafka clients underneath to read input topics and write output topics, while managing work distribution by partition.

Kafka Streams fits when you need continuous data transformation, event filtering, normalization, joining multiple streams, counting, or window-based aggregation. Two main ways to build a topology are:

- **DSL (Domain Specific Language):** high-level API with operations such as `filter`, `map`, `groupByKey`, `aggregate`, `join`, `windowedBy`, and `to`. This is usually the right starting point for most pipelines.
- **Processor API:** lower-level API enabling finer control over processing flow and state store interaction when the DSL cannot express business logic cleanly.

Example of a topology reading the `orders` topic, filtering out null records, and writing valid records to another topic:

```java
Properties props = new Properties();
props.put(StreamsConfig.APPLICATION_ID_CONFIG, "order-validation");
props.put(StreamsConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(StreamsConfig.DEFAULT_KEY_SERDE_CLASS_CONFIG,
        Serdes.StringSerde.class.getName());
props.put(StreamsConfig.DEFAULT_VALUE_SERDE_CLASS_CONFIG,
        Serdes.StringSerde.class.getName());

StreamsBuilder builder = new StreamsBuilder();
KStream<String, String> orders = builder.stream("orders");

orders.filter((orderId, event) -> event != null)
      .to("orders.valid");

KafkaStreams streams = new KafkaStreams(builder.build(), props);
streams.start();
Runtime.getRuntime().addShutdownHook(new Thread(streams::close));
```

This snippet illustrates only topology structure. A real business pipeline must deserialize events into appropriate types, validate schemas and business rules, and clearly define how malformed records are handled.

### Stateful Processing and Scalability

For computations like counting orders per customer, summing revenue over time windows, or joining orders with customer state, Streams needs to store state. **State stores** can hold data locally on an instance; Kafka Streams can create changelog topics to recover state when a task moves to another instance. Certain key-changing operations or joins may also require repartition topics to route records with the same key to the right partition.

`application.id` identifies a logical Streams application and is used in consumer group coordination as well as internal resource naming. Instances running the same topology must share the same `application.id` to divide workload; independent logical applications need distinct IDs.

Streams parallelism is tied to input topic partitions. A topology cannot gain useful parallelism beyond the number of tasks allowed by input partitions. When joining or aggregating, keys and partitioning must align so related data is processed in the same place.

Kafka Streams supports event-time processing, windows, joins, state stores, and recovery mechanisms. You can configure `processing.guarantee=exactly_once_v2` when needing exactly-once guarantees for Kafka operations managed by Streams. If business logic also calls payment APIs, sends emails, or writes to systems outside Kafka, those side effects still require separate idempotency or transaction coordination mechanisms.

## 5. Kafka Connect — Integrating Kafka with External Systems

Kafka Connect is a framework and runtime for moving data between Kafka and other systems. For example, a Source Connector can read changes from a database and push them into topics; a Sink Connector can read topics and write to a data warehouse, object storage, or search engine.

Connect separates integration into distinct components:

- **Worker:** the process running connectors and tasks. Can run standalone for testing or distributed to spread tasks across multiple workers.
- **Connector:** describes the data source or sink, validates configuration, and determines which tasks need to run.
- **Task:** the execution unit performing work reading from the source or writing to the sink. `tasks.max` sets an upper limit; actual task count also depends on the connector and how the data source can be partitioned.
- **Converter:** converts keys/values between Kafka format and the representation the connector uses, such as JSON or Avro depending on configuration and plugins.
- **Single Message Transform (SMT):** performs simple per-record transformations, such as renaming fields, adding fields, or routing topics.

### Source and Sink Connectors

**Source Connectors** read data from external systems and emit records into Kafka. A connector needs to track source reading progress so it can resume after a worker restarts. For database sources, extraction can use polling, change log reading (CDC), or plugin-specific mechanisms.

**Sink Connectors** read records from Kafka and write them to target systems. Write success, retries, failed record handling, and offset commits depend on the connector and its configuration. Do not assume every connector shares the same semantics or the same exactly-once capability toward target systems.

Connect commonly runs in two modes:

| Mode | Characteristics | Use Case |
|---|---|---|
| Standalone | One worker manages configuration and tasks in a single process; typically stores offsets via local configuration | Development, testing, or small pipelines |
| Distributed | Multiple workers coordinate, distribute tasks, and store configs/status/offsets in internal Kafka topics | Environments needing scalability and worker recovery |

In distributed mode, workers belonging to the same Connect cluster must use compatible configurations and be able to access the internal topics. Design replication, access permissions, and storage capacity for these topics as part of Connect operations.

### Connect REST API — Managing Connectors

Connect workers expose an HTTP REST API to create, inspect, update, pause, restart, and delete connectors. This API controls connector lifecycle and is separate from the Kafka wire protocol that producers and consumers use to exchange records.

Commonly used endpoints:

| Endpoint | Purpose |
|---|---|
| `GET /connectors` | List connectors |
| `POST /connectors` | Create a new connector with configuration |
| `GET /connectors/{name}` | Inspect connector configuration |
| `GET /connectors/{name}/status` | Inspect connector and task status |
| `PUT /connectors/{name}/config` | Update connector configuration |
| `DELETE /connectors/{name}` | Delete a connector |
| `GET /connector-plugins` | List connector plugins recognized by the worker |

Example creating a connector via the REST API (replace `connector.class` and remaining properties with the configuration of your installed plugin):

```bash
curl -X POST http://localhost:8083/connectors \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "orders-source",
    "config": {
      "connector.class": "com.example.OrdersSourceConnector",
      "tasks.max": "2",
      "topic.prefix": "orders"
    }
  }'
```

The REST API is typically exposed on the worker's configured port; `8083` is a common default port in Kafka Connect distributions. In production environments, protect the endpoint using internal networks, authentication, and proper authorization. Do not put data source credentials into logs or repositories.

### API for Connector Developers

When no suitable plugin exists, you can write a custom connector using the Connect API. Source connectors typically implement classes such as `SourceConnector` and `SourceTask`; sink connectors implement `SinkConnector` and `SinkTask`. The connector handles translating the external system's protocol into Kafka records or vice versa, while coordinating with Connect's offset storage mechanism.

For most application teams, prefer existing connectors and operational configuration. Write custom connectors only when the source/sink protocol or progress-tracking requirements are not satisfied by available plugins.

## 6. Distinguishing Kafka Connect and Kafka Streams

Both Connect and Streams can read/write topics, yet they are designed for two different sets of responsibilities:

| Criterion | Kafka Connect | Kafka Streams |
|---|---|---|
| Goal | Connect Kafka with data sources and sinks | Process and transform event streams |
| How it is built | Install plugins, declare and manage connector configs | Write topologies in a Java application |
| Runtime unit | Workers and connector tasks | Application instances and stream tasks |
| Data processing | Moves data; SMT suits simple per-record transformations | Filter, map, join, aggregate, window, and stateful processing |
| Operations | Connect REST API manages connectors and tasks | Application manages the `KafkaStreams` lifecycle |
| Example | Sync an orders table from a DB to a topic; push a topic to a data warehouse | Sum order totals per customer in every 5-minute window |

A practical selection rule:

- If the question is **"how do we move data from system A into Kafka or from Kafka to system B?"**, look at Kafka Connect first.
- If the question is **"how do we compute, join, or produce new events from events in flight?"**, look at Kafka Streams.
- If the question is **"how does a Java service emit or receive events to execute business logic?"**, use the Producer/Consumer API or Spring Kafka.
- If the question is **"how do we create topics, check configurations, or manage metadata?"**, use the Admin API.

SMTs can perform simple transformations inside Connect, but you should not turn connector configurations into a place holding complex business logic. Conversely, there is no need to write a Streams application solely to copy data verbatim from a database into Kafka when a suitable Source Connector already meets the requirement.

## 7. Combining the APIs in a Real-World Architecture

Suppose an e-commerce system needs to sync orders from a database, validate and classify events, and then supply data to other services and an analytics warehouse. A flow can be organized as follows:

1. **Connect Source** reads order changes from the database and writes them to the `orders.raw` topic.
2. **Kafka Streams** reads `orders.raw`, validates structure and business rules, and writes valid events to `orders.valid`; invalid events can be routed to a separate topic for investigation.
3. **Consumer service** using Spring Kafka reads `orders.valid` to update order state or emit commands for a subsequent business step.
4. **Connect Sink** reads `orders.valid` and forwards data to the analytics warehouse.
5. **AdminClient or administrative tools** create topics, verify configurations, and monitor metadata as part of the deployment process.

In this architecture, every component has a clear boundary. Connect handles connectivity and data movement; Streams performs stream transformations; the Consumer service executes application business logic; the Admin API serves administration. You can modify a connector or scale Streams instances without turning the entire pipeline into a monolithic application.

## 8. Decisions to Align Across APIs

Regardless of which API you choose, several decisions must remain consistent across the entire pipeline:

**Keys and ordering.** Kafka guarantees ordering within each partition. If ordering per order or account is needed, producers must use stable keys and processing steps must not break the required partition relationship. There is no global order across multiple partitions.

**Schemas and serialization.** Producer, Consumer, Streams, and Connect must agree on how keys/values are encoded. Schema changes require compatibility rules so old and new consumers can operate together during rollouts.

**Retries and failed data.** Retries fit transient errors like timeouts or unavailable target services. Data with invalid schemas or business rule violations must be isolated, logged with cause information, and have a reprocessing workflow. Infinitely retrying a poison record can stall partition or task progress.

**Offsets and side effects.** Committing offsets too early can lose records from the consumer's perspective; committing too late can cause records to be reprocessed. When writing results back to Kafka, producer transactions and `sendOffsetsToTransaction` can coordinate outputs with input offsets. When side effects occur outside Kafka, design idempotency, outbox/inbox, or corresponding reconciliation mechanisms.

**Observability and operations.** Monitor consumer lag, ingress/egress rates, send and receive errors, rebalances, connector/task status, processing duration, disk usage, and broker health. With Connect, monitor both workers and individual tasks; with Streams, monitor instance state, tasks, state stores, and internal topics.

Once responsibility boundaries are clearly defined, the APIs can be composed into the right pipeline: client APIs for service interactions, Streams for event computation, Connect for data integration, and the Admin API for cluster administration.
