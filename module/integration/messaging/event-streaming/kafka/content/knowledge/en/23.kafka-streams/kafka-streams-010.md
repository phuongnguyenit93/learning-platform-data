# Joins Between KStream, KTable, and GlobalKTable

## Choosing the Right Join Type in Kafka Streams

Kafka Streams provides three abstractions commonly used when combining data:

- **KStream** represents a stream of events. Each record is an independent event; multiple records can share the same key.
- **KTable** represents the latest state per key. A new record updates the key's value; a tombstone removes the key from state.
- **GlobalKTable** also represents the latest state per key, but the entire table dataset is replicated to every Kafka Streams instance.

Joining these abstractions lets you enrich events with reference data, combine two event streams, or maintain a read model. The critical decision is not just the `join()` syntax, but also the lookup key, partitioning, when state becomes visible, repartitioning costs, and state store size.

In the KAFKA module, it is essential to distinguish KStream-KTable joins from KStream-GlobalKTable joins: KTable joins normally require key-based co-partitioning, whereas GlobalKTable allows lookups using a different key via a mapper because the full table is replicated on every instance.

## 1. Understanding the Three Abstractions Before Joining

### 1.1 KStream: Events Are Not Replaced by Key

KStream is an append-only record stream from a processing viewpoint. If a topic receives three events for `order-42`, the stream can contain all three:

```text
key=order-42 value=OrderPlaced
key=order-42 value=AddressChanged
key=order-42 value=OrderPaid
```

Each record is an event to process. KStream does not retain only one latest value per key.

### 1.2 KTable: Latest State by Key

KTable interprets a changelog topic by key. A new record for a key replaces its current value in the table:

```text
key=customer-7 value={name: "An", tier: "silver"}
key=customer-7 value={name: "An", tier: "gold"}
```

After the second record, the KTable state for `customer-7` is `tier=gold`. KTables are typically materialized into state stores for fast lookups.

If a record has a key and a `null` value, it is a tombstone: the key is removed from KTable state. A tombstone is distinct from an object with empty fields.

### 1.3 GlobalKTable: Full Copy on Every Instance

GlobalKTable also keeps the latest state per key, but every instance of the Kafka Streams application receives all partitions of the table topic and maintains a full local copy.

This allows a stream record to query GlobalKTable using a key computed from the value, without needing both inputs co-partitioned by the same key. In return, every instance must store and update the full table; storage, network, and restore costs grow with instance count.

### 1.4 Quick Comparison

| Characteristic | KStream | KTable | GlobalKTable |
|---|---|---|---|
| Meaning | Event stream | Latest state by key | Full replicated state |
| Multiple records with same key | All are events | New record updates value | New record updates value |
| Tombstone | Not a default state-deletion model | Deletes key from table | Deletes key from global table |
| State store | Not required | Usually materialized for joins/state | Global state store |
| Join key | Record key or mapper depending on join | Joined by shared key | Can use mapper to look up another key |
| Co-partitioning | Depends on join type | Required for KStream-KTable joins | Not required for KStream-GlobalKTable joins |
| Data scope per instance | Assigned partitions | Assigned partitions | Entire table on every instance |

## 2. KStream-KTable Join

### 2.1 How It Works

A KStream-KTable join looks up the current KTable value using the **KStream record key**. For each stream record, Kafka Streams looks up the table value with the same key and invokes `ValueJoiner` to produce the result.

For example, topic `orders-by-customer` is keyed by `customerId`; KTable `customers` is also keyed by `customerId`:

```mermaid
flowchart LR
    S[orders-by-customer\nKStream keyed by customerId] --> J[ KStream-KTable join ]
    T[customers\nKTable keyed by customerId] --> J
    J --> O[enriched-orders\nKStream]
```

If a stream record has key `customer-7`, the join retrieves the current customer state for `customer-7`. This join does not require a time window like a KStream-KStream join.

### 2.2 Java DSL Example with Compatible Keys

Suppose both the event stream and customer table are partitioned by `customerId`:

```java
KStream<String, OrderEvent> orders = builder.stream(
        "orders-by-customer",
        Consumed.with(Serdes.String(), orderEventSerde)
);

KTable<String, Customer> customers = builder.table(
        "customers",
        Consumed.with(Serdes.String(), customerSerde)
);

KStream<String, EnrichedOrder> enriched = orders.join(
        customers,
        (order, customer) -> new EnrichedOrder(
                order.orderId(),
                customer.customerId(),
                customer.name(),
                order.totalAmount()
        ),
        Joined.with(Serdes.String(), orderEventSerde, customerSerde)
);

enriched.to(
        "enriched-orders",
        Produced.with(Serdes.String(), enrichedOrderSerde)
);
```

`orderEventSerde`, `customerSerde`, and `enrichedOrderSerde` are application-configured Serdes, such as JSON or Avro. The output preserves the key of the input KStream, i.e., `customerId`.

### 2.3 Inner Join and Left Join

`join()` is an inner join: it only emits output when a matching KTable value exists for the stream record's key.

`leftJoin()` preserves stream records even when no table value is found:

```java
KStream<String, EnrichedOrder> enriched = orders.leftJoin(
        customers,
        (order, customer) -> new EnrichedOrder(
                order.orderId(),
                order.customerId(),
                customer == null ? "UNKNOWN" : customer.name(),
                order.totalAmount()
        ),
        Joined.with(Serdes.String(), orderEventSerde, customerSerde)
);
```

With a left join, `customer` can be `null`. The ValueJoiner must handle this case; do not call `customer.name()` without checking.

### 2.4 Joins Use Table State at Processing Time

A KStream-KTable join is a non-windowed join. With non-versioned KTables, each stream record queries whatever value currently sits in the state store when the record is processed. If a customer was just updated but the update has not reached the state store of the instance processing the stream, the event may be enriched with the old value.

When a KTable changes, Kafka Streams does not automatically replay all past stream records to generate new join outputs. Table updates only change the state seen by subsequent stream records.

If your requirements call for looking up historical table state as of an event's timestamp, examine versioned state stores/KTables and temporal join semantics in your Kafka Streams version. Never assume a KStream-KTable join is time-aligned or strictly synchronized across two topics by default.

## 3. Co-Partitioning: Critical Requirement for KStream-KTable

### 3.1 Why Co-Partitioning Is Needed

A KStream-KTable join runs in a distributed fashion. Each task handles a subset of stream partitions and must access the matching KTable partition for the same keys. Therefore, both inputs must have compatible partitioning:

- Same partition count.
- Same key partitioning rule / compatible partitioner.
- Identical keys must map to corresponding partitions on both topics.

For instance, if `customer-7` sits in partition 2 of the stream but partition 0 of the table, the task processing stream partition 2 cannot find that table row in its local state store.

### 3.2 Verifying Partition Count and Key Strategy

Before joining, inspect metadata for both topics:

```bash
kafka-topics.sh --bootstrap-server kafka-1:9092 \
  --describe --topic orders-by-customer

kafka-topics.sh --bootstrap-server kafka-1:9092 \
  --describe --topic customers
```

Check partition counts and confirm producers use identical key semantics. Equal partition counts are necessary but not sufficient if two producers use different partitioners or custom partition mappings.

Do not alter the partition count of a topic participating in a join without evaluating the consequences. When partition counts change, hashed keys can map to different partitions and break co-partitioning/ordering assumptions.

### 3.3 When the Stream Key Differs from the Lookup Key

In practice, `orders` is often keyed by `orderId`, while `customers` is keyed by `customerId`. A KStream-KTable join does not automatically read `customerId` inside the value to query the KTable; joins use the record key by default.

You can re-key the stream before joining:

```java
KStream<String, OrderEvent> ordersByCustomer = orders
        .selectKey((orderId, order) -> order.customerId())
        .repartition(Repartitioned.with(
                Serdes.String(),
                orderEventSerde
        ));

KStream<String, EnrichedOrder> enriched = ordersByCustomer.join(
        customers,
        (order, customer) -> EnrichedOrder.from(order, customer),
        Joined.with(Serdes.String(), orderEventSerde, customerSerde)
);
```

`selectKey()` changes the record key to `customerId`. `repartition()` writes the stream through an internal repartition topic to redistribute by the new key before the join. The KTable must still have a compatible partition count and partitioning for `customerId` keys.

Modern Kafka Streams versions can automatically insert a repartition node after certain key-changing operations when detecting a join that needs repartitioning. Use `repartition()` explicitly when you want direct control over topology and Serdes; inspect `Topology.describe()` to see which internal topics are actually created.

### 3.4 Repartitioning Cost

Repartitioning introduces an internal topic, record serialization/deserialization, and network traffic. It can raise latency, disk I/O, and consumer lag. If the join sits on a hot path, consider having producers publish the stream already keyed properly or designing topics around access patterns.

Do not change keys just for convenience in a join if the new key breaks partitioning/ordering required downstream. After joining, you can re-key back to an aggregate ID, though subsequent key-changing operations may require another repartition.

## 4. KStream-GlobalKTable Join

### 4.1 GlobalKTable Solves Differing Lookup Keys

GlobalKTable lets stream records use a mapper to compute a lookup key from the record's key/value. For example, `orders` is keyed by `orderId`, yet needs to look up customers by `order.customerId()`:

```mermaid
flowchart LR
    S[orders\nKStream keyed by orderId] --> J[KStream-GlobalKTable join\nlookup key = order.customerId]
    G[customers\nGlobalKTable replicated to every instance] --> J
    J --> O[enriched-orders\nKStream keyed by orderId]
```

Because every instance holds the entire GlobalKTable, stream records can look up any customer key without repartitioning the stream by customer ID and without co-partitioning between the two topics.

### 4.2 Java DSL Example

```java
KStream<String, OrderEvent> orders = builder.stream(
        "orders",
        Consumed.with(Serdes.String(), orderEventSerde)
);

GlobalKTable<String, Customer> customers = builder.globalTable(
        "customers",
        Consumed.with(Serdes.String(), customerSerde)
);

KStream<String, EnrichedOrder> enriched = orders.join(
        customers,
        (orderId, order) -> order.customerId(),
        (order, customer) -> new EnrichedOrder(
                order.orderId(),
                order.customerId(),
                customer.name(),
                order.totalAmount()
        )
);

enriched.to(
        "enriched-orders",
        Produced.with(Serdes.String(), enrichedOrderSerde)
);
```

The second argument is `KeyValueMapper`: it receives the stream record's key and value and returns the key used to look up the GlobalKTable. The third argument is `ValueJoiner`. The output retains the original KStream key (`orderId`).

### 4.3 Global Left Join

If you still want to emit orders when a customer is missing from the global store, use `leftJoin()`:

```java
KStream<String, EnrichedOrder> enriched = orders.leftJoin(
        customers,
        (orderId, order) -> order.customerId(),
        (order, customer) -> EnrichedOrder.fromNullable(order, customer)
);
```

`EnrichedOrder.fromNullable()` must handle `customer == null`. Inner `join()` emits nothing when the lookup key has no match; `leftJoin()` keeps the stream record and passes `null` as the table value to ValueJoiner.

### 4.4 GlobalKTable Requires No Co-Partitioning

`orders` and `customers` do not need matching partition counts, because each instance receives all GlobalKTable data instead of only a slice matching stream partitions.

This is a major advantage when:

- Stream key and lookup key differ.
- The reference table is relatively small and can be replicated on every instance.
- Lookups by multiple different keys are needed without creating multiple repartition topics.

However, GlobalKTable is not free: every instance must read, store, and restore the entire table. When customer counts grow very large, replication costs can outweigh KStream-KTable repartitioning costs.

### 4.5 Global Table Updates and Lookup Timing

GlobalKTable updates asynchronously on each instance. A stream record processed before an instance receives a new customer update may look up the stale value. There is no global barrier guaranteeing every instance applies the same table version simultaneously.

GlobalKTable also does not replay stream records when a customer row updates. Updates only alter lookup state for future stream records processed on that instance.

If strong consistency is required between events and reference data, include a version/sequence in payloads, check versions during joins, or design an appropriate synchronization flow. Do not use GlobalKTable when business rules demand joining accurately across a transactional boundary spanning two topics without coordination.

## 5. KStream-KTable vs. KStream-GlobalKTable: Which to Choose?

| Criterion | KStream-KTable | KStream-GlobalKTable |
|---|---|---|
| Lookup key | KStream record key | Key computed by `KeyValueMapper` |
| Co-partitioning | Required | Not required |
| Repartitioning | May be needed when stream changes key | Usually not needed to look up global table |
| State per instance | Table slice for assigned tasks/partitions | Entire table |
| Scaling | Splits table across partitions | Replicates table to every instance |
| Resources | Distributes state and restore across tasks | Increases storage/network with instance count |
| Use case | Joins on the same partition key | Lookups on small reference tables by another field |
| Example | Event key=`customerId`, table key=`customerId` | Event key=`orderId`, lookup by `customerId` |

Practical rules:

- Choose KStream-KTable when both data streams share a partition key and need to scale across partitions.
- Choose KStream-GlobalKTable when the lookup table is small enough to replicate, or the stream needs lookups by a different key without repartitioning.
- If the table is very large, GlobalKTable can exhaust RAM/disk/network and lengthen restore times; prefer a co-partitioned KTable or a different lookup architecture.

## 6. Comparison with KStream-KStream Joins

A KStream-KStream join combines two event streams, typically requiring `JoinWindows` since the two events can arrive at different times. It searches for matching records within the time window and produces output when records from both streams satisfy join conditions.

KStream-KTable and KStream-GlobalKTable are not windowed joins: a stream event looks up the current state of a table. This distinction matters:

| Join | Right-Side Data | Primary Condition | Result When Right Side Changes |
|---|---|---|---|
| KStream-KStream | Event stream | Key and time window | New event can match events in window |
| KStream-KTable | Latest state by key | Co-partitioning and matching key | Does not re-emit past stream events |
| KStream-GlobalKTable | Replicated state table | Key mapper lookup | Does not re-emit past stream events |

If the problem is "enrich an order event with the current customer profile", use KStream-KTable or GlobalKTable. If the problem is "match a payment event with a shipment event occurring within 10 minutes", look at KStream-KStream windowed joins.

## 7. KTable-KTable Joins in the Same Data Model

A KTable-KTable join combines two state tables sharing a primary key. It outputs a resulting KTable; when either side changes, the corresponding result can update.

Example customer table and loyalty table both keyed by `customerId`:

```java
KTable<String, Customer> customers = builder.table(
        "customers",
        Consumed.with(Serdes.String(), customerSerde)
);

KTable<String, Loyalty> loyalty = builder.table(
        "loyalty",
        Consumed.with(Serdes.String(), loyaltySerde)
);

KTable<String, CustomerProfile> profiles = customers.join(
        loyalty,
        (customer, level) -> new CustomerProfile(
                customer.customerId(),
                customer.name(),
                level.tier()
        )
);
```

KTable-KTable joins also require compatible key partitioning. When using left/outer joins, define semantics when one side is deleted via tombstone. This joins two states, unlike a KStream-KTable join which only emits output when a stream record arrives.

## 8. State Stores, Serdes, and Topologies

### 8.1 Serdes Must Be Right for Input, Repartition, and Output

Kafka Streams needs to serialize/deserialize keys and values when reading topics, repartitioning, accessing state stores/changelogs, and writing outputs. When changing keys before a join, provide suitable Serdes for the repartition topic.

Example:

```java
KStream<String, OrderEvent> ordersByCustomer = orders
        .selectKey((orderId, order) -> order.customerId())
        .repartition(Repartitioned.with(
                Serdes.String(),
                orderEventSerde
        ));
```

If Serdes are missing or use the wrong schema, failures may appear only once tasks begin processing records or restoring state stores. Configure Serdes explicitly in critical topologies and test with realistic data.

### 8.2 Materialized State Stores

KTables are often materialized for joins/lookups. You can name the store and configure Serdes:

```java
KTable<String, Customer> customers = builder.table(
        "customers",
        Consumed.with(Serdes.String(), customerSerde),
        Materialized.<String, Customer, KeyValueStore<Bytes, byte[]>>as("customers-store")
                .withKeySerde(Serdes.String())
                .withValueSerde(customerSerde)
);
```

Stable store names make topologies easier to observe and support Interactive Queries when needed. With GlobalKTable, the store is globally replicated on every instance; weigh size, retention, restore time, and storage engine.

### 8.3 Inspecting Topologies and Internal Repartition Topics

Print the topology to verify processors and internal topics:

```java
Topology topology = builder.build();
System.out.println(topology.describe());
```

Look for `REPARTITION`/source/sink nodes and internal topic names. Changing keys before a join may create repartition topics; KStream-GlobalKTable joins generally do not create repartition topics just to look up global keys.

Never delete internal repartition/changelog topics while the application is running. They are part of the topology and state recovery.

## 9. Handling Nulls, Tombstones, and Unmatched Data

### 9.1 KTable Tombstones

Records with a key and `null` value on a KTable's changelog delete that key from the state store. After a tombstone is applied, stream records looking up that key will find no table value.

### 9.2 Inner Join and Left Join

- Inner `join()` skips stream records with no table match.
- `leftJoin()` still produces output and passes `null` for the table side when unmatched.
- The joiner must clearly define how missing reference data is handled: tag as `UNKNOWN`, route to an error topic, or skip per business rules.

### 9.3 Null Stream Values

A KStream record with a `null` value is not the typical way to represent deletions in stream events. If producers can emit null payloads, filter/validate before joining to prevent errors or unintended outputs. Use tombstones in the KTable source topic when deleting keys from a table.

### 9.4 Schema Evolution

Serdes for KStreams and tables must stay compatible with schemas being produced. When modifying fields in customer/order models, deploy consumers capable of reading both old and new schemas following your compatibility strategy. With GlobalKTable, a deserialization failure on a single partition can stall global store updates across every instance.

## 10. Performance and Sizing

### 10.1 Cost of KStream-KTable

A KStream-KTable join looks up a state store by key. When properly co-partitioned, data is split across tasks and scales with partition count. Costs rise if stream repartitioning is required, state stores grow large, or RocksDB/cache sizing is insufficient.

Monitor:

- Repartition topic throughput and lag.
- State store size, restore time, and changelog throughput.
- Processing latency, records consumed/produced, and commit rate.
- Disk, page cache, heap, and RocksDB metrics.

### 10.2 Cost of GlobalKTable

Suppose a table has $N$ rows and each row occupies an average of $S$ bytes after deserialization/indexing. One instance needs approximately $N × S$ bytes for state data, excluding overhead, changelogs, and caches. With $M$ instances, total cluster resources devoted to global state scale roughly as $M × N × S$.

GlobalKTable can provide fast lookups and avoid repartitioning, yet large tables raise network bootstrap, disk usage, restore times, and startup latency. Benchmark real row counts rather than looking solely at compacted topic size on brokers.

### 10.3 Skew and Hot Keys

If one customer or tenant generates disproportionate event volume, all events for that key enter the same partition to preserve ordering. One task can become a bottleneck even while other tasks remain idle.

You cannot split a single aggregate key across multiple partitions while preserving native Kafka ordering. To increase throughput for hot keys, consider isolating workloads, reducing work inside the joiner, sharding state with sequence tracking, or revisiting ordering requirements.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using KStream-KTable when stream key differs from table key | Cannot find matching rows | `selectKey()` then repartition, or use GlobalKTable |
| Checking only partition counts | Keys can still land on different partitions due to differing partitioners | Align key encoding and partitioning strategy |
| Expanding partitions on one input topic | Breaks co-partitioning or alters key mappings | Plan migration/repartitioning |
| Using GlobalKTable for a massive table | Every instance must hold the entire table | Use a co-partitioned KTable or alternative lookup architecture |
| Assuming GlobalKTable updates synchronously cluster-wide | Instances may temporarily look up different versions | Use versions/sequences and enforce consistency controls |
| Thinking table updates replay old stream events | No new join output when only the table changes | Design stream/table triggers or KTable-KTable joins if needed |
| Ignoring null in left joins | NullPointerException | Check table value for null in ValueJoiner |
| Confusing tombstones with empty objects | State store does not delete key as expected | Use null value for proper tombstone semantics |
| Missing Serdes for repartitioning | Runtime serialization/deserialization errors | Configure key/value Serdes explicitly |
| Assuming same key across topics shares global order | Consumers see out-of-order events | Route into the same topic/partition or verify sequence numbers |

## 12. Join Design Process

1. Determine whether the left side is an event stream or table state.
2. Determine the lookup key: existing record key or a field inside the value.
3. If using KTable, ensure both inputs co-partition by the same key.
4. If the stream key is not right yet, use `selectKey()` and repartition with suitable Serdes.
5. If looking up by another key and the table is small enough, consider GlobalKTable.
6. Choose inner `join()` or `leftJoin()` based on unmatched record handling.
7. Clarify time semantics: current state, event-time, or windowed stream-to-stream.
8. Design tombstone, schema evolution, and null handling.
9. Measure state store size, repartition throughput, restore time, and processing latency.
10. Test table updates, stream updates, missing keys, tombstones, out-of-order inputs, and restarts.

## 13. Production Checklist

- KStream, KTable, and GlobalKTable are chosen appropriately for data semantics.
- Join keys are clearly defined; record keys are not confused with value fields.
- KStream-KTable inputs co-partition by partition count and partitioner.
- Repartition topics have suitable Serdes, retention, and capacity.
- GlobalKTable is small enough to replicate across every instance.
- Global table update lag and restore time are monitored.
- Inner/left joins handle missing keys and nulls explicitly.
- Tombstones are properly understood as table key deletions.
- No assumption is made that table updates replay old stream records.
- Event-time requirements are distinguished from current-state lookups.
- Key strategy preserves per-aggregate ordering and avoids unexpected hot keys.
- Schemas/Serdes are compatible between producers and the Streams application.
- Topologies are inspected to verify expected repartitions/stores.
- Restarts, state restoration, table updates, tombstones, and partition expansion are tested in staging.

## Conclusion

KStream represents events; KTable represents latest state by key; GlobalKTable is a full replica of that state on every Kafka Streams instance. KStream-KTable joins look up by record key and require both inputs to be co-partitioned. KStream-GlobalKTable joins use `KeyValueMapper` to choose the lookup key without co-partitioning, at the cost of replicating the entire table.

When designing joins, start from semantics and keys: determine the stream key, table key, whether re-keying/repartitioning is needed, whether the table is small enough for GlobalKTable, and whether consumers need current state or event-time joins. Handle inner/left joins, tombstones, Serdes, update lag, and state restoration explicitly. These decisions keep Kafka Streams enrichments accurate, scalable, and free of unexpected repartition or global replication costs.
