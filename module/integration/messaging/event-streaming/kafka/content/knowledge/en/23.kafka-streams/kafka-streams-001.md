# Kafka Streams as an Application Library and Standalone Deployment

Kafka Streams is a Java library for building applications that continuously process data from Kafka. Developers declare the processing flow in code, package the application like a normal Java program, and run it on a virtual machine, container, or existing deployment platform.

Kafka Streams is not a separate server cluster to install and operate like Kafka brokers. Nor is it a resource orchestration service. The library runs inside the application's JVM, using Kafka producers, consumers, and internal topics to coordinate multiple instances, distribute work, store state, and recover from failures.

This distinction shapes how you design and deploy:

- **Kafka broker** stores records, serves producers/consumers, and provides replication, transactions, metadata, and group coordination.
- **Kafka Streams library** resides in the Java application and executes the data processing topology.
- **Streams application instance** is a JVM process running an application that uses the library.
- **Stream task** is the unit of work created from input partitions and distributed across instances/threads.
- **Internal topics** store changelogs, repartitions, and coordination data required by the Streams application.

This lesson explains the boundary between the library and deployment processes, how to write a topology, configure the application ID, scale instances, manage state stores, and operate a standalone Kafka Streams application.

## 1. What is Kafka Streams?

Kafka Streams is a Java client library that provides a stream processing API. An application reads records from one or more Kafka topics, applies transformations, and can write results to another topic or interact with external systems.

A stream is an unbounded dataset with no fixed endpoint. Records continue to be appended over time. A Streams application can process records individually, filter, transform, join, group, aggregate, or produce windowed results.

For example, an e-commerce system has the following topics:

- **orders**: order-created events.
- **payments**: payment events.
- **customers**: customer information in changelog form.
- **order-enriched**: order events enriched with customer data.
- **daily-revenue**: total revenue per day.

A Kafka Streams application can read orders, join them with the customer table, calculate daily total revenue, and write the results to order-enriched or daily-revenue.

~~~mermaid
flowchart LR
    A["orders topic"] --> D["Kafka Streams application"]
    B["customers topic"] --> D
    C["payments topic"] --> D
    D --> E["order-enriched topic"]
    D --> F["daily-revenue topic"]
~~~

The application uses Kafka as the transport and event storage layer. State for join/aggregate operations is managed using local state stores, while Kafka stores changelogs to restore state when tasks move to another instance.

## 2. Library, Application, and Server Are Three Different Concepts

### 2.1. Kafka Streams Is an Embedded Library

When adding the **kafka-streams** dependency to a Java project, the code can use APIs such as:

- **StreamsBuilder** to build a topology using the DSL.
- **KStream**, **KTable**, and **GlobalKTable** to model data.
- **Topology** to represent the processing graph.
- **KafkaStreams** to start, monitor, and close the runtime.
- **Processor API** to write custom processors.
- State store API to store and query local state.

The application manages the lifecycle of the KafkaStreams object, configures Kafka connections, handles shutdown, and packages the artifact itself.

### 2.2. There Is No Separate Kafka Streams Server

There is no need to install a standalone Kafka Streams daemon on a cluster and submit topologies to it. There is no job submission step to a Streams server cluster managed by Apache Kafka.

A Java process instantiates KafkaStreams from the topology and config, then calls start(). When more capacity is needed, deploy additional processes of the same application with the same application.id. Instances join the group and share tasks via Kafka coordination.

### 2.3. What Does Standalone Deployment Mean?

In the context of this lesson, standalone deployment means packaging a Streams application as an artifact that can run independently as a Java service:

- Run with java -jar or java -cp.
- Run as a service managed by systemd or Windows Service.
- Run inside a Docker container.
- Run multiple replicas in Kubernetes or a similar container platform.
- Run on VMs or bare-metal machines.

This is a way of deploying application processes. It is not a broker mode or a special server mode of Kafka Streams.

### 2.4. Responsibility Boundaries

| Component | Responsibility |
|---|---|
| Kafka broker cluster | Record storage, replication, transactions, metadata, and group coordination |
| Kafka Streams library | Building and running the topology, creating tasks/threads, processing records, managing state stores |
| Java application | Configuration, startup, lifecycle handling, logging, health, and business integration |
| Deployment platform | Providing CPU/RAM/disk, process restarts, networking, secrets, and rollouts |
| Operator | Managing topics, ACLs, replication, monitoring, capacity, and recovery policies |

Kafka Streams does not replace Kafka brokers. If brokers go down, the Streams application has nowhere to read/write data; if the Streams application stops, brokers still retain records and other instances can continue processing.

## 3. Kafka Streams vs. Kafka Connect and Custom Consumers

These three options solve different needs.

| Tool | Primary Goal | Example |
|---|---|---|
| Kafka Connect | Integrating and moving data between Kafka and external systems via connectors | Reading CDC from a database, writing a topic to Elasticsearch |
| Kafka Streams | Processing, joining, and aggregating events using application logic | Calculating revenue, joining orders with customers, detecting anomalous transactions |
| Custom Kafka Consumer API | Manually controlling the record polling and processing loop | A simple worker calling a REST API for each event |

Kafka Connect fits when the job is primarily ingesting/exporting data using existing connectors. Kafka Streams fits when continuous processing logic with state, joins, windows, or aggregations is required. The Consumer API fits when a simple custom loop is needed and the development team wants to manage offsets, retries, state, and partition assignment themselves.

Kafka Streams uses Kafka consumers and producers under the hood but automatically manages many details such as group coordination, task assignment, offset commits, and state recovery. You should not create a separate consumer to read the same input topic while also having a Streams application read it again without clearly defining the purpose and semantics.

## 4. Kafka Streams Runtime Architecture

A Streams application consists of topology logic, stream threads, tasks, and state stores.

~~~mermaid
flowchart TB
    subgraph JVM["One Application JVM"]
        A["KafkaStreams instance"]
        B["StreamThread 1"]
        C["StreamThread 2"]
        D["Task 0"]
        E["Task 1"]
        F["Task 2"]
        G["Local state stores"]
        A --> B
        A --> C
        B --> D
        B --> E
        C --> F
        D --> G
        E --> G
        F --> G
    end
    H["Kafka input partitions"] --> D
    H --> E
    H --> F
    G <--> I["Changelog topics"]
    D --> J["Kafka output topics"]
    E --> J
    F --> J
~~~

### 4.1. Topology

A topology is a logical processing graph consisting of processor nodes connected by streams. It describes what the application needs to do:

- Source nodes read from topics.
- Processor nodes filter, transform, join, or aggregate.
- Sink nodes write to destination topics.

A topology is a logical description. When the runtime starts, Kafka Streams creates execution instances of the topology according to the assigned tasks and partitions.

### 4.2. Stream Thread

Each JVM can run one or more stream threads. The **num.stream.threads** configuration determines the number of stream processing threads in each instance; the default is 1.

Each stream thread can execute one or more tasks. Threads process different tasks and do not share mutable state stores across tasks. Kafka Streams coordinates task and partition assignment.

Increasing threads only helps when there are enough tasks and CPU/RAM/disk resources. Adding more threads does not automatically make a single partition process in parallel multiple times.

### 4.3. Task

A task is a logical unit of processing tied to a group of input partitions. Kafka Streams creates the number of tasks based on input topic partitions and the topology.

With an input topic having 6 partitions, the application can have up to 6 independent processing tasks for that flow. Each task processes records from its assigned partitions in partition order.

A task is the unit that Kafka Streams moves between stream threads and instances during a rebalance or when an instance fails.

### 4.4. Partitions Determine the Parallelism Limit

The number of input partitions is a key factor determining maximum parallelism. If there are only 3 tasks, running 10 instances does not create 10 useful processing streams; some instances may receive no tasks and remain idle.

If you want to increase parallelism, you must design the partition count, key distribution, and topology appropriately. Increasing partitions after a topic already has data also requires considering the impact on key-to-partition mapping and ordering.

## 5. Topology DSL and Processor API

Kafka Streams provides two ways to build a topology.

### 5.1. Streams DSL

The DSL provides common high-level operations:

- **filter()** and **filterNot()**: keep or drop records based on a condition.
- **map()** and **mapValues()**: transform key/value.
- **flatMap()** and **flatMapValues()**: produce multiple records from one record.
- **selectKey()**: change the key.
- **groupByKey()** and **groupBy()**: group data by key.
- **count()**, **reduce()**, and **aggregate()**: aggregate data.
- **join()**, **leftJoin()**, and **outerJoin()**: combine streams/tables.
- **to()** and **through()**: write to a topic or create an intermediate point.

Example:

~~~java
StreamsBuilder builder = new StreamsBuilder();

KStream<String, String> orders =
        builder.stream("orders");

KStream<String, String> validOrders =
        orders.filter((key, value) -> value != null)
              .filter((key, value) -> value.contains("APPROVED"));

validOrders.to("approved-orders");
~~~

The DSL fits most typical event processing pipelines. The code focuses on business intent rather than manually writing consume/process/commit loops.

### 5.2. Processor API

The Processor API is a lower-level API that lets you define custom processors, access record metadata, control forwarding, and interact with state stores.

Use the Processor API when:

- Specific processing logic is needed that cannot be expressed cleanly with the DSL.
- Access to record headers, timestamps, or metadata is needed.
- Direct management of state stores is needed.
- Scheduling punctuation by stream time or wall-clock time is needed.
- Control over emitting one or more output records is needed.

The Processor API is more flexible but requires more code, and developers must clearly understand lifecycle, state stores, and forwarding semantics.

### 5.3. Combining DSL and Processor API

A topology can start with the DSL and then call process() or processValues() to insert a custom processing step into the pipeline. This keeps most logic in the DSL and uses the Processor API only where lower-level control is genuinely needed.

## 6. KStream, KTable, and GlobalKTable

These are three important abstractions for modeling data.

| Abstraction | Meaning | Example |
|---|---|---|
| KStream<K,V> | Stream of events; each record is an independent event | OrderCreated, PaymentReceived |
| KTable<K,V> | Table of latest state by key; a new record updates the key's value | Current status of an order |
| GlobalKTable<K,V> | Table fully replicated to every Streams instance | Country table or small catalog |

### 6.1. KStream

KStream fits event logs. If the same key appears multiple times, each record remains an event to be processed.

Example:

~~~text
key=order-1, value=CREATED
key=order-1, value=PAID
key=order-1, value=SHIPPED
~~~

The three records represent three distinct events for the same order.

### 6.2. KTable

KTable represents the latest state by key. With the same sequence of records sharing a key:

~~~text
key=order-1, value=CREATED
key=order-1, value=PAID
key=order-1, value=SHIPPED
~~~

The current value of order-1 is SHIPPED. A new record updates the old value. KTables are typically built from changelog-style topics and can store state in a state store.

### 6.3. GlobalKTable

GlobalKTable reads all partitions of a topic and keeps a full copy on every Streams instance. This is useful when you need to look up by a key different from the stream's partition key or join with a small table without co-partitioning.

The trade-off is that each instance must store the entire table, read more data, and consume network, storage, and CPU. Do not use GlobalKTable for very large tables if a partitioned KTable can meet the requirements.

### 6.4. Stream-Table Duality

A stream can be viewed as the changelog of a table. A table can be viewed as a snapshot of the latest state after applying the changelog.

Kafka Streams uses this relationship to build aggregations, joins, and state stores. For example, counting orders by customer produces a KTable storing the current total for each customer ID.

## 7. Adding Kafka Streams to a Java Project

Kafka Streams is a Java library, so the project needs the Kafka Streams and corresponding Kafka client dependencies.

Maven example using Apache Kafka 4.4.0:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.apache.kafka</groupId>
        <artifactId>kafka-streams</artifactId>
        <version>4.4.0</version>
    </dependency>

    <dependency>
        <groupId>org.apache.kafka</groupId>
        <artifactId>kafka-clients</artifactId>
        <version>4.4.0</version>
    </dependency>

    <dependency>
        <groupId>org.apache.kafka</groupId>
        <artifactId>kafka-streams-test-utils</artifactId>
        <version>4.4.0</version>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

When using Spring Boot or a BOM for dependency management, let dependency management lock compatible versions and avoid overriding kafka-streams on a different release line from kafka-clients.

The application needs serializers/deserializers matching the topic wire format. Kafka Streams provides built-in Serdes such as String, Long, Integer, ByteArray, and some basic types. For JSON, Avro, or Protobuf, choose the corresponding Serde and ensure producers/consumers agree on the format.

## 8. Example of a Standalone Kafka Streams Application

The following example reads strings from the orders topic, drops null records, normalizes the content, and writes to orders-normalized.

~~~java
package com.example.streams;

import java.time.Duration;
import java.util.Locale;
import java.util.Properties;

import org.apache.kafka.common.serialization.Serdes;
import org.apache.kafka.streams.KafkaStreams;
import org.apache.kafka.streams.StreamsBuilder;
import org.apache.kafka.streams.StreamsConfig;
import org.apache.kafka.streams.Topology;
import org.apache.kafka.streams.kstream.Consumed;
import org.apache.kafka.streams.kstream.KStream;
import org.apache.kafka.streams.kstream.Produced;

public class OrdersNormalizerApplication {

    public static void main(String[] args) {
        Properties props = new Properties();
        String bootstrapServers = System.getenv().getOrDefault(
            "KAFKA_BOOTSTRAP_SERVERS",
            "localhost:9092"
        );
        String applicationId = System.getenv().getOrDefault(
            "KAFKA_STREAMS_APPLICATION_ID",
            "orders-normalizer-v1"
        );
        String stateDir = System.getenv().getOrDefault(
            "KAFKA_STREAMS_STATE_DIR",
            "/var/lib/orders-normalizer"
        );

        props.put(
            StreamsConfig.APPLICATION_ID_CONFIG,
            applicationId
        );
        props.put(
            StreamsConfig.BOOTSTRAP_SERVERS_CONFIG,
            bootstrapServers
        );
        props.put(
            StreamsConfig.DEFAULT_KEY_SERDE_CLASS_CONFIG,
            Serdes.String().getClass().getName()
        );
        props.put(
            StreamsConfig.DEFAULT_VALUE_SERDE_CLASS_CONFIG,
            Serdes.String().getClass().getName()
        );

        props.put(
            StreamsConfig.NUM_STREAM_THREADS_CONFIG,
            2
        );
        props.put(
            StreamsConfig.STATE_DIR_CONFIG,
            stateDir
        );

        StreamsBuilder builder = new StreamsBuilder();

        KStream<String, String> orders = builder.stream(
            "orders",
            Consumed.with(Serdes.String(), Serdes.String())
        );

        KStream<String, String> normalized = orders
            .filter((key, value) -> value != null)
            .mapValues(value -> value.trim().toUpperCase(Locale.ROOT));

        normalized.to(
            "orders-normalized",
            Produced.with(Serdes.String(), Serdes.String())
        );

        Topology topology = builder.build();

        System.out.println(topology.describe());

        KafkaStreams streams = new KafkaStreams(topology, props);

        streams.setStateListener((newState, oldState) -> {
            System.out.println(
                "Kafka Streams state changed from "
                    + oldState + " to " + newState
            );
        });

        Runtime.getRuntime().addShutdownHook(
            new Thread(() -> streams.close(Duration.ofSeconds(30)))
        );

        streams.start();
    }
}
~~~

The example above illustrates an application that can run standalone on a JVM. In production, you need to add security settings, exception handlers, metrics, logging, actual Serdes, and appropriate resource limits.

StreamsBuilder creates the topology. KafkaStreams initializes the runtime, joins the group by application.id, creates tasks, and starts processing. The shutdown hook calls close() to shut down clients and release resources in a controlled manner.

## 9. Key Kafka Streams Configurations

Two required configurations:

| Config | Meaning |
|---|---|
| application.id | Logical identifier of the Streams application |
| bootstrap.servers | Broker addresses to connect to the cluster |

Other commonly used configurations:

| Config | Meaning |
|---|---|
| default.key.serde | Default Serde for keys |
| default.value.serde | Default Serde for values |
| num.stream.threads | Number of stream threads in each JVM |
| state.dir | Directory storing local state stores |
| processing.guarantee | Choose at-least-once or exactly-once |
| num.standby.replicas | Number of standby state replicas for tasks |
| replication.factor | Replication factor for internal changelog/repartition topics |
| commit.interval.ms | State/offset commit interval under the chosen semantics |
| client.id | Internal client identifier prefix for observability |

### 9.1. application.id Must Be Stable Across Replicas

application.id is used as the consumer group ID, the prefix for internal topics, and the subdirectory under state.dir. All instances belonging to the same logical application must use the same value.

Example:

~~~properties
application.id=orders-enrichment-v1
bootstrap.servers=kafka-1:9092,kafka-2:9092,kafka-3:9092
~~~

If each pod generates a different application.id, they no longer share tasks. Each pod becomes a separate logical application and may read the entire input topic again, produce duplicate outputs, and create separate internal topics.

If you want two independent pipelines to read the same topic, they must have two different application IDs. If you want to scale one pipeline into multiple replicas, they must share the same application ID.

### 9.2. Do Not Manually Set group.id and enable.auto.commit

Kafka Streams manages the consumer group ID based on application.id and disables auto commit to control offsets according to processing semantics. These configurations are controlled by the library; do not try to override them like a regular KafkaConsumer.

### 9.3. state.dir

state.dir is where local state stores are saved. Each instance/process needs its own local directory to prevent multiple processes from writing to the same local store directory.

You can use a local SSD or a volume mounted to the container. If local state is lost, Kafka Streams can restore from the changelog topic, but the restore process can take time depending on state size and Kafka read throughput.

Do not use a shared network folder as a common state directory for multiple instances.

## 10. How Kafka Streams Scales Independently

Kafka Streams scales by running more instances or adding stream threads. All instances with the same application.id join one group and share tasks automatically.

Example of an input topic with 12 partitions:

| Deployment | Total stream threads | Result |
|---|---:|---|
| 1 JVM × 1 thread | 1 | One thread processes assigned tasks |
| 1 JVM × 4 threads | 4 | One process has four processing threads |
| 3 JVM × 2 threads | 6 | Six stream threads share tasks |
| 6 JVM × 2 threads | 12 | Can utilize all 12 tasks if the topology creates 12 tasks |
| 10 JVM × 2 threads | 20 | Excess threads/instances may not be assigned useful tasks |

The number of tasks created depends on input partitions and topology. Thread count is the execution capacity inside JVMs. Increasing threads or instances does not create more partitions and does not make a single partition process in parallel beyond its ordering boundary.

### 10.1. Keys and Ordering

Kafka Streams preserves record order within each partition. The key determines which partition a record is routed to when the producer uses the default partitioner.

If all events for the same order must be processed in order, use orderId as a consistent key. If the key changes mid-pipeline, a repartition topic may be needed before group/join operations.

### 10.2. Repartition Topics

Some operations require records to be repartitioned by a new key. Kafka Streams can create an internal repartition topic to write records by the new key and read them back by the new partitions.

This internal topic is part of the runtime topology. Do not delete it manually while the application is running. When configuring ACLs or replication, include internal topics.

## 11. State Stores and Recovery Capability

Many processing operations need to remember state across records:

- Total revenue per customer.
- Failed login count per account.
- Latest order status.
- Data for stream-table joins.
- Windowed calculation results.

Kafka Streams uses local state stores to hold state. State stores can be key-value stores, window stores, session stores, or custom stores.

### 11.1. Changelog Topics

When a state store is configured as fault-tolerant, Kafka Streams writes state changes to a changelog topic. If an instance fails and a task moves to another instance, the library replays the changelog to rebuild state before resuming processing.

~~~mermaid
flowchart LR
    A["Input records"] --> B["Stream task"]
    B --> C["Local state store"]
    C --> D["Changelog topic"]
    D --> E["Restore state on new instance"]
    E --> F["Task resumes"]
~~~

Changelog topics typically use log compaction to keep the latest state per key and avoid unbounded growth. Configuring replication for internal topics is part of durability design.

### 11.2. Standby Replicas

num.standby.replicas lets you maintain state store copies on other instances. When an active task moves, an instance that already has near-latest state can take over faster, reducing the time needed to restore the entire changelog.

In return, standbys require extra CPU, disk, and network to keep state updated. If you configure one standby per task, you need enough instances to distribute actives and standbys as required.

### 11.3. State Recovery and Local Disk

Local state is a cache/state for processing, while the changelog topic is the durable recovery source. If a pod restarts and preserves its volume, startup can be faster. If the volume is lost, Streams can still restore from the changelog, but catch-up time must be factored in.

Do not delete state.dir or call cleanUp() arbitrarily in production. Deleting local state removes the cache and forces a restore; deleting internal topics can destroy recovery data.

## 12. At-Least-Once and Exactly-Once

Kafka Streams supports two main processing guarantees:

| Guarantee | Behavior | When to Use |
|---|---|---|
| at_least_once | Records may be reprocessed on failure between processing and commit | Default; suitable when output/operations are idempotent |
| exactly_once_v2 | Input offsets, output Kafka records, and state updates are committed atomically in a Kafka transaction | Kafka-to-Kafka pipelines needing to avoid duplicates/lost output on retries |

Example enabling EOS:

~~~properties
processing.guarantee=exactly_once_v2
~~~

EOS v2 requires brokers supporting the corresponding transaction protocol (Kafka broker 2.5 or newer). When enabled, Kafka Streams configures producer idempotence and consumer isolation appropriately.

For solid production durability, configure appropriate replication factor and min.insync.replicas for broker topics, the transaction state topic, consumer offsets topic, and internal topics. Kafka documentation recommends replication factor 3 and min ISR 2 for production clusters.

Kafka Streams exactly-once guarantees atomicity within the scope of Kafka and Streams-managed state stores. It does not automatically cover a database outside Kafka, an HTTP API, an email service, or a payment system. If a processor triggers external side effects, an idempotency key, outbox/inbox, or separate transaction mechanism is required.

## 13. Packaging and Running a Standalone Application

### 13.1. Build JAR

With Maven:

~~~bash
mvn clean package
~~~

If using Maven Shade or Spring Boot packaging, build an artifact containing all required runtime dependencies. Verify the main class and environment configuration before deployment.

### 13.2. Running Directly on a VM or Physical Machine

Example:

~~~bash
java -jar orders-streams.jar
~~~

Processes can be managed using systemd, Windows Service, or a process supervisor. The process manager needs configured restart policies, log rotation, environment variables, and shutdown timeouts.

### 13.3. Running in a Container

A Docker image contains an appropriate JRE, the application JAR, and an entrypoint configuration:

~~~dockerfile
FROM eclipse-temurin:17-jre
WORKDIR /app
COPY target/orders-streams.jar app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

This is an example image structure. Choose the JRE according to the Java requirements of your Kafka Streams version and project build toolchain. Do not package a broker inside the same application container.

### 13.4. Running Multiple Replicas on Kubernetes

The application can be deployed using a Kubernetes Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-streams
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-streams
  template:
    metadata:
      labels:
        app: orders-streams
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: app
          image: registry.example.com/orders-streams:1.0.0
          env:
            - name: KAFKA_BOOTSTRAP_SERVERS
              value: kafka-bootstrap:9092
            - name: KAFKA_STREAMS_APPLICATION_ID
              value: orders-enrichment-v1
            - name: KAFKA_STREAMS_STATE_DIR
              value: /var/lib/kafka-streams
          volumeMounts:
            - name: streams-state
              mountPath: /var/lib/kafka-streams
      volumes:
        - name: streams-state
          emptyDir: {}
~~~

The YAML above illustrates the deployment structure, not a complete production manifest. You must add resources, security context, secrets, network policies, probes, and storage policies according to your environment.

Replicas of the same Deployment must use the same application.id. With local ephemeral storage, tasks can still recover from the changelog, but restoration may take time after pod replacement. Persistent volumes can retain local state across restarts depending on the architecture, but each replica needs its own dedicated state storage area.

### 13.5. Do Not Base Readiness Solely on Process Alive

A running JVM does not guarantee the topology is ready. You can use KafkaStreams.StateListener to track RUNNING, REBALANCING, and ERROR states and expose readiness accordingly.

Liveness and readiness must have distinct meanings:

- Liveness: whether the process is alive and able to recover on its own.
- Readiness: whether the Streams instance has joined the group, received tasks, and is ready to process.

Avoid continuous restarts simply due to brief REBALANCING states during a normal rollout.

## 14. Graceful Shutdown and Lifecycle

When deploying as a standalone service, stop signals from the OS or container runtime must be handled.

KafkaStreams.close(Duration) gives the library time to finish in-flight work and close clients. If a process is killed immediately, Kafka Streams may have to recover tasks and state when another instance takes over.

Things to keep in mind:

- Set a shutdown timeout large enough for the actual workload.
- Configure the container termination grace period longer than the expected close duration.
- Do not let business threads block shutdown indefinitely.
- Do not delete state stores in production shutdown hooks.
- Monitor rebalances and state restoration after rollouts.
- If using custom state stores or external clients, close resources according to lifecycle.

Kafka Streams has states such as CREATED, REBALANCING, RUNNING, PENDING_SHUTDOWN, NOT_RUNNING, PENDING_ERROR, and ERROR. Use a state listener to log and integrate health status.

## 15. Internal Topics and Access Permissions

Kafka Streams may create internal topics for:

- State store changelogs.
- Repartitioning between processing steps.
- Application-scoped coordination and metadata.

Internal topic names usually carry a prefix from application.id. The replication.factor configuration controls replication of changelog/repartition topics created by Streams.

In production:

- Ensure replication factor and min ISR meet durability requirements.
- Grant ACLs to the Streams application principal on input/output topics and internal topics.
- Do not grant broader permissions than necessary.
- Do not delete or modify internal topics while the application is running without a verified procedure.
- Set retention/compaction appropriate to the internal topic type.
- Monitor under-replicated partitions and internal topic creation errors.

If brokers disallow auto topic creation or ACLs are insufficient, the Streams application may fail to start or create topology resources. You can pre-create input/output topics using the cluster's topic management process.

## 16. Monitoring and Operations

Kafka Streams provides metrics and callbacks to observe runtime behavior.

### 16.1. Metrics to Monitor

| Category | Metrics to Track |
|---|---|
| Runtime | Instance count, stream threads, tasks, RUNNING/REBALANCING/ERROR state |
| Consumer | Input records rate, consumer lag, fetch latency, commit latency |
| Processing | Process latency, punctuate latency, skipped records, exception count |
| Producer | Output records rate, send errors, retry rate, transaction commit/abort |
| State | State store size, RocksDB disk usage, restore duration, changelog lag |
| Rebalance | Rebalance count, rebalance duration, task migration |
| Infrastructure | CPU, heap, GC pauses, local disk, network, broker health |

### 16.2. State Restoration

When a task moves to another instance, the state store may need to restore from the changelog. Monitor StateRestoreListener to know when restore starts, its progress, and when it finishes.

Prolonged restoration can prevent tasks from processing input. Common causes include large changelogs, slow disks, weak network, overloaded brokers, or standby replicas not close enough to the latest state.

### 16.3. Exception Handlers

Kafka Streams has handlers for different error types:

- Deserialization exception handler: records that cannot be decoded.
- Processing exception handler: errors in processing logic.
- Production exception handler: errors when sending output.
- Uncaught exception handler: exceptions escaping a stream thread.

Do not use a blanket continue policy for all errors. Skipping a poison pill might fit an analytics pipeline, but it is unsuitable if records are financial events requiring reconciliation.

## 17. Testing Topologies Before Deployment

Kafka provides the kafka-streams-test-utils artifact with TopologyTestDriver.

The test driver allows you to:

1. Create a topology from the DSL or Processor API.
2. Create test input topics with Serdes.
3. Push simulated records into the topology.
4. Read test output topics.
5. Inspect state stores.
6. Control timestamps and wall-clock time for testing windows/punctuation.

Example:

~~~java
Properties testProps = new Properties();
testProps.put(
    StreamsConfig.APPLICATION_ID_CONFIG,
    "orders-normalizer-test"
);
testProps.put(
    StreamsConfig.BOOTSTRAP_SERVERS_CONFIG,
    "dummy:9092"
);

TopologyTestDriver driver =
        new TopologyTestDriver(topology, testProps);

TestInputTopic<String, String> input =
        driver.createInputTopic(
            "orders",
            Serdes.String().serializer(),
            Serdes.String().serializer()
        );

TestOutputTopic<String, String> output =
        driver.createOutputTopic(
            "orders-normalized",
            Serdes.String().deserializer(),
            Serdes.String().deserializer()
        );

input.pipeInput("order-1", " approved ");

KeyValue<String, String> result = output.readKeyValue();

assertEquals("order-1", result.key);
assertEquals("APPROVED", result.value);

driver.close();
~~~

TopologyTestDriver tests topology logic in memory. It does not replace integration testing against a real Kafka broker. You still need to test group coordination, transactions, ACLs, replication, internal topics, restarts, and state restoration.

## 18. Lab: Writing and Running a Standalone Kafka Streams Application

Objective: create a Java application that reads events, normalizes their content, and writes to an output topic.

### Step 1: Create a Java Project

Add the kafka-streams dependency matching the Kafka client version in your environment. Create a main class to initialize StreamsBuilder, Topology, and KafkaStreams.

### Step 2: Create Input/Output Topics

Create the orders and orders-normalized topics. Use at least 3 partitions in the test environment if you want to observe task assignment.

### Step 3: Write the Topology

Read from orders, drop null values, normalize strings, and write to orders-normalized.

### Step 4: Configure application.id

Set application.id=orders-normalizer-lab. Keep the same value when running multiple instances of the same application.

### Step 5: Build and Run One Instance

Build the JAR and run it with Java. Send several records to the input topic and confirm the output topic receives the normalized data.

### Step 6: Run Another Instance

Start a second instance with the same application.id. Observe the rebalance and task assignment. Send more records to verify both instances share the work.

### Step 7: Try Stopping an Instance

Stop one process with a normal shutdown signal. Observe the remaining instance taking over tasks. Restart the stopped process and monitor the rebalance.

### Step 8: Observe Internal Topics

Inspect the internal topics created for the application ID. If the topology is stateless, there may be no changelog state stores yet; add an aggregation to observe state stores and changelog topics.

### Step 9: Try Exactly-Once

Set processing.guarantee=exactly_once_v2, verify that brokers support transactions and have appropriate replication configured. Send input records, stop an instance during controlled processing, and confirm outputs are not duplicated within the Kafka transaction scope.

### Step 10: Record the Results

Record the partition count, task count, instance count, stream thread count, application state, output records, consumer lag, and recovery time.

## 19. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| Kafka Streams is a server that needs separate installation | It is a library running inside the application JVM |
| Every pod must have its own application.id | Replicas of the same logical app share the same application.id |
| Adding instances always increases throughput | Parallelism is bounded by the number of tasks and partitions |
| A stream thread equals a task | One thread can run multiple tasks |
| Kafka Streams manages cluster CPU/RAM itself | The deployment platform still provisions and manages resources |
| State stores only live on local disk | Changelog topics support state recovery |
| Deleting state.dir is a safe way to reset an app | This forces a restore and can cause downtime; resetting requires a proper procedure |
| Exactly-once covers databases/APIs outside Kafka | Streams EOS guarantees atomicity within Kafka and state stores |
| Kafka Connect and Kafka Streams are the same | Connect integrates sources/sinks; Streams executes event processing logic |
| You can change application.id to scale | Changing the ID creates a new logical application/group |
| Embedded/test drivers prove production readiness | Integration tests with real brokers and target operational environments are required |

## 20. Pre-Production Checklist

- [ ] Confirm Kafka Streams is an embedded library in the Java application.
- [ ] Select compatible Kafka Streams and Kafka client versions.
- [ ] Define a topology with deterministic operator ordering across instances.
- [ ] Choose DSL or Processor API appropriately.
- [ ] Select Serdes matching the wire format of input/output topics.
- [ ] Set a unique application.id per logical application and share it across replicas.
- [ ] Do not override group ID or auto commit like a standard consumer.
- [ ] Calculate required partition/task counts and stream thread counts.
- [ ] Choose a separate local state.dir for each process.
- [ ] Configure replication for changelog/repartition/internal topics.
- [ ] Evaluate num.standby.replicas if fast state failover is needed.
- [ ] Choose at_least_once or exactly_once_v2 according to requirements.
- [ ] Verify EOS with transaction topics, replication factor, and min ISR.
- [ ] Package the application JAR/container and configure secrets/ACLs.
- [ ] Implement graceful shutdown with an appropriate timeout.
- [ ] Base readiness on the Streams application state.
- [ ] Monitor lag, rebalances, processing latency, state restore, and RocksDB disk usage.
- [ ] Test topologies using TopologyTestDriver.
- [ ] Run integration tests with real brokers, transactions, and restarts.
- [ ] Establish rollout/rollback procedures and manage topology evolution.

## 21. References

- [Apache Kafka 4.4 – Kafka Streams Overview](https://kafka.apache.org/44/streams/)
- [Apache Kafka 4.4 – Core Concepts](https://kafka.apache.org/44/streams/core-concepts/)
- [Apache Kafka 4.4 – Architecture](https://kafka.apache.org/44/streams/architecture/)
- [Apache Kafka 4.4 – Write a Streams Application](https://kafka.apache.org/44/streams/tutorial/)
- [Apache Kafka 4.4 – Writing a Streams Application](https://kafka.apache.org/44/streams/developer-guide/write-streams-app/)
- [Apache Kafka 4.4 – Configuring a Streams Application](https://kafka.apache.org/44/streams/developer-guide/config-streams/)
- [Apache Kafka 4.4 – Running Streams Applications](https://kafka.apache.org/44/streams/developer-guide/running-app/)
- [Apache Kafka 4.4 – Testing a Streams Application](https://kafka.apache.org/44/streams/developer-guide/testing/)
- [Apache Kafka 4.4 – StreamsConfig Javadoc](https://kafka.apache.org/44/javadoc/org/apache/kafka/streams/StreamsConfig.html)

Kafka Streams is an event-processing library embedded inside a Java application. The application can be packaged and deployed independently as a service process; multiple processes sharing the same application.id coordinate to share tasks. When designing for production, plan the topology, partitions, state stores, internal topics, processing guarantees, and JVM lifecycle together so the application can both scale and recover cleanly from failures.
