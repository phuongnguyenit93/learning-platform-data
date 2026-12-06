# Topology, Source Nodes, Processor Nodes, and Sink Nodes

Kafka Streams turns a data processing application into a **topology** made up of nodes connected by streams of records. The three basic node types are **source nodes** to read data from Kafka topics, **processor nodes** to filter/transform/aggregate data, and **sink nodes** to write results to other topics. The topology describes the logical processing flow; the Kafka Streams runtime uses the topology and topic partitions to create tasks, distribute work across stream threads, and restore state when needed.

Understanding these three node types helps you read topology diagrams, trace where data flows, see where keys change or repartitioning occurs, identify which nodes require state stores, and verify output topics. This article uses both the Kafka Streams DSL and the Processor API to illustrate building topologies, inspecting structure, and connecting topologies to partitions and tasks at runtime.

## 1. What Is a Topology?

A topology is the processing graph declared in a Kafka Streams application. The graph contains nodes that perform operations and edges representing the flow of records from one node to another.

A simple pipeline:

```mermaid
flowchart LR
    A[(orders.raw)] --> B[Source node]
    B --> C[Processor node: validate]
    C --> D[Processor node: normalize]
    D --> E[Sink node]
    E --> F[(orders.normalized)]
```

For example, an application reads the `orders.raw` topic, drops invalid records, normalizes the order status, and writes the results to `orders.normalized`. The source node defines the input, processor nodes hold the logic, and the sink node defines the output.

Topologies are typically declared using `StreamsBuilder` (DSL) or `Topology` (Processor API). Calling `build()` creates a topology description that the runtime uses to initialize stream tasks.

A topology is the logical structure of the application, not a Kafka topic, consumer group, or thread. One node does not correspond to one thread; the same topology can execute in parallel across multiple tasks and stream threads.

## 2. The Three Basic Node Types

| Node | Role | Input | Output |
|---|---|---|---|
| Source node | Reads records from one or more Kafka topics | Topic partitions and record bytes | Key/value deserialized into application types |
| Processor node | Executes record processing logic | Records from a source or parent processor | Emits zero, one, or more records to child nodes; may update a state store |
| Sink node | Writes records to a Kafka topic | Records from a parent processor | Records serialized and sent to the target topic |

A topology can have multiple sources, processors, and sinks. A processor node can branch to multiple child nodes, or multiple branches can merge. A sink flow can write to multiple topics if the application declares multiple sink nodes; processors do not have to form a single straight line.

### Source Node

A source node is an entry point into the topology. It binds to specific topics or a set of topics matched by pattern, while specifying how to deserialize keys/values and related read settings.

A source node is typically responsible for:

- Selecting input topics.
- Deserializing keys and values using the corresponding Serdes.
- Passing records into the topology with Kafka record timestamps and metadata.
- Receiving data from the partitions assigned to the task.

Source nodes do not execute business logic themselves. If deserialization fails, the error occurs at the read/deserialization boundary before the record reaches normal processor logic.

### Processor Node

Processor nodes perform logic on records. Examples:

- `filter`: drops records that do not meet a condition.
- `map`/`mapValues`: transforms keys or values.
- `flatMap`: produces multiple records from one record.
- `groupByKey`/`aggregate`: groups records and updates state.
- `join`: combines streams or tables by key/window.
- Custom Processor API: reads/writes state stores, forwards records, schedules punctuation.

Processors can be stateless or stateful. Stateful processors use state stores to keep accumulated results; stores can be backed by a Kafka changelog to restore state when a task moves to another instance.

### Sink Node

A sink node is an exit point writing data to a Kafka topic. It specifies the destination topic, how to serialize keys/values, and can use a partitioner to decide the target partition.

Sink nodes do not write directly to databases or HTTP services. If you need to write to an external system, a Kafka Connect sink connector or separate integration component is typically used; a Kafka Streams sink node writes to a Kafka topic.

## 3. Reading a Topology in Data-Flow Direction

When reviewing a topology, trace the flow from source to sink:

1. Which topics does the source read, and how many partitions do they have?
2. What types are keys/values deserialized into?
3. Which processors filter or modify records?
4. Do any processors change keys or create repartition topics?
5. Are there stateful processors requiring state stores/changelogs?
6. Which topic does the sink write to, using which Serde and partitioner?

Example topology:

```text
orders.raw
   |
   v
source-orders
   |
   v
validate-order
   | valid
   v
normalize-status
   |
   v
sink-orders-normalized
   |
   v
orders.normalized
```

A record may be dropped at `validate-order`, routed to an error branch, or passed forward. Not every processor emits a record; a filter may forward nothing if the condition is false.

## 4. Building a Topology with the Kafka Streams DSL

The DSL provides high-level operations on `KStream`, `KTable`, and `GlobalKTable`. The application describes the transformations, and Kafka Streams creates the corresponding processor nodes in the topology.

Example reading JSON/text strings from `orders.raw`, filtering null values, trimming strings, and writing to `orders.normalized`:

```java
import org.apache.kafka.common.serialization.Serdes;
import org.apache.kafka.streams.StreamsBuilder;
import org.apache.kafka.streams.Topology;
import org.apache.kafka.streams.kstream.Consumed;
import org.apache.kafka.streams.kstream.KStream;
import org.apache.kafka.streams.kstream.Produced;

StreamsBuilder builder = new StreamsBuilder();

KStream<String, String> orders = builder.stream(
        "orders.raw",
        Consumed.with(Serdes.String(), Serdes.String()));

KStream<String, String> normalized = orders
        .filter((key, value) -> value != null)
        .mapValues(String::trim);

normalized.to(
        "orders.normalized",
        Produced.with(Serdes.String(), Serdes.String()));

Topology topology = builder.build();
System.out.println(topology.describe());
```

In this example:

- `builder.stream(...)` creates a source node reading `orders.raw`.
- `filter(...)` creates a logic processor forwarding only records with non-null values.
- `mapValues(...)` creates a processor trimming values while preserving keys.
- `to(...)` creates a sink node writing to `orders.normalized`.
- `builder.build()` finalizes the topology for the runtime.

`Consumed.with(...)` specifies input Serdes; `Produced.with(...)` specifies output Serdes. You can configure default Serdes in `StreamsConfig`, but declaring them explicitly at sources/sinks makes the topology clearer and prevents type mismatches when an application handles multiple topic types.

This is a minimal example. In a real application, you must configure `application.id`, `bootstrap.servers`, appropriate default Serdes, exception handling, state directory, and the `KafkaStreams` lifecycle.

## 5. Starting a Kafka Streams Application

After creating the topology, pass it along with configuration to `KafkaStreams`:

```java
import java.util.Properties;

import org.apache.kafka.streams.KafkaStreams;
import org.apache.kafka.streams.StreamsConfig;

Properties props = new Properties();
props.put(StreamsConfig.APPLICATION_ID_CONFIG, "orders-normalizer");
props.put(StreamsConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(StreamsConfig.DEFAULT_KEY_SERDE_CLASS_CONFIG,
        Serdes.String().getClass().getName());
props.put(StreamsConfig.DEFAULT_VALUE_SERDE_CLASS_CONFIG,
        Serdes.String().getClass().getName());

KafkaStreams streams = new KafkaStreams(topology, props);
streams.start();

Runtime.getRuntime().addShutdownHook(new Thread(streams::close));
```

`application.id` identifies a Kafka Streams application and serves as the consumer group ID and prefix for certain internal resources. Instances with the same `application.id` participate in the same logical application and share partition processing; using a different ID creates an independent application with its own progress and state.

In production, configure `state.dir`, an uncaught exception handler, a state listener, metrics reporters, and shutdown timeouts. Do not create multiple `KafkaStreams` instances in the same JVM using the same state directory without separate, proper configuration.

## 6. Source Nodes and Topic Partitions

A source node reads records from input topics. A topic can have multiple partitions, and Kafka Streams uses partitions to divide the workload into tasks that can run in parallel.

Example topic `orders.raw` with four partitions:

```text
orders.raw
  partition 0 ----+
  partition 1 ----+----> source node ----> processor chain
  partition 2 ----+
  partition 3 ----+
```

A source node is part of the logical topology; a partition is a storage/ordering unit in Kafka. A task is the runtime processing unit created from the topology and set of source partitions. A single task may process corresponding partitions from multiple source topics; the number of tasks and partition grouping depend on the source structure and partitioning requirements.

Some consequences:

- Adding partitions to an input topic can increase application parallelism once tasks are reassigned.
- Stream thread count does not create additional partitions; threads only run assigned tasks.
- Multiple tasks can run on a single stream thread.
- At any given time, a partition is processed by only one task of the same application.
- Ordering is guaranteed per partition; there is no global ordering across partitions.

Therefore, when designing source topics, select partition counts and keys aligned with desired throughput, ordering, and task count.

## 7. Serdes at Source and Sink Nodes

A Serde combines a `Serializer` and a `Deserializer`. Source nodes need deserializers to turn bytes into Java keys/values; sink nodes need serializers to turn Java keys/values into bytes.

Example with `String`:

```java
Consumed.with(Serdes.String(), Serdes.String())
Produced.with(Serdes.String(), Serdes.String())
```

For JSON, Avro, or Protobuf, use matching Serdes and manage schema/type resolution appropriately. Source Serdes must match the byte format of input topics; sink Serdes must match the contract expected by downstream consumers.

If a deserializer mismatches, the topology may fail to process records right at the source. If a sink serializer fails, processors may have run but output will not be written successfully. Track serialization/deserialization errors separately from business logic errors.

Do not use `StringSerde` to read Avro/Protobuf bytes assuming the content will look like JSON. Binary formats require their corresponding deserializers.

## 8. Stateless and Stateful Processor Nodes

Stateless processors process records without storing state across records. Examples include `filter`, `mapValues`, `selectKey`, or text normalization.

Stateful processors maintain state across multiple records. Examples:

- Counting orders per customer.
- Summing amounts over a 5-minute window.
- Maintaining a table of latest state by key.
- Joining a stream with a table or two streams by key/window.

DSL example counting events by key:

```java
KTable<String, Long> orderCounts = orders
        .groupByKey()
        .count();

orderCounts.toStream().to(
        "orders.counts",
        Produced.with(Serdes.String(), Serdes.Long()));
```

`groupByKey()` requires the current key to have valid grouping semantics. `count()` creates a state store to keep counts per key. Kafka Streams usually writes a changelog for the state store so state can be restored from Kafka after a task moves to another instance or local state is lost.

Stateful operations may create internal changelog topics; operations that change keys or repartition before grouping/joining may create repartition topics. These internal topics are part of the topology/runtime, not business output topics created directly by the user via `to()`.

## 9. Changing Keys and Repartition Nodes

The key determines the default partition when writing records and underpins many group/join operations. If a processor changes the key, records belonging to the same entity may no longer reside in the partition corresponding to the new key.

Example:

```java
KStream<String, OrderEvent> byCustomer = orders
        .selectKey((orderId, event) -> event.customerId());

KTable<String, Long> counts = byCustomer
        .groupByKey()
        .count();
```

`selectKey()` changes the logical key in the stream. Before operations requiring key co-location like `groupByKey()` or joins, Kafka Streams can insert a repartition step to write records to an internal repartition topic and read them back under the new partitioning.

Repartitioning is an internal Kafka write/read round-trip incurring serialization, network, and disk costs plus added latency. When viewing `Topology.describe()`, you can see the corresponding internal nodes/topics depending on topology and version.

Not every key change immediately writes to a repartition topic. Repartitioning is generally performed when a downstream operation requires partitioning by the new key. If you change the key and then only map/filter and sink directly, repartitioning is not necessarily triggered.

## 10. Sink Nodes and Partitioners

Sink nodes write records to destination topics. If no custom partitioner is specified, the Kafka producer uses default partitioning based on the key (when non-null) or another strategy for keyless records, depending on the producer/configuration.

Implications for ordering:

- If all events with the same `orderId` retain that key, they are usually sent to the same partition of the target topic.
- If a processor changes the key, events may go to different partitions.
- If the sink uses a custom partitioner, record distribution may differ from the default.
- If the key is null, there is no co-location guarantee by entity key.

DSL sink example:

```java
normalized.to(
        "orders.normalized",
        Produced.with(Serdes.String(), Serdes.String()));
```

If the output topic needs a different key from the input, change the key intentionally before the sink. If downstream relies on per-entity ordering, keep keys stable and verify the partitioner and topic partition count.

A sink node only produces records and sends them to a Kafka topic. It does not guarantee that downstream consumers have processed the records or that target databases have committed. If end-to-end processing guarantees are needed, you must configure processing guarantees, transactions, offsets, and downstream side effects properly.

## 11. Building Topologies Directly with the Processor API

The DSL suits common pipelines; the Processor API lets you declare source, processor, and sink nodes explicitly. The example below reads `orders.raw`, trims values, and writes to `orders.normalized`:

```java
import org.apache.kafka.common.serialization.StringDeserializer;
import org.apache.kafka.common.serialization.StringSerializer;
import org.apache.kafka.streams.Topology;
import org.apache.kafka.streams.processor.api.Processor;
import org.apache.kafka.streams.processor.api.ProcessorContext;
import org.apache.kafka.streams.processor.api.ProcessorSupplier;
import org.apache.kafka.streams.processor.api.Record;

Topology topology = new Topology();

topology.addSource(
        "orders-source",
        new StringDeserializer(),
        new StringDeserializer(),
        "orders.raw");

topology.addProcessor(
        "normalize-order",
        (ProcessorSupplier<String, String, String, String>) () ->
                new Processor<String, String, String, String>() {
                    private ProcessorContext<String, String> context;

                    @Override
                    public void init(ProcessorContext<String, String> context) {
                        this.context = context;
                    }

                    @Override
                    public void process(Record<String, String> record) {
                        if (record.value() != null) {
                            context.forward(record.withValue(record.value().trim()));
                        }
                    }
                },
        "orders-source");

topology.addSink(
        "orders-sink",
        "orders.normalized",
        new StringSerializer(),
        new StringSerializer(),
        "normalize-order");

System.out.println(topology.describe());
```

In the modern Processor API:

- `addSource()` declares the source node, topics, and deserializers.
- `addProcessor()` declares the processor node along with its parent nodes.
- `ProcessorContext` allows forwarding records and accessing metadata/attached state stores.
- `addSink()` declares the sink node, target topic, and serializers.

The code snippet uses the modern Processor API (`org.apache.kafka.streams.processor.api`). Kafka Streams also has an older Processor API in package `org.apache.kafka.streams.processor`; do not mix the two API generations in the same processor. Overload signatures can vary by Kafka Streams version, so check your project dependency's Javadoc if the compiler reports a mismatch.

## 12. Processor Nodes Can Branch and Merge

A topology does not have to be a linear chain. A processor can forward to multiple child nodes; multiple branches can be merged.

DSL example:

```java
KStream<String, OrderEvent>[] branches = orders.branch(
        (key, event) -> event.amount() >= 1_000_000,
        (key, event) -> true);

branches[0].to("orders.high-value", Produced.with(Serdes.String(), orderEventSerde));
branches[1].to("orders.standard", Produced.with(Serdes.String(), orderEventSerde));
```

The first branch receives orders with amount one million or higher; the second branch receives remaining records. `branch()` evaluates predicates in order, and a record enters the first matching branch. With newer Kafka Streams versions, current branching APIs like `split()` can be used; follow the API version in your project.

Streams of the same type can be merged:

```java
KStream<String, OrderEvent> allOrders = highValue.merge(standard);
```

Merge creates a combined logical stream; it does not establish global ordering between the two branches/partitions. Record order still depends on partitions and processing timing.

## 13. Internal Topology and Node Names

When using the DSL, Kafka Streams automatically generates processor nodes for operations. Node names can be auto-generated or set via `Named`/corresponding naming APIs. Clear names make topologies easier to read and correlate with metrics/logs.

Example:

```java
KStream<String, String> normalized = orders
        .filter((key, value) -> value != null, Named.as("filter-non-null"))
        .mapValues(String::trim, Named.as("trim-value"));
```

Topology optimization may merge or alter some intermediate nodes. Therefore, do not rely on auto-generated node names as a stable API referenced by external code. Name critical steps explicitly and inspect the topology after upgrading Kafka Streams.

## 14. Inspecting a Topology with `Topology.describe()`

`Topology.describe()` returns a `TopologyDescription` containing sub-topologies, source nodes, processor nodes, sink nodes, and their relationships. Conceptual output example:

```text
Sub-topology: 0
  Source: KSTREAM-SOURCE-0000000000 (topics: [orders.raw])
    --> KSTREAM-FILTER-0000000001
  Processor: KSTREAM-FILTER-0000000001 (stores: [])
    --> KSTREAM-MAPVALUES-0000000002
    <-- KSTREAM-SOURCE-0000000000
  Processor: KSTREAM-MAPVALUES-0000000002 (stores: [])
    --> KSTREAM-SINK-0000000003
    <-- KSTREAM-FILTER-0000000001
  Sink: KSTREAM-SINK-0000000003 (topic: orders.normalized)
    <-- KSTREAM-MAPVALUES-0000000002
```

The output above is illustrative only; node names, formatting, and sub-topology count depend on the DSL, optimizations, and version. Use the topology description to:

- Verify the right source and destination topics.
- Spot missing branches or sinks writing to the wrong topic.
- Inspect internally created repartition/changelog topics.
- Check which processors are connected to state stores.
- Compare topologies before and after code changes.

`Topology.describe()` describes logical structure, not a full dashboard of task assignment, threads, lag, or throughput. To observe runtime behavior, combine Kafka Streams metrics, state listeners, consumer groups, and broker metrics.

## 15. Sub-topologies and Repartition Boundaries

Kafka Streams may split a topology into multiple sub-topologies when repartition topics or similar boundaries exist. Each sub-topology has its own source, processor, and sink nodes. Repartition topics act as data bridges between parts of the topology.

Conceptual example:

```mermaid
flowchart LR
    A[(orders.raw)] --> B[Sub-topology 0: source + selectKey]
    B --> C[Sink to repartition topic]
    C --> D[(orders-by-customer-repartition)]
    D --> E[Sub-topology 1: source + groupByKey + count]
    E --> F[Sink]
    F --> G[(orders.counts)]
```

Repartition topics are typically internal topics managed by Kafka Streams. They redistribute records by a new key so grouping/joining executes on the corresponding partition. Do not delete internal repartition topics while the application is running.

Changelog topics serve a different purpose: storing state store updates to restore state. A topology can have both repartition topics and changelog topics; they are not the same resource type.

## 16. State Stores Attached to Processor Nodes

Stateful processors can use local state stores. Stores can be key-value stores, window stores, or session stores depending on the operation. Kafka Streams manages stores per task and can use changelog topics for recovery.

Aggregate example:

```java
KTable<String, Long> totalByCustomer = orders
        .groupBy((orderId, event) -> KeyValue.pair(
                event.customerId(), event.amount()))
        .aggregate(
                () -> 0L,
                (customerId, amount, total) -> total + amount,
                Materialized.as("customer-total-store"));
```

In this example, `groupBy()` changes the key to `customerId`; Kafka Streams must redistribute records by that key before aggregating. `aggregate()` maintains totals per customer in a state store named `customer-total-store`.

State stores can be queried via Interactive Queries if the application configures and routes requests properly. However, local state stores only hold state for the tasks currently running on that instance; querying across the whole application requires locating the host owning the key/partition and handling task migrations.

## 17. Timestamps and Source Nodes

Source nodes pass records into the topology with timestamps that processors use for event-time/window operations. Timestamps can come from the Kafka record timestamp or be computed by a `TimestampExtractor` depending on configuration.

This affects:

- Windowed aggregations.
- Time-based joins.
- Grace periods and late-arriving records.
- Stream-time and punctuation execution.

Do not assume a Kafka record timestamp represents when the business event occurred. If producers send `CreateTime`, the timestamp is normally attached by the producer/client; if the topic uses `LogAppendTime`, the broker attaches the append time. If event time lives inside the payload, implement an appropriate `TimestampExtractor` and check format/timezone.

Conceptual extractor configuration example:

```java
props.put(
        StreamsConfig.DEFAULT_TIMESTAMP_EXTRACTOR_CLASS_CONFIG,
        OrderEventTimestampExtractor.class.getName());
```

Extractors must handle null records, malformed payloads, and invalid timestamps according to a clear policy. Do not return an arbitrary timestamp or current wall-clock time for every invalid record, as that alters window semantics and hides bad data.

## 18. Testing Topologies with `TopologyTestDriver`

`TopologyTestDriver` lets you test a topology without a real broker. Tests create input topics, write records, read output topics, and assert results.

Example for a topology that reads/trims/writes strings:

```java
Properties testProps = new Properties();
testProps.put(StreamsConfig.APPLICATION_ID_CONFIG, "orders-normalizer-test");
testProps.put(StreamsConfig.BOOTSTRAP_SERVERS_CONFIG, "dummy:9092");

try (TopologyTestDriver driver = new TopologyTestDriver(topology, testProps)) {
    TestInputTopic<String, String> input = driver.createInputTopic(
            "orders.raw",
            new StringSerializer(),
            new StringSerializer());

    TestOutputTopic<String, String> output = driver.createOutputTopic(
            "orders.normalized",
            new StringDeserializer(),
            new StringDeserializer());

    input.pipeInput("ORD-2048", "  PAID  ");

    assert output.readValue().equals("PAID");
}
```

The test must import `TopologyTestDriver`, `TestInputTopic`, and `TestOutputTopic` from `org.apache.kafka.streams`. Use JUnit/AssertJ instead of Java `assert` so assertions always execute regardless of JVM flags. `TopologyTestDriver` is suitable for verifying node logic and serialization; it does not replace integration tests with a broker for rebalances, ACLs, transactions, partition assignment, or network failures.

## 19. Common Errors When Designing Topologies

| Symptom | Possible Cause | Resolution |
|---|---|---|
| No records in output topic | Missing sink node, filter drops all records, or source topic has no data | Check `Topology.describe()`, inspect input and filter conditions |
| Deserialization error at source | Serde does not match topic bytes | Use matching String/JSON/Avro/Protobuf Serdes and check producer format |
| Output key changed unexpectedly | `selectKey`, `map`, or partitioner alters the key | Inspect keys at each processor and keep business keys stable |
| Group/join produces wrong or missing results | Key not repartitioned properly, incompatible partitioning | Check `selectKey`, `groupBy`, repartition topics, and partition counts |
| Many internal topics created | Multiple key-change/group/join steps or state stores | Read topology, locate repartition/changelog boundaries, and optimize pipeline |
| Tasks do not run in parallel as expected | Low input partition count or unsuitable thread/task count | Plan partition increases, adjust `num.stream.threads` and capacity |
| State store lost after restart | Issue with changelog/internal topic or state dir | Check changelogs, replication, state restoration, and disk |
| Topology changes cause state restore errors | Incompatible store name, serde, partitioning, or topology evolution | Plan application ID/state store migration and test restoration |
| `Topology.describe()` differs after upgrade | Node naming/optimization changed across versions | Compare logical structure and output behavior instead of auto-generated node names |
| Records for same entity hit multiple partitions | Null/unstable key or differing partitioners | Standardize keys and configure consistent partitioners |

## 20. Topology Design Checklist

- Clearly identify source topics and input schemas/Serdes.
- Identify which processors filter, map, branch, merge, aggregate, or join.
- Keep keys stable when per-entity ordering/co-location is needed.
- Evaluate repartitioning when changing keys before group/join operations.
- Distinguish repartition topics from state-store changelog topics.
- Identify state stores and retention/replication for related internal topics.
- Choose sink topics, Serdes, and partitioners matching downstream contracts.
- Name key nodes for easier topology inspection.
- Use `Topology.describe()` to review structure after building.
- Design partition counts around desired parallelism and ordering.
- Verify timestamp extractors if using event-time/windows.
- Test topologies with `TopologyTestDriver` and supplement with integration tests for runtime behavior.
- Do not treat nodes as threads/tasks or a topology as providing global ordering.

## 21. Key Takeaways

A Kafka Streams topology is a processing graph composed of source nodes, processor nodes, and sink nodes. Source nodes read topics and deserialize records; processor nodes execute stateless/stateful logic and may forward, filter, branch, or update state stores; sink nodes serialize and write records to target topics.

The DSL lets you declare pipelines using `KStream`/`KTable`, while the Processor API lets you construct nodes directly. Kafka Streams uses source partitions to create tasks and distribute them to stream threads; nodes are not threads/tasks. Changing keys before grouping/joining can create repartition topics, while state stores can use changelog topics for recovery. Use `Topology.describe()` to inspect source/processor/sink and internal nodes, combined with metrics/runtime tests to understand how the topology actually runs. Designing keys, Serdes, partitions, state stores, and sinks correctly makes Kafka Streams pipelines easier to scale and operate.
