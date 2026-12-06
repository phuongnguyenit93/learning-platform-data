# Co-partitioning and Conditions for Accurate Joins

Kafka Streams performs joins by key. For two records with the same key to meet inside the same task, input data across joined topics must be **co-partitioned**: matching partition counts and matching rules mapping a logical key to the same partition. Simply sharing a field name or visible JSON value is not enough; key bytes, serializers, and partitioners must also align.

Co-partitioning is a critical prerequisite for `KStream-KStream`, `KStream-KTable`, and `KTable-KTable` joins. If records with the same key sit on different partitions, a task cannot look up records on another partition to pair them. This article explains partitioning requirements, re-keying/repartitioning, choosing `GlobalKTable` when appropriate, and the timing and testing conditions needed for joins to produce correct results.

## 1. What Is Co-partitioning?

Two topics are co-partitioned when their partitions are organized such that any records with the same logical key are placed on the same partition number across both topics.

For example, topics `orders` and `payments` both have six partitions:

```text
orders                         payments
partition 0  ----------------  partition 0
partition 1  ----------------  partition 1
partition 2  ----------------  partition 2
partition 3  ----------------  partition 3
partition 4  ----------------  partition 4
partition 5  ----------------  partition 5
```

If key `order-2048` maps to partition 3 of `orders`, then the `payment` record with the same key must land in partition 3 of `payments`. The Kafka Streams task handling partition 3 can read data from both inputs and perform the join.

Co-partitioning normally requires these conditions:

1. Input topics have the same partition count.
2. Identical logical keys serialize to compatible key bytes.
3. Topics use the same partitioning rule (partitioner/hash logic) or rules designed to yield identical outcomes.
4. No producer manually overrides partitions in a way that sends the same key to a different partition.
5. Keys are non-null and share the same business meaning on both sides of the join.

Equal partition counts are necessary for standard partitioned joins, yet insufficient on their own to ensure data lands in the right place. For example, two topics may both have six partitions while one producer uses `orderId` as the key and the other uses `customerId`; they are not co-partitioned by `orderId` because the key values differ.

## 2. Why Do Joins Require Co-partitioning?

Kafka Streams divides inputs into tasks by partition. One task reads corresponding partitions of its input topics and processes records locally. It does not issue arbitrary cross-cluster queries to every partition for each record.

Suppose:

- `orders` partition 2 contains `{key=order-2048, value=Order(...)}`.
- `payments` partition 5 contains `{key=order-2048, value=Payment(...)}`.

Both records share the same key yet sit on different partitions. The task reading `orders-2` does not automatically look inside `payments-5`, so the join produces no expected match. Both records may exist in Kafka, yet the join still fails to match them.

```mermaid
flowchart LR
    A[orders partition 2] --> T2[Task 2]
    B[payments partition 5] --> T5[Task 5]
    T2 -. cannot see record on partition 5 .-> T5
    T2 --> X[No joined pair created]
```

When properly co-partitioned:

```mermaid
flowchart LR
    A[orders partition 2] --> T[Task 2]
    B[payments partition 2] --> T
    T --> J[Join by key]
    J --> O[Joined result]
```

Co-partitioning routes records with the same key to the same task. This lets Kafka Streams execute joins efficiently without shuffling all data between tasks on every lookup.

## 3. Partition Counts Must Match

For standard partitioned joins, input topics must have identical partition counts. Example:

| Topic | Partition Count | Result |
|---|---:|---|
| `orders` | 6 | |
| `payments` | 6 | Can co-partition if keys/partitioners are also consistent |
| `customers` | 3 | Cannot directly co-partition with 6-partition `orders` |
| `shipments` | 12 | Cannot directly co-partition with 6-partition `orders` |

Create topics with matching partition counts from the start:

```bash
kafka-topics.sh --bootstrap-server localhost:9092 \
  --create --topic orders \
  --partitions 6 --replication-factor 3

kafka-topics.sh --bootstrap-server localhost:9092 \
  --create --topic payments \
  --partitions 6 --replication-factor 3
```

Replication factor does not govern co-partitioning; it determines how many replicas each partition has. Two topics can have different replication factors and still co-partition if partition counts and key mappings match, though replication settings should follow durability requirements.

Kafka Streams can validate certain metadata conditions like partition counts when initializing a topology. If it detects inputs failing requirements, the application may fail to start or report a topology/partition error. However, metadata validation cannot prove every producer serializes keys and partitions correctly; that must be ensured through design and testing.

## 4. Identical Logical Keys Must Map to the Same Partition

Kafka producers choose partitions based on serialized key bytes, partition count, and partitioner. With the default partitioner, key bytes determine the partition when the key is non-null. Exact hashing details depend on Kafka client version; what matters is that producers for joined topics follow compatible rules.

Example using the same key value:

```java
producer.send(new ProducerRecord<>(
        "orders", "order-2048", orderEvent));

producer.send(new ProducerRecord<>(
        "payments", "order-2048", paymentEvent));
```

If both topics share the same partition count and producers use identical key serialization/partitioning, identical keys map to the same partition.

### Same Display Value Does Not Guarantee Same Key Bytes

Suppose one producer serializes key `2048` as a UTF-8 string (`"2048"`), while another serializes it as a binary integer. Both keys represent the same business concept yet produce different bytes; the partitioner may pick different partitions.

Elements that must match:

- Key type and Serde.
- Key encoding/serialization.
- Value normalization (case, whitespace, Unicode normalization, ID formatting).
- Partitioner and related settings.
- Partition logic if a producer specifies partitions manually.

For example, `CUS-73`, `cus-73`, and `CUS-73 ` are three distinct strings unless normalized. If two join sides normalize differently, they may not only land on different partitions, but also fail key equality checks.

## 5. Keys Must Share the Same Business Meaning

Co-partitioning is not purely a hashing technicality. Both streams must join on the same identifier.

Example:

| Topic | Current Key | Value Contains |
|---|---|---|
| `orders` | `orderId` | `orderId`, `customerId`, `amount` |
| `payments` | `paymentId` | `paymentId`, `orderId`, `amount` |

If you want to join orders with payments by `orderId`, the two topics use keys with different meanings. Even with six partitions each, `orders` is partitioned by `orderId`, while `payments` is partitioned by `paymentId`; joining by `orderId` will not work directly.

There are two design paths:

- Use `orderId` as the key on both topics if that is the primary access pattern and per-order ordering matters.
- Keep existing keys while creating a re-keyed and repartitioned stream keyed by `orderId` prior to joining.

Do not pick keys solely for serialization convenience. Identify which entities need co-location, which ordering must be preserved, and which joins/groupings are required before designing topics.

## 6. Example of a Properly Keyed KStream-KTable Join

Suppose the `orders` topic uses `orderId` as its key, while `customers` uses `customerId` as its key. The goal is to enrich orders with customer details. We must re-key the order stream to `customerId`, then repartition the stream so the new key redistributes properly.

Assume both topics have six partitions. DSL example:

```java
KStream<String, Order> orders = builder.stream(
        "orders",
        Consumed.with(Serdes.String(), orderSerde));

KTable<String, Customer> customers = builder.table(
        "customers",
        Consumed.with(Serdes.String(), customerSerde));

KStream<String, Order> ordersByCustomer = orders
        .selectKey((orderId, order) -> order.customerId())
        .repartition(Repartitioned.<String, Order>as("orders-by-customer")
                .withKeySerde(Serdes.String())
                .withValueSerde(orderSerde)
                .withNumberOfPartitions(6));

KStream<String, EnrichedOrder> enriched = ordersByCustomer.join(
        customers,
        (order, customer) -> new EnrichedOrder(
                order.orderId(),
                customer.customerId(),
                customer.name(),
                order.amount()),
        Joined.with(Serdes.String(), orderSerde, customerSerde));

enriched.to(
        "orders.enriched",
        Produced.with(Serdes.String(), enrichedOrderSerde));
```

Explanation:

1. `orders` reads records keyed by `orderId`.
2. `selectKey()` switches the key to `customerId` extracted from the value.
3. `repartition()` writes records to an internal repartition topic with the new key.
4. The repartition topic has six partitions, matching the `customers` topic.
5. The `KStream-KTable join` looks up customers by `customerId`.
6. The sink writes results to `orders.enriched`.

`Order`, `Customer`, `EnrichedOrder`, and the Serdes are application-defined types. In production, derive partition counts from configuration/provisioning verified against actual topics; do not hardcode `6` if environments may vary. Calling `repartition()` adds network/disk I/O and an internal topic, yet makes the re-keying redistribution boundary explicit.

### The DSL Can Auto-Repartition When Needed

Operations like `selectKey()` or `map()` flag a stream as key-changed. The Kafka Streams DSL can automatically insert a repartition step before key-based operations like grouping/joining when needed. However, the default repartition partition count might not match the other topic or specific application requirements. Use `repartition(Repartitioned...)` explicitly when you need control over topic name, Serdes, partitioner, or partition count.

`mapValues()` changes only the value and preserves the key, so it generally does not trigger repartitioning on its own.

## 7. KStream-KStream Joins and Co-partitioning

A KStream-KStream join pairs two streams by key within a time window. Beyond co-partitioning, records must also satisfy timestamp/window conditions.

Example where `orders` and `payments` both have six partitions and use `orderId` as key:

```java
KStream<String, OrderPlaced> orders = builder.stream(
        "orders",
        Consumed.with(Serdes.String(), orderPlacedSerde));

KStream<String, PaymentAuthorized> payments = builder.stream(
        "payments",
        Consumed.with(Serdes.String(), paymentSerde));

KStream<String, OrderPayment> orderPayments = orders.join(
        payments,
        (order, payment) -> new OrderPayment(
                order.orderId(), order.amount(), payment.paymentId()),
        JoinWindows.ofTimeDifferenceAndGrace(
                Duration.ofMinutes(5),
                Duration.ofMinutes(1)),
        StreamJoined.with(
                Serdes.String(), orderPlacedSerde, paymentSerde));
```

Here, both records must share `orderId`, sit on the same partition, and carry timestamps within the 5-minute join window. A 1-minute grace period accommodates some late-arriving records according to your Kafka Streams version's semantics.

Co-partitioning only guarantees that records with matching keys can be processed in the same task. It does not guarantee a match if timestamps fall outside the window, keys differ, records were filtered out, or grace period expired.

### Windows Are the Second Condition

KStream-KStream joins are time-bounded. For instance, an order arrives with timestamp 10:00 and a payment arrives with timestamp 10:12; with a 5-minute window, the two records do not join despite sharing the same key and partition.

Design must define:

- Whether timestamps come from Kafka records or event time inside payloads.
- Maximum time spread between two events representing the same business pairing.
- Grace period for late-arriving records.
- Window state store retention.
- Policy for handling records arriving after the window closes.

Do not pick an overly wide window just to avoid misses. Large windows increase state size, disk, memory, and retention overhead.

## 8. KStream-KTable Join: Key Lookup Against Current State

A KStream-KTable join uses the stream record's key to look up the current value in the KTable. This is a non-windowed join unlike KStream-KStream joins.

Example:

```java
KStream<String, Order> orders = builder.stream(
        "orders",
        Consumed.with(Serdes.String(), orderSerde));

KTable<String, Customer> customers = builder.table(
        "customers",
        Consumed.with(Serdes.String(), customerSerde));

KStream<String, EnrichedOrder> enriched = orders.join(
        customers,
        (order, customer) -> EnrichedOrder.from(order, customer),
        Joined.with(Serdes.String(), orderSerde, customerSerde));
```

Here `orders` must be keyed by `customerId` to match `customers`. The stream and table must be co-partitioned. When an order is processed, Kafka Streams queries the current state of that customer inside the task.

Important note: a KStream-KTable join does not automatically query table history at the order's exact event time. It uses whatever KTable state the task holds when processing the stream record. If a customer updates around the same time as an order, results can depend on input processing order inside the task; there is no global ordering across two topics.

If business logic needs "customer details as of when the order was created", design a versioned/time-history data model or an explicit temporal lookup. Standard KTables represent the latest state per key.

## 9. KTable-KTable Join

A KTable-KTable join combines two changelog tables by matching key. Both sides must be co-partitioned so state for identical keys is handled within the same task.

Example:

```java
KTable<String, Customer> customers = builder.table(
        "customers",
        Consumed.with(Serdes.String(), customerSerde));

KTable<String, CustomerTier> tiers = builder.table(
        "customer-tiers",
        Consumed.with(Serdes.String(), tierSerde));

KTable<String, CustomerProfile> profiles = customers.join(
        tiers,
        (customer, tier) -> new CustomerProfile(
                customer.customerId(), customer.name(), tier.level()));

profiles.toStream().to(
        "customer-profiles",
        Produced.with(Serdes.String(), profileSerde));
```

`customers` and `customer-tiers` need the same partition count and key mapping on `customerId`. When either side updates, the KTable join can emit an update for the joined result. If one side deletes a key via tombstone, the join output updates according to table join semantics.

KTable is a changelog table: records with a key and null value represent tombstones/deletions. Downstream consumers must understand delete/tombstone semantics and not treat null values as normal business objects.

## 10. GlobalKTable: When Co-partitioning Is Not Required

`GlobalKTable` is a table fully replicated by Kafka Streams to every stream application instance. Because every instance holds the entire table locally, KStream-GlobalKTable joins do not require the stream topic and global table topic to co-partition by the same key.

Example where the stream is keyed by `orderId` yet needs to look up customers by `customerId` inside the value:

```java
KStream<String, Order> orders = builder.stream(
        "orders",
        Consumed.with(Serdes.String(), orderSerde));

GlobalKTable<String, Customer> customers = builder.globalTable(
        "customers",
        Consumed.with(Serdes.String(), customerSerde));

KStream<String, EnrichedOrder> enriched = orders.join(
        customers,
        (orderId, order) -> order.customerId(),
        (order, customer) -> EnrichedOrder.from(order, customer));
```

The key mapper `(orderId, order) -> order.customerId()` picks the lookup key for the global table. The stream does not need to re-key or repartition just to query customers.

Trade-offs of GlobalKTable:

- Every application instance must read and store the entire global table.
- Network, disk, and memory costs scale with table size and instance count.
- Global state restore/rebalance times can be long.
- No co-partitioning requirement, yet global table data still needs updates and can lag behind its source.
- Better suited to relatively small, slowly changing reference tables needing lookups by a key different from the stream key.

Do not use GlobalKTable for a table with hundreds of millions of rows if each instance lacks resources. For large tables, consider a co-partitioned KTable, a materialized lookup service, or a suitable data product architecture.

## 11. Repartitioning When Changing Keys

Changing keys is common prior to joining. For example, `orders` is keyed by `orderId` yet needs to join `payments` by `customerId`.

```java
KStream<String, Order> ordersByCustomer = orders
        .selectKey((orderId, order) -> order.customerId())
        .repartition(Repartitioned.<String, Order>as("orders-by-customer")
                .withKeySerde(Serdes.String())
                .withValueSerde(orderSerde)
                .withNumberOfPartitions(6));
```

`repartition()` introduces an internal write/read boundary:

1. A processor produces records with the new key.
2. An internal sink serializes and writes records to the repartition topic.
3. Kafka routes records by the new key and partitioner.
4. An internal source reads the repartition topic.
5. Subsequent processors process records partitioned by the new key.

Repartitioning has costs:

- Extra Kafka produce/fetch and network traffic.
- Extra disk I/O and internal topic storage.
- Higher latency.
- Compatible key/value Serdes required.
- Sufficient partitions and replication needed for internal topics.

Do not repartition repeatedly on the same key if the topology is already co-partitioned and keys have not changed. Read `Topology.describe()` to spot `repartition` nodes and generated internal topics.

## 12. Co-partitioning and Changing Partition Counts After Data Exists

Adding partitions to a topic is not just a capacity adjustment. With key-based partitioners, raising partition counts alters key-to-partition mapping for new records. Existing records stay on old partitions; Kafka does not migrate them automatically.

For instance, `orders` and `payments` initially have six partitions each. Later, only `orders` increases to nine partitions:

- Metadata for the two topics no longer matches in partition count.
- Kafka Streams joins may refuse to start or raise co-partitioning errors.
- Even if `payments` increases to nine afterward, historical records written when topics had six partitions remain on their old partitions under the old mapping.
- The same key may have old and new records sitting on different partitions across the two topics.

Therefore, do not assume expanding both topics later automatically restores full co-partitioning for historical data.

### Partition Count Migration Plan

If partition counts must change:

1. Create a new set of topics with the matching target partition count.
2. Re-read/replay or copy historical data to the new topics using consistent partitioner/key contracts.
3. Run controlled dual-write or cutover so no new changes are missed.
4. Reconcile keys and partition mappings on the new data.
5. Switch the topology over to the new topics.
6. Monitor join results, lag, and duplicates during transition.
7. Decommission old topics once rollback and replay windows expire.

This is a data migration, not just a topic config tweak. Account for retention, source of truth, idempotency, and records arriving during backfill.

## 13. What Can Kafka Streams Verify Automatically?

Kafka Streams inspects metadata to check source topic partition counts and can validate co-partitioning when building/starting topologies or when metadata updates. Some invalid configurations fail fast with clear errors before joins run.

However, the runtime cannot verify whether all producers:

- Use the same logical key.
- Serialize keys to identical bytes.
- Use the same custom partitioner.
- Avoid manually writing skewed partitions.
- Normalize IDs identically.

Thus, partition count validation in Kafka Streams is only partial verification. Data contracts must specify keys, Serdes, partitioners, and topic partition counts; producer integration tests must prove identical keys hit identical partitions across topics.

## 14. Verifying Partition Mapping via Producer Metadata

You can write an integration test sending the same key to two topics using production producer configs and comparing partitions in `RecordMetadata`:

```java
RecordMetadata orderMetadata = producer.send(
        new ProducerRecord<>("orders", "order-2048", orderEvent))
        .get();

RecordMetadata paymentMetadata = producer.send(
        new ProducerRecord<>("payments", "order-2048", paymentEvent))
        .get();

assertEquals(orderMetadata.partition(), paymentMetadata.partition());
```

Repeat across representative keys and verify both topics share the same partition count. Tests must use the exact key serializers, partitioners, and producer configs used in production; testing with `StringSerializer` does not prove real producers using Protobuf keys or custom partitioners map identically.

Inspect topic metadata with `AdminClient.describeTopics()` and confirm partition counts before launching the Kafka Streams application. If provisioning is managed via IaC, validate partition counts directly inside deployment pipelines.

## 15. Testing Joins with TopologyTestDriver and Real Brokers

`TopologyTestDriver` is helpful for testing join logic with input records having fixed keys/timestamps. Example tests:

- Send an order and payment with matching key and timestamps inside the window; expect joined output.
- Send two records with different keys; expect no join.
- Send matching keys with timestamps outside the window; expect no join.
- Test late-arriving records within the grace period.
- Test null keys and tombstones per expected semantics.
- Test re-key/repartition logic if present in the topology.

However, `TopologyTestDriver` does not fully simulate broker metadata, partition assignment, custom producer partitioners, or co-partitioning failures across real topics. Integration tests against real Kafka brokers/containers are needed to verify:

1. Topics have the right partition counts.
2. Producers route identical keys to identical partitions across all input topics.
3. Kafka Streams starts the topology against real metadata.
4. Repartition topics are created with the intended partition count.
5. Join output is accurate when records span multiple partitions.
6. Behavior after topic partition counts or producer configs change.

## 16. Common Causes of Missing Join Results

| Symptom | Possible Cause | Check / Resolution |
|---|---|---|
| Both topics have same partition count yet join misses matches | Key mapping or key bytes differ | Compare actual keys, Serdes, partitioners, and partition metadata |
| Topology reports un-co-partitioned error | Input topics have differing partition counts | Check `describeTopics`, create/repartition topics to matching counts |
| Join fails to match despite identical keys in logs | One side wrote to a different partition or used another key serializer | Send test records with same key and compare `RecordMetadata.partition()` |
| Joined on wrong entity | One topic uses `orderId`, another uses `paymentId` | Re-key to join key and repartition, or fix producer contract |
| Join yields no results after `selectKey()` | Missing repartition or wrong repartition partition count | Inspect topology, use explicit `.repartition(Repartitioned...)` |
| KStream-KStream has matching keys yet no join | Timestamps outside window or record arrived past grace period | Check TimestampExtractor, window, grace, and late-record metrics |
| KStream-KTable gets stale value | KTable state had not received update when stream record processed | Check processing order; if as-of event time is needed, use versioned/temporal lookup |
| Null keys do not join | Keyless records may be skipped in joins | Ensure valid keys before source/join |
| Partition increase broke joins post-migration | Old and new records use differing partition mappings | Rebuild/migrate data to new topics with unified partitioning |
| GlobalKTable exhausts worker memory | Every instance holds the entire table | Shrink lookup table or switch to co-partitioned KTable |

## 17. Checklist for Designing Co-partitioned Topics

**Data contracts and keys:**

- Identify which entity is the join key: `orderId`, `customerId`, `accountId`, or another key.
- Ensure the same entity yields identical logical keys across all joined topics.
- Standardize key normalization for case, whitespace, Unicode, and format.
- Use identical key types and compatible serialization/Serdes.
- Avoid null keys for records requiring joins.
- Prevent producers from manually picking partitions outside the shared partitioner.

**Topics and partitions:**

- Create input topics with identical partition counts from the start.
- Verify partition count metadata before starting the Streams app.
- Size partition counts for throughput, parallelism, and growth.
- Never expand partitions on one side independently.
- If partition counts must change after data exists, plan new topic creation and backfill/repartition.

**Topology:**

- Use `selectKey()`/`map()` when switching join keys.
- Repartition after changing keys and before joining/grouping when required.
- Explicitly configure `Repartitioned` key/value Serdes and partition counts.
- Distinguish KStream-KStream windowed joins, KStream-KTable current-state joins, and KTable-KTable table joins.
- Pick `GlobalKTable` only when the table is small enough to tolerate full replication per instance.
- Inspect `Topology.describe()` to confirm repartition nodes/topics.

**Semantics and testing:**

- Define event timestamps, join windows, and grace periods for KStream-KStream.
- Understand that KStream-KTable uses current table state when processing stream records.
- Test tombstones/deletes and null keys/values.
- Verify partition mapping via producer metadata.
- Test topologies with `TopologyTestDriver` and integration tests against real brokers.
- Reconcile join outputs against source records using representative keys.

## 18. Key Takeaways

Co-partitioning guarantees that records sharing a logical key land on the same partition across joined topics. For standard partitioned joins, input topics must have identical partition counts, identical key serialization, and compatible partitioning rules. Equal partition counts are insufficient if one topic uses a differently semantic key or producers use differing partitioners/Serdes.

KStream-KStream joins require co-partitioning and also depend on time windows/grace periods. KStream-KTable joins look up current table state by key; KTable-KTable joins update output when either table changes. GlobalKTable is an exception because each instance holds a complete copy and can look up keys via a key mapper, at the cost of higher memory/network/restore overhead.

When changing keys, repartition to redistribute records before joining and check the repartition topic's partition count. Do not expand partitions on populated topics assuming historical records will rearrange themselves. Define keys/Serdes/partitioners in data contracts, verify partition mapping with broker metadata, and test joins with both in-window and boundary/failure cases.
