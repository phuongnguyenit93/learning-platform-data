# Repartition Topics and Conditions Triggering Repartitioning

Kafka Streams divides a topology into tasks based on input topic partitions. Each task processes one or more partitions and holds local state for the keys owned by that task. To aggregate or join by a key, all records sharing that key must be routed to the same partition so one task processes them together.

A problem arises when a record's current key no longer matches the partition holding the record. For example, an input topic is partitioned by orderId, yet the application wants to count orders by customerId. Two orders from the same customer may sit on two different partitions. If each task adds to its local state independently, the results are split and fail to form a single global count per customerId.

Kafka Streams solves this with a repartition topic: an internal topic receiving records after keys are reassigned, then distributing records by the new key. Downstream tasks read that topic and process records with the same key on the same partition.

This article focuses on when repartitioning is needed, how Kafka Streams inserts repartitioning automatically, how to request repartitioning explicitly, and the consequences for partition counts, Serdes, ordering, performance, and operations.

## 1. Why Repartitioning Is Needed

A Kafka topic is divided into multiple partitions. Producers select a partition for each record, typically using the serialized key and a partitioner. Kafka Streams creates tasks based on the partitions of source topics.

Example orders topic with six partitions:

~~~text
orders
  P0: order-10, order-18, order-25
  P1: order-11, order-19, order-26
  P2: order-12, order-20, order-27
  P3: order-13, order-21, order-28
  P4: order-14, order-22, order-29
  P5: order-15, order-23, order-30
~~~

Suppose producers use orderId as the key. Kafka distributes orderIds across six partitions. The application needs to aggregate order counts by customerId. customerId resides in the value:

~~~json
{
  "orderId": "order-10",
  "customerId": "customer-7",
  "amount": 250000
}
~~~

Two records for customer-7 may land on two different partitions:

~~~text
orders
  P0: order-10, customer-7
  P4: order-22, customer-7
~~~

Each task sees only the partitions assigned to it. If aggregation by customerId runs directly on the old distribution, the same customer could be counted across multiple separate state stores.

We must change the key from orderId to customerId and redistribute:

~~~text
Input topic, partitioned by orderId
             |
             v
       selectKey(customerId)
             |
             v
       repartition topic
       partitioned by customerId
             |
       +-----+-----+
       |           |
       v           v
      P1          P4
  customer-7   customer-8
       |
       v
  Aggregation by customerId
~~~

After repartitioning, records with the same customerId are sent to the same partition of the repartition topic under the active partitioning strategy. This lets a single task maintain consistent state for that key.

### 1.1. Changing Keys Does Not Mean Records Moved Partitions

An operation like selectKey() assigns a new key to records in the topology. The record remains in the current processing stream and task at the time of that operation. Changing the key in memory does not automatically move records across tasks.

Kafka Streams flags the stream as needing repartitioning when certain DSL key-changing operations are used. When a downstream operation requires data distributed by the new key, the framework inserts a producer and consumer via an internal topic.

This is why you must distinguish:

- **Re-key:** changing the key value attached to a record.
- **Repartition:** writing records to an intermediate topic to re-partition by the new key/partitioner.
- **Scale out:** increasing instances or threads to handle more tasks.
- **Expanding topic partitions:** changing the partition count of an existing Kafka topic.

These four actions are related but not synonymous.

## 2. What Is a Repartition Topic?

A repartition topic is an internal topic managed by Kafka Streams to move records from an existing partition layout to a new partition layout.

Typical flow:

1. An upstream task processes the record and determines the new key.
2. The record is serialized with the corresponding key/value Serdes.
3. An internal producer writes the record to the repartition topic.
4. The partitioner picks a partition based on the key or custom configuration.
5. A downstream task reads the corresponding partition.
6. Grouping, aggregation, or joining proceeds with the redistributed data.

A repartition topic is a physical junction in the topology. Data passes through Kafka brokers, incurring serialization, network, disk I/O, replication, and consumer fetch costs.

### 2.1. Repartition Topics vs. Changelog Topics

Both are internal topics, yet they serve different purposes.

| Criterion | Repartition topic | Changelog topic |
|---|---|---|
| Purpose | Redistribute records by key/partition | Restore state stores |
| Data | Records flowing through the topology | State store mutations |
| Where read | Downstream tasks in the topology | State restoration |
| Default cleanup policy | delete | compact for standard key-value stores |
| Role | Transport between sub-topologies | Durability of local state |
| When created | Repartition required in topology | State store needs changelog, unless configured otherwise |

Do not confuse changelog topics with repartition topics. A changelog stores the history of state changes per key; a repartition topic routes records to the task owning the new key.

### 2.2. Repartition Topics Are Internal Resources

Topic names typically take the form:

~~~text
<application.id>-<operator-name>-repartition
~~~

The operator-name part can be auto-generated by Kafka Streams or taken from a name supplied by the application. Internal naming conventions can vary across versions; use Topology.describe() or cluster metadata to inspect actual names.

A repartition topic belongs to a Kafka Streams application with the matching application.id. Applications should not treat this topic as a public API for other services to subscribe to or write to directly.

## 3. When Does Kafka Streams Repartition Automatically?

The Kafka Streams DSL tracks certain key-changing operations and marks a stream as requiring repartitioning before downstream operations that require distribution by key.

Common operations:

| Operation | Effect on Key | Repartition |
|---|---|---|
| selectKey() | Assigns a new key | Marks repartition needed for subsequent grouping/joining |
| map() | May change key and value | Marks repartition needed for subsequent grouping/joining |
| groupBy() | Derives a new grouping key | Always requires repartitioning |
| groupByKey() | Uses current key | Repartitions only if the stream was marked |
| mapValues() | Changes value only, keeps key | Does not mark repartition needed |
| filter() | Drops records, keeps key | Does not mark repartition needed |
| peek() | Observes records, keeps key | Does not mark repartition needed |
| repartition() | Explicitly writes and reads internal topic | Always repartitions |

This table describes DSL semantics. Custom Processor API operations are not necessarily detected by the DSL as having changed the key; when redistribution is required, call repartition() explicitly.

### 3.1. selectKey() Followed by groupByKey()

This is the most common case. The orders topic is partitioned by orderId. The application needs to aggregate by customerId:

~~~java
KStream<String, OrderEvent> orders =
    builder.stream(
        "orders",
        Consumed.with(Serdes.String(), orderEventSerde)
    );

KStream<String, OrderEvent> byCustomer =
    orders.selectKey(
        (orderId, event) -> event.customerId()
    );

KTable<String, Long> orderCounts =
    byCustomer
        .groupByKey(
            Grouped.with(
                Serdes.String(),
                orderEventSerde
            )
        )
        .count();

orderCounts
    .toStream()
    .to(
        "customer-order-counts",
        Produced.with(
            Serdes.String(),
            Serdes.Long()
        )
    );
~~~

Explanation:

- The source stream has orderId as key.
- selectKey() changes the key to customerId.
- Kafka Streams marks the stream as requiring repartitioning.
- groupByKey() requires records with the same key to be processed in the same place.
- The framework inserts a repartition topic before the aggregation.
- count() maintains counts per customerId in a state store.
- The output KTable represents the latest value per customerId.

Without repartitioning, records with the same customerId could be processed on different tasks based on the old orderId partitions.

### 3.2. groupBy() Always Repartitions

groupBy() lets you compute a new grouping key directly in the call:

~~~java
KTable<String, Long> orderCounts =
    orders
        .groupBy(
            (orderId, event) -> event.customerId(),
            Grouped.with(
                Serdes.String(),
                orderEventSerde
            )
        )
        .count();
~~~

groupBy() always triggers repartitioning because it groups by a key computed from a mapper. If the input key is already right and you only want to group by the existing key, groupByKey() is usually more appropriate.

### 3.3. groupByKey() Only Repartitions When Necessary

~~~java
KTable<String, Long> counts =
    orders
        .groupByKey()
        .count();
~~~

If the source topic is already partitioned by the current key and the stream has not undergone prior key-changing operations, Kafka Streams does not need to create a repartition topic just to group.

If the stream went through selectKey() or a DSL operation flagging key modification, groupByKey() becomes the point that triggers repartitioning.

This avoids unnecessary intermediate Kafka writes/reads when existing partition mapping is already valid.

### 3.4. mapValues() Preserves Keys and Usually Avoids Repartitioning

~~~java
KStream<String, EnrichedOrder> enriched =
    orders.mapValues(
        event -> new EnrichedOrder(
            event.orderId(),
            event.customerId(),
            event.amount(),
            "NORMALIZED"
        )
    );
~~~

mapValues() keeps the key intact. If the initial key is already orderId and downstream still processes by orderId, no repartition is needed merely because the value changed.

If grouping by customerId is needed, change the key via selectKey() or groupBy() and let the DSL/application repartition at the appropriate point.

## 4. Why Change Keys Before Aggregation or Join?

Keyed aggregations require one state location per key within the same partition. Keyed joins require both sides sharing the same key to sit on the same partition number so a task can join records locally.

### 4.1. Aggregations Need Co-Location

Suppose customer-7 has 100 orders:

~~~text
Before repartitioning:
orders P0 -> customer-7: 20 records
orders P1 -> customer-7: 30 records
orders P2 -> customer-7: 50 records

After repartitioning:
orders-by-customer P3 -> customer-7: 100 records
~~~

Once data is distributed by customerId, one task owning partition P3 can update a single state store for customer-7.

### 4.2. Joins Need Co-Partitioning

For standard KStream-KStream, KStream-KTable, and KTable-KTable joins, input data must be co-partitioned.

Co-partitioning has two core requirements:

1. Both input topics have the same partition count.
2. Producers use the same partitioning strategy so identical keys go to identical partition numbers.

Example:

~~~text
orders-by-customer              customers-by-id
P0: customer-1                  P0: customer-1
P1: customer-2                  P1: customer-2
P2: customer-3                  P2: customer-3
P3: customer-4                  P3: customer-4
~~~

When customer-2 appears in partition P1 of both topics, the task handling P1 can perform the join locally.

If one topic has 4 partitions and the other has 8, or partitioners distribute identical keys differently, the join may be rejected or yield unexpected results.

KTable-KTable foreign-key joins and GlobalKTable joins have distinct semantics and do not impose the same co-partitioning requirements as standard joins. Verify the exact join type being used.

### 4.3. Example Repartitioning Two Streams Before Joining

~~~java
KStream<String, OrderEvent> ordersByCustomer =
    orders
        .selectKey(
            (orderId, event) -> event.customerId()
        )
        .repartition(
            Repartitioned.<String, OrderEvent>as(
                "orders-by-customer"
            )
            .withKeySerde(Serdes.String())
            .withValueSerde(orderEventSerde)
            .withNumberOfPartitions(12)
        );

KStream<String, CustomerEvent> customersByCustomer =
    customers
        .selectKey(
            (customerId, event) -> event.customerId()
        )
        .repartition(
            Repartitioned.<String, CustomerEvent>as(
                "customers-by-customer"
            )
            .withKeySerde(Serdes.String())
            .withValueSerde(customerEventSerde)
            .withNumberOfPartitions(12)
        );

KStream<String, EnrichedOrder> enriched =
    ordersByCustomer.join(
        customersByCustomer,
        (order, customer) ->
            new EnrichedOrder(order, customer),
        JoinWindows.ofTimeDifferenceWithNoGrace(
            Duration.ofMinutes(5)
        ),
        StreamJoined.with(
            Serdes.String(),
            orderEventSerde,
            customerEventSerde
        )
    );
~~~

Both repartition topics are requested with 12 partitions. Identical customerId keys are sent using compatible partitioners. With default partitioners and identical key Serdes, the two streams can co-partition unless overridden by differing partitioner configs.

Do not look solely at partition count. If one side uses a custom partitioner while the other uses the default partitioner, identical keys can still land on different partitions.

### 4.4. Repartitioning and Record Ordering

Repartitioning does not sort records by event timestamp, nor does it establish global ordering across partitions.

- Within a source partition, records are read in offset order. The internal producer writes them to the repartition topic following task processing flow.
- When the same new key arrives from multiple source partitions, records merge into one destination partition in the order they reach that partition's producer. No global business ordering is guaranteed across source partitions.
- After repartitioning, records with the same key sit on the same destination partition, and downstream processes them in append/offset order of that partition.
- Late-arriving events or events emitted across multiple partitions can appear in an order different from business timestamps.

For example, order-10 and order-22 originated on two different source partitions yet both re-keyed to customer-7. Repartitioning brings both to the same new partition, yet the order between them reflects the order sent to the destination partition—not necessarily order-10 before order-22 by order creation time.

If business logic requires ordering by version or sequence, include sequence/version in the event and check it inside the processor/aggregation. Do not rely on repartitioning as a sorting or event-time ordering mechanism.

## 5. Explicit Repartitioning with Repartitioned

The DSL can insert repartitioning automatically when it detects a key-changing operation followed by grouping/joining. In some cases, the application needs explicit control over placement and repartition configuration.

KStream.repartition() always creates a repartition point, even when the framework would not automatically require one.

### 5.1. Specifying the Internal Topic Name

~~~java
KStream<String, OrderEvent> repartitioned =
    byCustomer.repartition(
        Repartitioned.<String, OrderEvent>as(
            "orders-by-customer"
        )
    );
~~~

The name is used as part of the processor and repartition topic name. Explicit names make topologies easier to read and simpler to investigate.

The final internal name is also combined with application.id and suffixes managed by Kafka Streams.

### 5.2. Specifying the Partition Count

~~~java
KStream<String, OrderEvent> repartitioned =
    byCustomer.repartition(
        Repartitioned.<String, OrderEvent>as(
            "orders-by-customer"
        )
        .withNumberOfPartitions(12)
    );
~~~

The partition count determines maximum parallelism of the downstream sub-topology consuming this topic. Choose partition counts based on throughput, key cardinality, target task count, state size, and cluster resources.

Increasing partition count does not parallelize a single key further. All records for the same key still must go to the same partition to preserve aggregation/join semantics.

### 5.3. Specifying Key/Value Serdes

~~~java
KStream<String, OrderEvent> repartitioned =
    byCustomer.repartition(
        Repartitioned.<String, OrderEvent>as(
            "orders-by-customer"
        )
        .withKeySerde(Serdes.String())
        .withValueSerde(orderEventSerde)
    );
~~~

Repartition topic Serdes must match the key/value types at the repartition point. If the application's default Serdes do not match the new types after selectKey() or map(), specify Serdes explicitly.

Serde errors can surface when serializing before writing to the repartition topic or deserializing when downstream reads the topic.

### 5.4. Specifying a StreamPartitioner

A custom StreamPartitioner can be provided when special distribution rules are needed:

~~~java
KStream<String, OrderEvent> repartitioned =
    byCustomer.repartition(
        Repartitioned.<String, OrderEvent>as(
            "orders-by-customer"
        )
        .withKeySerde(Serdes.String())
        .withValueSerde(orderEventSerde)
        .withNumberOfPartitions(12)
        .withStreamPartitioner(customerPartitioner)
    );
~~~

Custom partitioners must be consistent across all streams requiring co-partitioning. If two sides of a join use different algorithms, identical keys may fail to land on the same partition.

Use custom partitioners only when specifically required, such as tenant-based routing control or compatibility with an existing partitioning strategy. Custom partitioners increase testing and maintenance responsibilities.

## 6. Conditions Triggering Repartitioning in a Topology

You can trace a topology by following the operation chain:

~~~text
Source
  |
  v
selectKey()
  |
  |  Stream marked as needing repartition
  v
filter()
  |
  v
groupByKey()
  |
  v
Repartition source/sink
  |
  v
Aggregation
  |
  v
State store + changelog
~~~

Typical cases:

| Operation Chain | Repartitions? | Reason |
|---|---|---|
| stream → groupByKey → count | Usually no if source key is already right | Groups by current key |
| stream → selectKey → groupByKey → count | Yes | Key changed |
| stream → groupBy → count | Yes | Groups by new mapper key |
| stream → mapValues → groupByKey | Not triggered by mapValues | Key unchanged |
| stream → filter → groupByKey | Not triggered by filter | Key unchanged |
| stream → selectKey → filter → groupByKey | Yes | Key-changing flag remains active |
| stream → repartition → aggregate | Yes | repartition() always materializes internal topic |
| stream → Processor API changing key → aggregate | Do not assume automatic | Custom Processor API may not signal key change to DSL |

### 6.1. Processor API and Key-Changing Operations

When using the Processor API, an application can emit new records via ProcessorContext.forward() or the matching API for your version. The DSL does not necessarily know a custom processor changed the key.

If grouping or joining by the new key follows the processor, call repartition() explicitly:

~~~java
KStream<String, OrderEvent> processed =
    source.process(
        OrderEnrichmentProcessor::new
    );

KStream<String, OrderEvent> correctlyPartitioned =
    processed.repartition(
        Repartitioned.<String, OrderEvent>as(
            "after-custom-processor"
        )
        .withKeySerde(Serdes.String())
        .withValueSerde(orderEventSerde)
    );

KTable<String, Long> counts =
    correctlyPartitioned
        .groupByKey(
            Grouped.with(
                Serdes.String(),
                orderEventSerde
            )
        )
        .count();
~~~

This example illustrates where repartitioning belongs. Processor implementation and generic signatures must match your project's Kafka Streams version.

## 7. Choosing Partition Count for Repartition Topics

Partition count directly impacts parallelism and state distribution.

Factors to consider:

- Input throughput and per-task processing throughput.
- Number of distinct keys.
- Degree of key skew.
- Expected number of stream threads and instances.
- State store size.
- Rebalance frequency and restore cost.
- Broker load capacity.
- Partition counts of topics being joined.

### 7.1. Partition Count Is Not Thread Count

If a repartition topic has 12 partitions, the downstream sub-topology has at most 12 tasks corresponding to those partitions. Actual thread count can be less than or equal to assigned tasks.

Examples:

| Repartition Partitions | Stream Threads | Meaning |
|---:|---:|---|
| 3 | 1 | One thread can handle multiple tasks |
| 6 | 3 | Can distribute roughly two tasks per thread |
| 12 | 6 | Can distribute roughly two tasks per thread |
| 12 | 16 | Some threads hold no tasks from this sub-topology |

Actual task count also depends on source topics, topology, and assignment. Do not use a `threads = partitions` formula for every topology.

### 7.2. Increasing Partition Count Does Not Split a Hot Key

If one customerId generates 40% of traffic, every record for that customerId still goes to the same partition under grouping semantics. Raising partitions from 12 to 24 spreads other keys wider, but does not split the hot customerId across multiple tasks.

Solving hot keys requires changing the business model, such as:
- Controlled key sharding followed by a final aggregation step.
- Two-stage aggregation.
- Routing large tenants to dedicated streams.
- Reducing payload size or per-record processing cost.

Adding random suffixes to keys breaks aggregation by the original key unless followed by a merging stage.

### 7.3. Partition Counts in Joins

Both inputs of a standard join must be co-partitioned. If one side has 12 partitions and the other has 6, merely increasing concurrency does not fix this mismatch.

You can repartition both streams to the same partition count and partitioner. If topics are written by separate applications, ensure their producers use identical key encoding and partitioning strategies.

### 7.4. Changing Partition Count After Deployment

Do not treat expanding a source topic's partitions as a harmless change. It can affect:
- Producer key-to-partition mapping.
- Co-partitioning of joins.
- Task count and assignment.
- Previously created internal repartition topics.
- State store placement and restore duration.

Repartition topics are internal resources created according to the topology and metadata at initialization. When changing upstream topic partition counts or the topology, inspect internal topic states and compatibility with your Kafka Streams version. Never manually alter an internal topic's partition count using admin commands without a clear topology/recovery plan.

## 8. Serdes and Partitioners Determine Mapping

Repartitioning does not operate on Java key objects alone. Keys must be serialized into bytes before the producer selects a partition.

For example, two Java keys both display as customer-42 yet serialize differently:

~~~text
Serde A: UTF-8("customer-42")
Serde B: JSON({"id":"customer-42"})
~~~

Different bytes can lead to different partitions.

Therefore, for streams requiring co-partitioning:
- Use the same key type.
- Use the same key serialization format.
- Use the same partitioner or equivalent algorithm.
- Use the same partition count.
- Do not normalize keys differently across producers.
- Test key bytes and partition assignment.

The value Serde also matters because the repartition topic must serialize values through Kafka, though the value Serde does not affect partition selection when the partitioner relies solely on keys.

### 8.1. Null Keys

Keyed aggregation/grouping requires valid keys. Records with null keys generally cannot be routed by key as intended and may be skipped in grouping operations. Define a clear policy:
- Drop records missing customerId.
- Route to a separate quarantine topic.
- Generate a fallback key with clear semantics.
- Emit metrics tracking the null-key rate.

Do not assign one shared default key to all invalid records if doing so funnels them into a single partition and creates a hot key.

## 9. How Internal Topics Are Created and Managed

Kafka Streams manages repartition topics automatically. Applications do not need to manually create topics via AdminClient for each standard DSL operator.

Key characteristics:

- Topics are named after application.id and processor/repartition names.
- Default partition count derives from upstream topic partitions; it can be specified explicitly via Repartitioned.
- Repartition topics are internal topics belonging to that application.
- Data is written and then read by sub-topologies.
- Kafka Streams manages purging consumed records.
- Topics typically use cleanup.policy=delete and infinite retention time, because the framework manages deleting processed records.
- Never use repartition topics for long-term storage.

### 9.1. Replication Factor

Repartition topics are still Kafka topics and are subject to broker failures. Kafka Streams provides the replication.factor setting for internal topics.

~~~java
Properties props = new Properties();

props.put(
    StreamsConfig.APPLICATION_ID_CONFIG,
    "order-analytics"
);
props.put(
    StreamsConfig.BOOTSTRAP_SERVERS_CONFIG,
    "kafka-1:9092,kafka-2:9092,kafka-3:9092"
);
props.put(
    StreamsConfig.REPLICATION_FACTOR_CONFIG,
    3
);
~~~

A replication factor of 3 improves broker fault tolerance at the cost of extra disk/network. Pair this with broker count, min.insync.replicas, and producer acknowledgments according to cluster durability policy.

In older Kafka versions, the default replication factor for internal topics could differ. On broker versions supporting suitable defaults, -1 can defer to the broker default. For production, set replication factor explicitly after checking your Kafka Streams and broker versions.

### 9.2. ACLs for Internal Topics

When security is enabled, Kafka Streams clients need permissions to create and use internal topics. Depending on cluster configuration, grant appropriate permissions to:
- Create repartition topics.
- Write and read repartition topics.
- Read metadata and describe topics.
- Create changelog topics if the topology has state stores.
- Perform required administrative operations for internal resources.

ACL errors can prevent the application from starting or tasks from making progress. Do not grant broad permissions across all topics when access is only needed for the application's namespace.

### 9.3. Purging and Retention

Repartition topics typically have infinite retention because Kafka Streams needs records until downstream consumes them. The framework purges processed records via its internal topic mechanism.

The **repartition.purge.interval.ms** setting controls how often fully consumed records are purged. The default is typically 30 seconds in modern versions, though you should verify for your exact version.

Do not replace a repartition topic's cleanup policy or retention with standard business-topic policies unless you understand its internal lifecycle. Deleting unconsumed records can cause the topology to lose pending data.

## 10. Performance Cost of Repartitioning

Every repartition adds a Kafka write and read round-trip. At high throughput, this can account for a significant share of total processing cost.

Common costs:

1. Serializing keys and values.
2. Producer sending records to brokers.
3. Brokers appending logs and replicating.
4. Downstream consumer fetching records.
5. Deserializing keys and values.
6. Task scheduling and context switching.
7. Additional disk, network, and page cache usage.

For example, consider a stream at 100,000 records/second averaging 1 KB per record. Repartitioning generates hundreds of MB/s of additional internal traffic before counting protocol overhead and replication. Actual numbers depend on compression, batching, record sizes, and broker topology.

### 10.1. Avoiding Unnecessary Repartitioning

- Use groupByKey() when the current key is already right.
- Use mapValues() if only changing values.
- Do not call repartition() repeatedly if no partitioning change is needed.
- Have producers set the right key from the start when possible.
- Use the same key/partitioning strategy for topics meant to be joined.
- Inspect topologies to uncover redundant repartition topics.

### 10.2. Compression and Batching

Internal producers/consumers use Kafka Streams settings and corresponding producer/consumer settings. You can tune compression, batch size, linger, and fetch settings after measuring real load.

Do not raise batch sizes or buffers arbitrarily. Repartitioning sits on the topology's internal path; changing settings can affect latency, memory, and task processing times.

### 10.3. Topology Optimization

Kafka Streams includes topology optimization to eliminate or merge certain unnecessary steps, including opportunities to reduce repartition topics in eligible topologies.

Enable optimization when building the topology:

~~~java
Properties props = new Properties();

props.put(
    StreamsConfig.TOPOLOGY_OPTIMIZATION_CONFIG,
    StreamsConfig.OPTIMIZE
);

Topology topology = builder.build(props);
KafkaStreams streams = new KafkaStreams(topology, props);
~~~

The optimization property must be passed to the build(Properties) overload so the topology builder applies optimizations. Setting the property only when constructing KafkaStreams while calling the no-arg build() may fail to optimize the topology as expected.

After enabling optimization, inspect Topology.describe() and test semantics. Do not assume every repartition can be removed; some repartitions are essential for accurate grouping/joining.

## 11. Observing the Topology and Confirming Repartitioning

Use Topology.describe() to inspect sub-topologies, sources, processors, sinks, and internal topics:

~~~java
StreamsBuilder builder = new StreamsBuilder();

// Build stream operations here.

Topology topology = builder.build();

System.out.println(topology.describe());
~~~

In the topology description, look for:
- Sink nodes writing to repartition topics.
- Source nodes reading back from repartition topics.
- Processor nodes behind grouping or joining.
- Generated or explicitly configured internal topic names.

Topology descriptions help spot unexpected repartition topics or key-changing operations missing a repartition point before a stateful operation.

### 11.1. Inspecting on the Kafka Cluster

List topics:

~~~bash
kafka-topics.sh \
  --bootstrap-server kafka-1:9092 \
  --list
~~~

Describe an internal topic:

~~~bash
kafka-topics.sh \
  --bootstrap-server kafka-1:9092 \
  --describe \
  --topic order-analytics-orders-by-customer-repartition
~~~

The topic name in the command is illustrative only. Obtain actual names from Topology.describe() or cluster metadata.

Inspect:
- Partition count.
- Leader and replicas.
- ISR.
- Topic config.
- Throughput and log size.
- ACLs.
- Consumer lag of downstream tasks if exposed in metrics.

Do not manually edit or delete internal topics just because they show up in listings. Kafka Streams owns their lifecycle.

## 12. Testing Repartitioning

Tests should prove that records with matching keys reach the right downstream state/partition semantics, and Serdes serialize/deserialize properly.

### 12.1. TopologyTestDriver

TopologyTestDriver is useful for testing DSL logic without a real broker:

~~~java
@Test
void shouldAggregateOrdersByCustomer() {
    StreamsBuilder builder = new StreamsBuilder();

    KStream<String, OrderEvent> orders =
        builder.stream(
            "orders",
            Consumed.with(Serdes.String(), orderEventSerde)
        );

    KTable<String, Long> counts =
        orders
            .selectKey(
                (orderId, event) -> event.customerId()
            )
            .groupByKey(
                Grouped.with(
                    Serdes.String(),
                    orderEventSerde
                )
            )
            .count();

    counts
        .toStream()
        .to(
            "customer-order-counts",
            Produced.with(
                Serdes.String(),
                Serdes.Long()
            )
        );

    Properties props = new Properties();
    props.put(
        StreamsConfig.APPLICATION_ID_CONFIG,
        "order-count-test"
    );
    props.put(
        StreamsConfig.BOOTSTRAP_SERVERS_CONFIG,
        "dummy:9092"
    );

    try (TopologyTestDriver driver =
             new TopologyTestDriver(builder.build(), props)) {

        TestInputTopic<String, OrderEvent> input =
            driver.createInputTopic(
                "orders",
                new StringSerializer(),
                orderEventSerde.serializer()
            );

        TestOutputTopic<String, Long> output =
            driver.createOutputTopic(
                "customer-order-counts",
                new StringDeserializer(),
                new LongDeserializer()
            );

        input.pipeInput(
            "order-1",
            new OrderEvent("order-1", "customer-7", 100L)
        );
        input.pipeInput(
            "order-2",
            new OrderEvent("order-2", "customer-7", 200L)
        );

        List<KeyValue<String, Long>> results =
            output.readKeyValuesToList();

        assertThat(results)
            .contains(
                KeyValue.pair("customer-7", 1L),
                KeyValue.pair("customer-7", 2L)
            );
    }
}
~~~

This example is illustrative; your project needs matching models, Serdes, JUnit, and AssertJ. TopologyTestDriver tests topology semantics and state/output, without fully simulating brokers, networks, replication, ACLs, or multi-partition assignment.

### 12.2. Integration Tests with a Real Broker

Use EmbeddedKafka or Testcontainers when you need to confirm:
- Internal repartition topics are created.
- Partition counts are accurate.
- ACLs and replication factors are valid.
- Real producers/consumers serialize and deserialize through brokers.
- Task assignment and consumer lag.
- Application restarts and state recovery.
- Rebalances when scaling instances.
- Key ordering as data flows across multiple partitions.

For joins, test at least two topics sharing keys where records are published by independent producers. Verify identical keys reach identical partitions on both sides.

## 13. Common Errors

### 13.1. Changing Key and Aggregating Without Repartitioning

Symptoms:
- Counts are split across tasks.
- One customer has multiple unexpected state results.
- Joins miss results because matching keys sit on different partitions.

Resolution:
- Use DSL operations with automatic repartition semantics.
- Or call repartition() explicitly before stateful operations.
- Inspect Topology.describe().

### 13.2. Wrong Serde for the New Key

Symptoms:
- SerializationException.
- DeserializationException.
- Tasks fail when starting to process the repartition topic.

Resolution:
- Specify key/value Serdes via Grouped or Repartitioned.
- Check the key type after selectKey()/map().
- Verify corresponding serializers and deserializers.

### 13.3. Joining Two Un-Co-Partitioned Topics

Symptoms:
- Kafka Streams reports a co-partitioning error.
- Join results are missing or mismatched.
- Two topics have different partition counts.

Resolution:
- Ensure matching partition counts.
- Use identical key encoding.
- Use identical partitioners.
- Repartition both streams with identical partition counts and partitioning strategies if needed.

### 13.4. Using groupBy() Instead of groupByKey()

Symptoms:
- Topology has unnecessary repartition topics.
- Increased network and broker I/O.
- Higher latency.

Resolution:
- If grouping by the existing key, use groupByKey().
- Only use groupBy() when genuinely computing a new grouping key.

### 13.5. Too Many Repartition Topics

Symptoms:
- Numerous internal topics.
- Topology split into many sub-topologies.
- Low throughput, increased network and disk usage.
- Slower application startup and recovery.

Resolution:
- Read Topology.describe().
- Avoid changing keys multiple times.
- Have producers put the needed key in the source topic when feasible.
- Consider topology optimization.
- Name operators for easier tracking.

### 13.6. Internal Topic Cannot Be Created

Causes:
- Missing ACLs.
- Replication factor exceeds available brokers.
- Brokers fail to meet min.insync.replicas.
- Invalid topic configs.
- Old application ID or internal topics conflict with the new topology.

Resolution:
- Check worker/application logs.
- Check ACLs and Admin permissions.
- Check broker health, replication, and ISR.
- Check application.id and topology version.
- Follow proper migration/recovery procedures instead of manually deleting topics.

### 13.7. Hot Keys

Symptoms:
- One partition shows markedly higher lag.
- One task consumes most of the CPU.
- Adding stream threads does not raise throughput proportionally.

Resolution:
- Inspect key distribution.
- Consider two-stage aggregation or controlled sharding.
- Measure skew before raising partition counts.
- Do not break grouping semantics merely to spread load.

## 14. Process for Designing Repartitioning for a New Stream

1. Identify the source topic's key and active partitioner.
2. Identify the key needed for downstream aggregations or joins.
3. Check whether the current key already fits the requirement.
4. If the key changes, use selectKey() or groupBy().
5. Choose groupByKey() if the key is already right; avoid unnecessary groupBy().
6. Specify Serdes for the new key/value.
7. For joins, verify co-partitioning on both sides.
8. Specify partition counts if controlling downstream parallelism.
9. Check any custom partitioners.
10. Use Topology.describe() to verify internal repartition nodes.
11. Test with TopologyTestDriver and real brokers as needed.
12. Measure throughput, lag, latency, disk, and network after deployment.
13. Document internal topic names, ACLs, replication, and runbooks.

## 15. Production Checklist

| Item | Question to Confirm |
|---|---|
| Source key | Which key partitions the input topic? |
| Target key | Which key do aggregations/joins require? |
| Key-changing ops | Are selectKey(), map(), or groupBy() present? |
| DSL behavior | Does groupByKey() trigger repartition due to upstream key changes? |
| Explicit repartition | Do you need control over name, Serdes, partition count, or partitioner? |
| Serdes | Do key/value Serdes match the new types? |
| Co-partition | Do join inputs share partition count and partitioning strategy? |
| Partition count | Are partitions sufficient for downstream tasks and throughput? |
| Hot keys | Does any key dominate traffic? |
| Internal topics | Are names, replication factor, ACLs, and topic configs right? |
| Lifecycle | Is Streams' purge and cleanup management understood? |
| Optimization | Can repartitions be reduced while keeping semantics? |
| Observability | Are internal topic throughput, lag, and task metrics tracked? |
| Recovery | Can application restarts restore and resume processing? |
| Migration | Is there a rollout plan when changing partition counts or topology? |

## 16. Conclusion

A repartition topic is an internal topic enabling Kafka Streams to move records to partitions matching a new key. It is required when data must be grouped or joined by a key whose existing partition mapping does not guarantee matching keys sit on the same task.

The DSL can automatically repartition after key-changing operations like selectKey() or map() when subsequent grouping/joining needs redistribution. groupBy() always repartitions; groupByKey() repartitions only when the stream is flagged as needing repartition. repartition() lets applications explicitly set names, partition counts, Serdes, and partitioners.

Every repartition adds Kafka write/read round-trips affecting latency, network, disk, replication, and recovery. Choose the right keys from the start, keep Serdes and partitioners consistent, guarantee co-partitioning for joins, inspect topologies before deployment, and monitor internal topics in production.

## References

- Apache Kafka Streams DSL: https://kafka.apache.org/44/streams/developer-guide/dsl-api/
- Apache Kafka Streams configuration: https://kafka.apache.org/44/streams/developer-guide/config-streams/
- Apache Kafka Streams internal topics: https://kafka.apache.org/44/streams/developer-guide/manage-topics/
- Kafka Streams KStream API: https://kafka.apache.org/44/javadoc/org/apache/kafka/streams/kstream/KStream.html
- Kafka Streams Repartitioned API: https://kafka.apache.org/44/javadoc/org/apache/kafka/streams/kstream/Repartitioned.html
