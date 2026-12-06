# KStream, KTable, and GlobalKTable

In the **KAFKA** module, learners build event streaming systems with Apache Kafka, understanding topics, partitions, offsets, producers, consumer groups, replication, and KRaft; implement Java/Spring Kafka event flows, handling retries, ordering, and transactions; integrate Kafka Connect/Streams; and monitor, optimize, and recover clusters. This lesson explains the three core data abstractions of Kafka Streams: **KStream**, **KTable**, and **GlobalKTable**.

KStream represents an independent stream of events over time. KTable represents the latest state of each key built from a changelog. GlobalKTable also represents the latest state by key, except every Kafka Streams application instance keeps a complete copy of the entire table. Choosing the right abstraction determines join behavior, partitioning requirements, storage costs, and the meaning of processing results.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish an event stream from a changelog table.
- Explain how KStream treats each record as an independent event.
- Explain how KTable maintains the latest value per key and handles tombstones.
- Describe how GlobalKTable replicates all table data to each application instance.
- Choose KStream, KTable, or GlobalKTable based on data semantics.
- Perform a KStream-KTable join by key.
- Perform a KStream-GlobalKTable join using a KeyValueMapper.
- Explain KTable-KTable joins and the effect of updates from either side.
- Understand co-partitioning, repartition topics, and state stores.
- Write Java Kafka Streams topologies using all three abstractions.
- Verify results with TopologyTestDriver and monitor state stores in operations.

## 2. Same Data, Three Perspectives

Suppose a sales system has two streams:

- The orders topic records order events: OrderCreated, OrderPaid, OrderShipped.
- The customers topic records customer information created or updated by customerId.

An order can generate many events over its lifecycle. A customer may have their address or membership tier updated multiple times, yet when processing an order, the application usually only needs the latest information.

~~~text
orders:
  order-101 -> OrderCreated
  order-102 -> OrderCreated
  order-101 -> OrderPaid
  order-101 -> OrderShipped

customers:
  customer-7 -> Bronze
  customer-8 -> Silver
  customer-7 -> Gold
~~~

The same Kafka topic can be read as a KStream or a KTable depending on topology declaration and application semantics.

- Read orders as a KStream: each record is an event to process.
- Read customers as a KTable: each record updates the current state of a customerId.
- Read customers as a GlobalKTable: each application instance holds the entire customer state for local lookups.

The key point is that KStream and KTable are not two different kinds of Kafka topics. They are two ways Kafka Streams interprets records inside a topology.

## 3. KStream: A Stream of Events

**KStream<K, V>** is the abstraction for a stream of key/value records. Each record is treated as an independent event. If a key appears multiple times, all records remain separate events.

Example:

~~~text
orders:
  key=order-101, value=OrderCreated
  key=order-101, value=OrderPaid
  key=order-101, value=OrderShipped
~~~

KStream retains all three events. It does not automatically replace OrderCreated with OrderShipped just because they share the same key.

Kafka guarantees record order within each partition. KStream processes records in the order read within that partition; there is no global ordering across different partitions.

### 3.1. Characteristics of KStream

- Each record is an event.
- Multiple records with the same key are kept and processed individually.
- Well suited for filter, map, flatMap, branch, merge, groupBy, and windowed aggregation.
- Can join with a KStream, KTable, or GlobalKTable.
- Does not maintain a latest-state table per key unless the topology performs a stateful operation.

Example operations:

~~~java
KStream<String, String> orders =
    builder.stream(
        "orders",
        Consumed.with(Serdes.String(), Serdes.String())
    );

KStream<String, String> paidOrders = orders
    .filter((orderId, event) -> event.contains("PAID"));

KStream<String, String> normalized = paidOrders
    .mapValues(String::trim);

normalized.to(
    "orders-paid",
    Produced.with(Serdes.String(), Serdes.String())
);
~~~

In this example, every record satisfying the condition is forwarded. If the same orderId has multiple PAID events, each event is still processed.

### 3.2. What Data Suits KStream?

Use KStream when the data represents occurrences:

- Payment transactions.
- Clicks, views, or user actions.
- Order creation, cancellation, or shipping events.
- Application logs.
- Sensor readings.
- Change history where each event must be analyzed.

If the requirement is to count orders per customer, a KStream can be grouped and aggregated to produce a resulting KTable.

### 3.3. Aggregating a KStream to Produce a KTable

An aggregation like count() turns an event stream into aggregated state per key. The result is a KTable that updates whenever a new event arrives:

~~~java
import org.apache.kafka.streams.kstream.Grouped;
import org.apache.kafka.streams.kstream.Materialized;

KTable<String, Long> orderCountByCustomer = orders
    .selectKey((orderId, orderValue) ->
        orderValue.substring(0, orderValue.indexOf('|'))
    )
    .groupByKey(
        Grouped.with(Serdes.String(), Serdes.String())
    )
    .count(
        Materialized.as("order-count-by-customer")
    );
~~~

Here, the order value is assumed to start with customerId. selectKey() changes the key to customerId; groupByKey() groups events by the new key and may require repartitioning before aggregating. The output KTable holds the current order count per customerId, not a list of individual events.

## 4. KTable: Latest State by Key

**KTable<K, V>** is the abstraction representing a state table identified by key. Each input record updates the current value of the corresponding key.

Example customers topic:

~~~text
offset 0: key=customer-7, value=Bronze
offset 1: key=customer-8, value=Silver
offset 2: key=customer-7, value=Gold
~~~

After reading three records, the KTable state is:

| Key | Current Value |
|---|---|
| customer-7 | Gold |
| customer-8 | Silver |

The Bronze record is no longer the current value for customer-7. KTable keeps Gold because it is the newer update processed for that key.

### 4.1. KTable Is a Changelog, Not a Static Snapshot

KTable is maintained from continuously arriving update records. Each record can:

- Create a new key.
- Replace the key's current value.
- Delete the key when the value is null (tombstone).

KTable does not mean data is loaded only once. It continues updating as new records arrive in the source topic.

### 4.2. Tombstones Delete Keys

In Kafka, a record with a key and a null value is called a **tombstone** in the context of log-compacted topics. When a KTable receives a tombstone, the corresponding key is removed from the table state.

Example:

~~~text
customer-7 -> Bronze
customer-7 -> Gold
customer-7 -> null
~~~

The final state no longer contains customer-7.

A tombstone differs from an empty string, JSON null, or an object with a deleted=true field. Only a record with a Kafka null value carries standard KTable tombstone semantics.

The "latest" value of a KTable is determined by the order records are processed within a partition, not automatically by the record with the largest event timestamp. If an older update arrives late and is appended after a newer update, it can overwrite the current state. If business logic needs version or event-time precedence, check the version/timestamp in a processor or filter updates before updating the table.

### 4.3. KTable Is Commonly Used with Compacted Topics

A KTable's source topic is typically configured with cleanup.policy=compact so Kafka retains the latest value per key after compaction. This allows state stores to be restored without retaining every historical update forever.

Compaction does not happen instantaneously. Multiple versions of the same key can still exist in the log until the cleaner runs. Tombstones are also retained for a period according to delete.retention.ms before they can be removed.

KTable can still read non-compacted topics, though compacted topics generally fit long-lived state changelogs better. Choose retention and cleanup policies based on replay, recovery, and storage needs.

### 4.4. Declaring a KTable

~~~java
KTable<String, String> customers =
    builder.table(
        "customers",
        Consumed.with(Serdes.String(), Serdes.String())
    );
~~~

Kafka Streams reads the customers topic and maintains state by key. When a new record arrives, the value for that key in the KTable is updated.

KTables are typically materialized into local state stores. The store allows the topology to look up the current value by key without scanning the entire topic on every join.

## 5. GlobalKTable: Full Table on Every Instance

**GlobalKTable<K, V>** also represents the latest state per key, but differs from KTable in how data is distributed.

With a regular KTable, state partitions are distributed across tasks and instances. Each instance stores only the state corresponding to the partitions assigned to it.

With GlobalKTable, every Kafka Streams application instance reads all partitions of the source topic and keeps a complete copy of the table.

~~~text
Topic customers has 3 partitions:

customers-0
customers-1
customers-2

Kafka Streams instance A:
  GlobalKTable = data from P0 + P1 + P2

Kafka Streams instance B:
  GlobalKTable = data from P0 + P1 + P2

Kafka Streams instance C:
  GlobalKTable = data from P0 + P1 + P2
~~~

### 5.1. Characteristics of GlobalKTable

- Every instance has the entire table dataset.
- Can be queried by a key derived from the KStream record.
- Does not require co-partitioning between the KStream and the GlobalKTable.
- Suitable for relatively small reference tables needing lookups across many stream partitions.
- Increases network traffic, local storage, and recovery time as instance count or table size grows.
- GlobalKTable updates are propagated to every instance according to each instance's consumption progress.

### 5.2. Declaring a GlobalKTable

~~~java
GlobalKTable<String, String> customerDirectory =
    builder.globalTable(
        "customers",
        Consumed.with(Serdes.String(), Serdes.String())
    );
~~~

Each instance maintains a local copy of the entire customers table.

### 5.3. When to Use GlobalKTable?

Good fits:

- Country, province/city, or currency code tables.
- Relatively small product catalogs.
- Configuration or feature flag tables.
- Partner code mapping tables.
- Moderately sized customer reference data queried from many partitions.

Do not use GlobalKTable for tables with hundreds of millions of rows if each instance lacks resources to hold a full copy. For large tables, a partitioned KTable is usually better, or a dedicated lookup service may be needed.

## 6. Comparing KStream, KTable, and GlobalKTable

| Criterion | KStream | KTable | GlobalKTable |
|---|---|---|---|
| Meaning | Event stream | Latest state per key | Complete latest state on every instance |
| Records with same key | Each record is a separate event | New record replaces current value | New record replaces current value |
| Tombstone | Record with null value; does not carry table-delete semantics on its own | Deletes key from table state | Deletes key from global table state |
| State store | Not required if processing is stateless | Usually has a state store | Has a global state store on each instance |
| State scope | Per processed record stream | Partitioned across tasks/instances | Full table on every instance |
| Common joins | Stream-stream, stream-table, stream-global-table | Table-table and stream-table | Stream-global-table |
| Co-partitioning | Required for corresponding partitioned joins | Required for KTable joins | Not required for KStream-GlobalKTable joins |
| Storage cost | Depends on stateful operations | State split across partitions | Full state replicated on every instance |
| Use case | Events, transactions, logs | Current customer/account/order state | Small lookup/reference data |

To remember:

- KStream answers: "What happened?"
- KTable answers: "What is the current value of this key?"
- GlobalKTable answers: "What is the current value of any reference key in the full replica?"

## 7. Key-Based KStream-KTable Join

A common case is enriching each order event with current customer information.

Suppose:

- KStream orders is keyed by orderId.
- The value contains customerId and order details.
- KTable customers is keyed by customerId.

KStream and KTable must share the same key to join. Because orders is currently keyed by orderId, the topology must change the key to customerId before joining.

### 7.1. Sample Data

~~~text
orders:
  key=order-101, value=customer-7|1200
  key=order-102, value=customer-8|800

customers:
  key=customer-7, value=Gold
  key=customer-8, value=Silver
~~~

After re-keying the stream:

~~~text
ordersByCustomer:
  key=customer-7, value=customer-7|1200
  key=customer-8, value=customer-8|800
~~~

Join results:

~~~text
customer-7 -> customer-7|1200|Gold
customer-8 -> customer-8|800|Silver
~~~

### 7.2. Java Code

~~~java
KStream<String, String> orders =
    builder.stream(
        "orders",
        Consumed.with(Serdes.String(), Serdes.String())
    );

KTable<String, String> customers =
    builder.table(
        "customers",
        Consumed.with(Serdes.String(), Serdes.String())
    );

KStream<String, String> ordersByCustomer = orders.selectKey(
    (orderId, orderValue) ->
        orderValue.substring(0, orderValue.indexOf('|'))
);

KStream<String, String> enrichedOrders =
    ordersByCustomer.leftJoin(
        customers,
        (orderValue, customerTier) ->
            customerTier == null
                ? orderValue + "|UNKNOWN"
                : orderValue + "|" + customerTier
    );

enrichedOrders.to(
    "orders-enriched",
    Produced.with(Serdes.String(), Serdes.String())
);
~~~

This example uses leftJoin to preserve orders when the customer is not yet found. With an inner join(), stream records without a matching value in the KTable produce no output.

### 7.3. Semantics of KStream-KTable Join

- Each KStream record triggers the join.
- The KTable is looked up by key at the moment the stream record is processed.
- KTable updates do not automatically re-emit old stream records to produce new output.
- If the customer does not yet exist in the state store at join time, leftJoin receives null on the right side.
- Results depend on consumption progress of both input topics; Kafka Streams does not enforce a global business-time ordering across two topics.

For example, an order event may arrive before a new customer update. The join might see an older value or null. If business logic requires waiting for reference data, design retries, buffering, or dedicated handling rules.

## 8. Co-partitioning and Repartitioning

A key-based KStream-KTable join requires compatible partition distribution. For standard joins, the stream and table must be co-partitioned:

- Same partition count.
- Same partitioning rules for identical keys.
- Same serialization/partitioning assumptions.
- Records with the same key must land on corresponding partitions on both inputs.

Example:

~~~text
ordersByCustomer: 6 partitions
customers:        6 partitions
~~~

If customer-7 is routed to partition 2 of ordersByCustomer, the key customer-7 in the customers topic must also reside in partition 2.

### 8.1. selectKey Can Trigger Repartitioning

When selectKey() changes the key, a record sitting on an old partition may no longer belong to the right partition for the new key. Kafka Streams can insert an internal repartition topic before operations requiring partitioning by the new key.

Repartitioning involves:

1. Writing records to an internal repartition topic under the new key.
2. Reading records back by the new partitions.
3. Executing the join or aggregation on corresponding partitions.

Repartitioning incurs network, serialization, disk, and latency costs. Inspect the topology description to see whether Kafka Streams creates a repartition topic.

### 8.2. Forcing Explicit Repartitioning

You can declare repartitioning explicitly to specify the name and Serdes:

~~~java
KStream<String, String> ordersByCustomer = orders
    .selectKey((orderId, orderValue) ->
        orderValue.substring(0, orderValue.indexOf('|'))
    )
    .repartition(
        Repartitioned.with(
            Serdes.String(),
            Serdes.String()
        ).withName("orders-by-customer")
    );
~~~

In production design, verify the partition count of the customers topic and the repartition topic. If both sides are not co-partitioned, the join may be invalid or produce unexpected results.

## 9. KStream-GlobalKTable Join with KeyValueMapper

GlobalKTable lets a stream look up the table using a key derived from the stream record. Unlike KTable joins, there is no need to re-key the KStream so partitions match the global table.

Example:

- KStream orders is keyed by orderId.
- The value contains customerId.
- GlobalKTable customers is keyed by customerId.

When processing an order, KeyValueMapper extracts customerId from the value and queries the local GlobalKTable.

### 9.1. Java Code

~~~java
KStream<String, String> orders =
    builder.stream(
        "orders",
        Consumed.with(Serdes.String(), Serdes.String())
    );

GlobalKTable<String, String> customerDirectory =
    builder.globalTable(
        "customers",
        Consumed.with(Serdes.String(), Serdes.String())
    );

KStream<String, String> enrichedOrders =
    orders.leftJoin(
        customerDirectory,
        (orderId, orderValue) ->
            orderValue.substring(0, orderValue.indexOf('|')),
        (orderValue, customerTier) ->
            customerTier == null
                ? orderValue + "|UNKNOWN"
                : orderValue + "|" + customerTier
    );

enrichedOrders.to(
    "orders-enriched-global",
    Produced.with(Serdes.String(), Serdes.String())
);
~~~

In this overload:

- The mapper's first parameter is the stream key (orderId).
- The second parameter is the stream value (orderValue).
- The mapper returns the key used to look up the GlobalKTable.
- The ValueJoiner combines the stream value with the global table value.
- Output retains the KStream key, i.e., orderId.

### 9.2. Advantages

- No need to repartition the stream just to match partitions with the reference table.
- Can look up by a foreign key extracted from the stream record.
- Fits small reference tables used across many stream partitions.
- Joins run against the local copy of the GlobalKTable.

### 9.3. Costs and Limitations

Every instance must read and store the entire table. As instance count grows:

- Total traffic read from the global topic increases with the number of instances.
- Each instance consumes local disk/heap or state store resources per configuration.
- Startup and restoration may take longer for large tables.
- Every update must be applied across all local replicas.
- GlobalKTable is not an instantaneously synchronized cache across all instances.

GlobalKTable is suitable when the cost of replicating the full table is lower than repartitioning the stream or looking up an external service. Measure state size, restore time, and update rate before choosing it.

## 10. KTable-KTable Join

Two KTables can join on primary key when compatibly partitioned. The result is also a KTable representing combined state.

Example:

- customers: customerId -> customer profile.
- customer-tiers: customerId -> tier.
- joined table: customerId -> profile + tier.

~~~java
KTable<String, String> customers =
    builder.table(
        "customers",
        Consumed.with(Serdes.String(), Serdes.String())
    );

KTable<String, String> tiers =
    builder.table(
        "customer-tiers",
        Consumed.with(Serdes.String(), Serdes.String())
    );

KTable<String, String> customerView =
    customers.leftJoin(
        tiers,
        (profile, tier) ->
            tier == null ? profile + "|UNKNOWN" : profile + "|" + tier
    );

customerView.toStream().to(
    "customer-view",
    Produced.with(Serdes.String(), Serdes.String())
);
~~~

KTable-KTable joins have different semantics from KStream-KTable:

- Updates from the left table can change the result.
- Updates from the right table can also change the result.
- The result is a changelog table.
- toStream() converts table changes into a record stream to write to a topic.

This fits when maintaining a materialized view updated from multiple state tables.

## 11. KStream, KTable, and GlobalKTable in One Topology

One topology can combine multiple abstractions.

Example:

1. Read order events as a KStream.
2. Join with a customer profile KTable by customerId.
3. Join with a country directory GlobalKTable to look up country name.
4. Write enriched events to another topic.
5. Aggregate order counts by customerId to build a summary KTable.

~~~mermaid
flowchart TD
    O[(orders topic)] --> KS[KStream orders]
    C[(customers topic)] --> KT[KTable customers]
    D[(country-directory topic)] --> GT[GlobalKTable countries]
    KS --> RK[selectKey customerId]
    RK --> J1[KStream-KTable join]
    KT --> J1
    J1 --> J2[KStream-GlobalKTable join]
    GT --> J2
    J2 --> OUT[(orders-enriched topic)]
    RK --> AGG[groupByKey / count]
    AGG --> CT[KTable order counts]
    CT --> OUT2[(customer-order-counts topic)]
~~~

Note: this is a logical diagram. The actual topology may insert repartition topics, changelog topics, and state stores to execute joins or aggregations.

## 12. State Stores, Changelogs, and Recovery

KTable and GlobalKTable typically rely on state stores to look up current values.

Kafka Streams manages state stores per topology. When state requires fault tolerance, Kafka Streams uses internal changelog topics to store state changes and recover after an instance failure.

### 12.1. KTable State Store

For a partitioned KTable:

- Each task maintains state for its assigned partitions.
- State stores are typically stored locally.
- Changelog topics allow state restoration when tasks move instances or local state becomes unavailable.
- During a rebalance, tasks may need to restore state before resuming normal processing.

### 12.2. GlobalKTable State Store

For GlobalKTable:

- Each instance holds a state store containing all keys/values.
- Each instance reads every partition of the global source topic.
- When a new instance starts, it must restore the entire table.
- Increasing instance count multiplies state replicas.

### 12.3. Do Not Delete Internal Topics Arbitrarily

Kafka Streams internal topics can hold repartition data or changelog state. Accidental deletion can prevent the topology from restoring proper state or force a full rebuild from source.

Use a stable application.id for the same logical application. If you change application.id, Kafka Streams treats it as a different application with a new consumer group and internal topic namespace. Only change it when intentionally creating a new application or performing a migration.

## 13. Ordering and Table Update Timing

Joins between a stream and a table depend on the local state already updated at the moment a record is processed.

Example:

~~~text
Topic orders:
  order-1 -> customer-7|1200

Topic customers:
  customer-7 -> Gold
~~~

If the order is processed before the customer-7 update reaches the state store, the join can return null or an older value. Kafka does not guarantee strict ordering across two separate topics.

Handling strategies depending on business needs:

- Accept the most recent reference data available at processing time.
- Route records lacking data into a retry topic or stateful buffer.
- Use event timestamps and grace periods if the problem requires waiting for late data.
- Use a version or effective time in payloads to decide which record applies.
- Design event sources to publish reference data before business events when possible.

GlobalKTable also exhibits consistency tied to each instance's local update progress; do not assume all instances observe the same update simultaneously.

## 14. Choosing the Right Join

| Requirement | Abstraction / Join | Reason |
|---|---|---|
| Process each event independently | KStream | Keeps each record as a distinct event. |
| Look up current state by partitioned key | KStream-KTable | Keyed join with partitioned state. |
| Look up a small reference table by any key in stream | KStream-GlobalKTable | Mapper selects lookup key, no co-partitioning needed. |
| Maintain a combined view from two state tables | KTable-KTable | Updates on either side update the table result. |
| Match two event streams in time | KStream-KStream | Requires join window and appropriate retention. |
| Lookup table too large to replicate per instance | KTable or dedicated lookup service | Avoids replicating entire state on every instance. |

Before choosing, answer:

1. Is the data an event or current state?
2. Does the join key match the stream's current key?
3. How large is the reference table?
4. Is repartitioning acceptable?
5. Can the system tolerate update lag across input topics?
6. Are there ordering or event-time semantics requirements?
7. Does each instance have enough resources to hold global state?

## 15. Basic Kafka Streams Configuration

Example application configuration:

~~~java
import org.apache.kafka.common.serialization.Serdes;
import org.apache.kafka.streams.StreamsConfig;

import java.util.Properties;

Properties properties = new Properties();

properties.put(
    StreamsConfig.APPLICATION_ID_CONFIG,
    "orders-enrichment-v1"
);
properties.put(
    StreamsConfig.BOOTSTRAP_SERVERS_CONFIG,
    "localhost:9092"
);
properties.put(
    StreamsConfig.DEFAULT_KEY_SERDE_CLASS_CONFIG,
    Serdes.String().getClass()
);
properties.put(
    StreamsConfig.DEFAULT_VALUE_SERDE_CLASS_CONFIG,
    Serdes.String().getClass()
);
~~~

Settings to note:

| Setting | Meaning |
|---|---|
| application.id | Identifies the logical Kafka Streams application and consumer group. |
| bootstrap.servers | Brokers used to connect to the cluster. |
| default.key.serde | Default key Serde if an operation does not specify one. |
| default.value.serde | Default value Serde if an operation does not specify one. |
| state.dir | Local directory storing state stores. |
| num.stream.threads | Number of stream threads in one instance. |
| processing.guarantee | Processing mode, such as at_least_once or exactly_once_v2 depending on version. |

Declare Serdes explicitly at sources, joins, and sinks when data types differ. A mismatched Serde can fail the topology during deserialization, repartitioning, or output writing.

### 15.1. Starting the Topology

~~~java
StreamsBuilder builder = new StreamsBuilder();

// Declare KStream, KTable, GlobalKTable, and joins here.

Topology topology = builder.build();

System.out.println(topology.describe());

KafkaStreams streams = new KafkaStreams(topology, properties);
streams.start();

Runtime.getRuntime().addShutdownHook(
    new Thread(streams::close)
);
~~~

In production, add an uncaught exception handler, state listener, health checks, and an appropriate shutdown timeout. Do not initialize multiple KafkaStreams instances with the same application.id in the same process without explicit lifecycle design.

## 16. Testing Topologies with TopologyTestDriver

Kafka Streams provides TopologyTestDriver to test topology logic without running a real broker for basic topology tests.

A test can:

1. Create a StreamsBuilder.
2. Declare KStream, KTable, or GlobalKTable.
3. Build the topology.
4. Initialize TopologyTestDriver with Properties.
5. Create TestInputTopic instances for inputs.
6. Create TestOutputTopic instances for outputs.
7. Pipe input records.
8. Read outputs and assert results.

Example test skeleton for KStream-KTable:

~~~java
Properties testProperties = new Properties();
testProperties.put(
    StreamsConfig.APPLICATION_ID_CONFIG,
    "orders-test"
);
testProperties.put(
    StreamsConfig.BOOTSTRAP_SERVERS_CONFIG,
    "dummy:9092"
);
testProperties.put(
    StreamsConfig.DEFAULT_KEY_SERDE_CLASS_CONFIG,
    Serdes.String().getClass()
);
testProperties.put(
    StreamsConfig.DEFAULT_VALUE_SERDE_CLASS_CONFIG,
    Serdes.String().getClass()
);

try (TopologyTestDriver driver =
         new TopologyTestDriver(topology, testProperties)) {

    TestInputTopic<String, String> customerInput =
        driver.createInputTopic(
            "customers",
            Serdes.String().serializer(),
            Serdes.String().serializer()
        );

    TestInputTopic<String, String> orderInput =
        driver.createInputTopic(
            "orders",
            Serdes.String().serializer(),
            Serdes.String().serializer()
        );

    TestOutputTopic<String, String> output =
        driver.createOutputTopic(
            "orders-enriched",
            Serdes.String().deserializer(),
            Serdes.String().deserializer()
        );

    customerInput.pipeInput("customer-7", "Gold");
    orderInput.pipeInput("order-101", "customer-7|1200");

    KeyValue<String, String> result = output.readKeyValue();
    assertEquals("customer-7", result.key);
    assertTrue(result.value.contains("Gold"));
}
~~~

The table's TestInputTopic must be piped before the stream record in this example so state is available when the join runs. This test verifies topology semantics under the condition that inputs are processed in that order; it does not prove that two production topics are always synchronized in the same order.

For GlobalKTable, TopologyTestDriver also supports input topics and global stores per the topology. Test missing keys, tombstones, updates, and multiple distinct stream keys.

## 17. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| KStream-KTable join yields no results | Stream key does not match table key or table is not yet populated. | Check keys, Serdes, partitioning, and data ordering. |
| Join fails due to partition mismatch | Two inputs are not co-partitioned. | Align partition counts and partitioners; repartition stream after key change. |
| Join still wrong after selectKey | Records were not repartitioned by the new key or key serialization differs. | Inspect topology and internal repartition topics. |
| KTable fails to delete key | Producer sends empty string or JSON null instead of Kafka null value. | Send a true tombstone with a key and null value. |
| KStream mistaken for current state | Application expects records with same key to overwrite one another. | Use KTable if latest-value-per-key semantics is required. |
| GlobalKTable causes slow startup | Table is large and every instance loads all data. | Use a partitioned KTable or shrink reference data. |
| GlobalKTable increases network/storage | Every instance reads and retains the whole table. | Multiply by replica count and evaluate total cost. |
| Join sees stale reference data | Table topic update was not processed yet when stream record ran. | Define consistency requirements and design buffers/retries/versions. |
| KTable state restore is slow | Large state, large changelog, or local state missing. | Check restore lag, disk, changelog, and state.dir. |
| Serialization error | Incompatible key/value Serdes across input, store, and output. | Declare Serdes explicitly and check schema/format. |
| KTable output missing changes | Topology did not convert table to stream or sink misconfigured. | Use toStream() when exporting changelogs as records. |

## 18. Production Design Checklist

Before deploying a topology, confirm:

1. Is each input classified as an event stream or changelog state?
2. Does KTable have a stable key with proper primary-key semantics?
3. Does the KTable topic have an appropriate cleanup policy, typically compact?
4. Are tombstones produced and handled properly?
5. Does the KStream-KTable join have compatible keys?
6. Do both sides of a partitioned join share the same partition count and partitioner?
7. Do selectKey/groupBy operations create a repartition topic?
8. Does repartitioning have suitable Serdes and partition counts?
9. Is GlobalKTable small enough to replicate fully on every instance?
10. Have network, local disk, and restore times been sized for GlobalKTable?
11. Can the join tolerate delayed reference data updates?
12. Do state stores and changelogs have sufficient durability?
13. Is application.id stable and unique per logical application?
14. Are tombstones, missing keys, and updates from both sides tested?
15. Are metrics present for state restore, processing latency, rebalances, and record throughput?
16. Have restarts and rebalances been tested in staging?

## 19. Practice Exercises

### Exercise 1: Comparing KStream and KTable

1. Create topic customers-lab.
2. Send customer-7 -> Bronze.
3. Send customer-8 -> Silver.
4. Send customer-7 -> Gold.
5. Read the topic as a KStream and print all three records.
6. Read the topic as a KTable and query current state.
7. Explain why KStream shows three events while KTable holds only two current keys.

### Exercise 2: Tombstones

1. Create a KTable from topic customers-lab.
2. Send customer-7 -> null.
3. Observe the state store or join results.
4. Send customer-7 -> Platinum again.
5. Confirm the key reappears.
6. Distinguish a tombstone from an empty string value.

### Exercise 3: KStream-KTable Join

1. Create topics orders-lab and customers-lab.
2. Key orders by orderId with customerId in the value.
3. Read customers as a KTable.
4. Use selectKey to switch orders to customerId.
5. Join and write output.
6. Test an order arriving before a customer update.
7. Test updating the customer after an order has already joined.
8. Observe why KStream-KTable joins do not automatically re-emit old orders.

### Exercise 4: KStream-GlobalKTable Join

1. Create customer-directory with several reference keys.
2. Read it using GlobalKTable.
3. Read orders as a KStream keyed by orderId.
4. Use KeyValueMapper to extract customerId from the value.
5. Join while retaining orderId as the output key.
6. Run two Kafka Streams instances.
7. Observe that each instance holds a complete copy of the customer directory.
8. Compare with a partitioned KTable.

### Exercise 5: KTable-KTable Join

1. Create customers and customer-tiers.
2. Read both as KTables.
3. Join by customerId.
4. Update a profile in the first table.
5. Update a tier in the second table.
6. Observe the output changelog updating from both sides.

### Exercise 6: Measuring GlobalKTable Cost

1. Create a reference table of increasing size.
2. Run one, two, and then four application instances.
3. Measure startup/restore time, local disk, and network traffic.
4. Estimate replication cost as a function of instance count.
5. Propose a table size threshold for switching to KTable or a lookup service.

## 20. Self-Check Questions

1. What kind of data does KStream represent?
2. Why are two records with the same key in KStream still two separate events?
3. What state does KTable represent?
4. How does a new record with the same key affect a KTable?
5. What does a tombstone mean for a KTable?
6. Why do KTable source topics usually use cleanup.policy=compact?
7. How does GlobalKTable differ from KTable in state scope?
8. Why does GlobalKTable not require co-partitioning with KStream?
9. What role does KeyValueMapper play in a KStream-GlobalKTable join?
10. Which side triggers a KStream-KTable join?
11. Why do KTable updates not automatically re-emit old KStream records?
12. What conditions does co-partitioning require?
13. Why can selectKey trigger creation of a repartition topic?
14. Which side's update can change the output of a KTable-KTable join?
15. Why can GlobalKTable increase startup and network costs?
16. How do state stores and changelog topics assist recovery?
17. When should you use KStream instead of KTable?
18. When should you choose GlobalKTable for a reference table?
19. Why might a join see stale or null table data?
20. What cases should be tested before promoting a topology to production?

## Conclusion

KStream, KTable, and GlobalKTable represent three different perspectives on data in Kafka Streams. KStream treats each record as an independent event. KTable maintains the latest state per key and treats tombstones as deletes. GlobalKTable maintains the same kind of state but replicates the entire table to every application instance for local lookups.

KStream-KTable joins fit key-based lookups when both sides are co-partitioned. KStream-GlobalKTable joins use a KeyValueMapper to pick the lookup key without repartitioning the stream to match the table key, at the cost of every instance storing the whole table. KTable-KTable joins produce a state view updated from both sides.

When designing a topology, start with data semantics, then inspect keys, Serdes, partitioning, state size, repartition cost, and recoverability. Choosing the right abstraction ensures join accuracy and keeps operational overhead within bounds.

## Key Terminology

| Term | Meaning |
|---|---|
| KStream | Record-stream abstraction where each record is an independent event. |
| KTable | Latest-state-per-key abstraction maintained from a changelog. |
| GlobalKTable | Complete state table replicated across every Kafka Streams instance. |
| Changelog | Sequence of updates representing state changes by key. |
| Tombstone | Record with a key and a Kafka null value, used to delete a key from table state. |
| State store | Local state repository used by the topology for lookups and aggregations. |
| Changelog topic | Topic storing state store updates to support recovery. |
| Co-partitioning | Condition where matching keys in join inputs route to corresponding partitions. |
| Repartition | Writing and reading back a stream by a new key to distribute records to the right partitions. |
| KeyValueMapper | Function selecting the lookup key for a KStream-GlobalKTable join. |
| ValueJoiner | Function combining values from both sides of a join. |
| Materialization | Persisting table or aggregation results in a state store. |
| application.id | Identifier for a Kafka Streams application and its internal resource namespace. |
| TopologyTestDriver | Tool for testing Kafka Streams topology logic without a real broker. |
