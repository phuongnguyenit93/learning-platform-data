# groupByKey, groupBy, aggregate, count, and reduce

Kafka Streams frequently needs to group records by a key to calculate counts, sums, statuses, or metrics per customer, account, or product. The Java DSL provides `groupByKey()` and `groupBy()` to define how records are grouped; `count()`, `reduce()`, and `aggregate()` then compute values over each group.

These are stateful operations: Kafka Streams must keep aggregated state per key and restore that state after application restarts. Understanding keys, partitions, repartition topics, Serdes, and the resulting `KTable` type is essential for both data correctness and good performance.

## 1. Why Group Records by Key?

Suppose the `orders` topic contains order events. Each record is keyed by `orderId`, while the value holds `customerId`, amount, and status:

| Kafka key | customerId | amountCents | Meaning |
|---|---|---:|---|
| `order-101` | `customer-7` | 25000 | First order of customer 7 |
| `order-102` | `customer-3` | 40000 | Order of customer 3 |
| `order-103` | `customer-7` | 15000 | Second order of customer 7 |
| `order-104` | `customer-7` | 32000 | Third order of customer 7 |

If you need to count orders by `orderId`, the current key already fits. If you need to count orders or sum revenue by `customerId`, you must switch the grouping key from `orderId` to `customerId`.

After grouping, Kafka Streams can maintain an aggregated value for each key:

| Group key | orderCount | totalAmountCents |
|---|---:|---:|
| `customer-7` | 3 | 72000 |
| `customer-3` | 1 | 40000 |

Grouping determines which records update the same state. Picking the wrong key can let a calculation succeed technically while failing to represent the intended business entity.

## 2. `groupByKey()` Keeps the Current Key

`groupByKey()` groups records using the key already present on the `KStream`. It does not change the key and returns a `KGroupedStream<K, V>` for calling aggregation operations.

```java
KStream<String, OrderEvent> orders = builder.stream(
        "orders",
        Consumed.with(Serdes.String(), orderEventSerde)
);

KGroupedStream<String, OrderEvent> ordersByOrderId =
        orders.groupByKey(
                Grouped.with(Serdes.String(), orderEventSerde)
        );

KTable<String, Long> countByOrderId = ordersByOrderId.count(
        Materialized.<String, Long, KeyValueStore<Bytes, byte[]>>as(
                "order-count-by-id"
        )
        .withKeySerde(Serdes.String())
        .withValueSerde(Serdes.Long())
);
```

Here each `orderId` is a group. If each order has only one event, counting by `orderId` may always yield 1; this shows an aggregation that is technically valid yet keyed incorrectly for the business question.

### When to Use `groupByKey()`?

Use it when the record's existing key is already the grouping attribute, for example:

- Key is `customerId` and you need event counts per customer.
- Key is `accountId` and you need transaction totals per account.
- Key is `productId` and you need update counts per product.

Example where the `account-transactions` topic is already written by producers with key `accountId`:

```java
KStream<String, Long> transactions = builder.stream(
        "account-transactions",
        Consumed.with(Serdes.String(), Serdes.Long())
);

KTable<String, Long> totalByAccount = transactions
        .groupByKey(Grouped.with(Serdes.String(), Serdes.Long()))
        .reduce(
                Long::sum,
                Materialized.<String, Long, KeyValueStore<Bytes, byte[]>>as(
                        "account-total-store"
                )
                .withKeySerde(Serdes.String())
                .withValueSerde(Serdes.Long())
        );
```

Each record holds a transaction amount as its value. `reduce(Long::sum)` adds the new value to the account's current total.

## 3. `groupBy()` Creates a New Grouping Key

`groupBy()` lets you compute a new grouping key from the current key and value via a `KeyValueMapper`. It returns a `KGroupedStream<KR, V>`, where `KR` is the new key type.

Example where `orders` uses `orderId` as the Kafka key, but we need to count orders by `customerId`:

```java
KGroupedStream<String, OrderEvent> ordersByCustomer = orders.groupBy(
        (orderId, order) -> order.customerId(),
        Grouped.with(Serdes.String(), orderEventSerde)
);

KTable<String, Long> countByCustomer = ordersByCustomer.count(
        Materialized.<String, Long, KeyValueStore<Bytes, byte[]>>as(
                "orders-count-by-customer"
        )
        .withKeySerde(Serdes.String())
        .withValueSerde(Serdes.Long())
);
```

The mapper receives both the old key (`orderId`) and value (`OrderEvent`) and returns the new key (`customerId`). The old key is no longer the grouping key for subsequent aggregations.

### Why Does `groupBy()` Usually Trigger Repartitioning?

Kafka Streams distributes records by partition. Records with the same key must be processed on the same partition so a single state store maintains one accurate state for that key. If the new grouping key differs from the key used to partition the source topic, records belonging to the same group may sit on different partitions.

Kafka Streams must repartition: write records to an internal repartition topic using the new key, then read that topic back so records with the same new key arrive on the same partition.

```mermaid
flowchart LR
    A[orders topic<br/>key = orderId] --> B[groupBy<br/>derive customerId]
    B --> C[(Internal repartition topic<br/>key = customerId)]
    C --> D[Group by customerId]
    D --> E[State store]
    E --> F[KTable result]
```

Repartitioning adds network I/O, serialization, disk I/O, and latency. It also creates an internal topic managed by Kafka Streams. Therefore, if business logic frequently groups by `customerId`, consider having producers key by `customerId` up front or creating an appropriately re-keyed stream.

`groupByKey()` usually avoids repartitioning if the existing key is already valid for distribution. However, if prior operations changed the key such as `selectKey()` or `map()` in a way that flags repartitioning, Kafka Streams may repartition before grouping. Do not guess from method names alone; inspect the built topology and internal topics at runtime.

## 4. Configuring Serdes for Grouping and Repartitioning

A Serde pairs a serializer and deserializer used by Kafka Streams to turn keys/values into bytes and back. When grouping triggers a repartition topic, Kafka Streams must know how to serialize the new key and forwarded value.

With `groupByKey()`:

```java
orders.groupByKey(
        Grouped.with(Serdes.String(), orderEventSerde)
);
```

With `groupBy()`:

```java
orders.groupBy(
        (orderId, order) -> order.customerId(),
        Grouped.with(Serdes.String(), orderEventSerde)
);
```

`Grouped.with(keySerde, valueSerde)` declares key/value Serdes at the grouping step. If omitted, Kafka Streams falls back to default Serdes from Streams configuration, which must match the actual data types. For custom classes such as `OrderEvent`, configure a matching Serde such as JSON, Avro, or Protobuf.

The Serde used for writing the repartition topic plays a different role from the state store Serde. When materializing results, also configure Serdes for the key and the aggregate type stored in the state store.

## 5. `count()` Counts Records in Each Group

`count()` counts records flowing through each group and returns `KTable<K, Long>`. Each key's value is its current cumulative count.

```java
KTable<String, Long> orderCountByCustomer = orders
        .groupBy(
                (orderId, order) -> order.customerId(),
                Grouped.with(Serdes.String(), orderEventSerde)
        )
        .count(
                Materialized.<String, Long, KeyValueStore<Bytes, byte[]>>as(
                        "order-count-by-customer"
                )
                .withKeySerde(Serdes.String())
                .withValueSerde(Serdes.Long())
        );
```

If three events for `customer-7` have passed through the stream, that key's value is 3. When the next event for the same customer arrives, the value updates to 4.

`count()` counts records; it has no built-in concept of "unique orders". If a producer sends the same event twice, the count increments twice. To count unique entities, design event IDs, deduplication, or a KTable keyed by entity ID before counting.

### `count()` Returns a KTable, Not a Single Final Result

A KTable represents the latest state by key. When a count changes, the KTable emits an update for that key. It does not re-emit the whole table on every event.

You can convert the KTable to a KStream to write updates to a topic:

```java
orderCountByCustomer
        .toStream()
        .to("customer-order-counts",
                Produced.with(Serdes.String(), Serdes.Long()));
```

The output topic now receives count updates, such as `customer-7 -> 3`, followed by `customer-7 -> 4`. Consumers must treat these as updated values per key, not independent incremental deltas to sum again.

## 6. `reduce()` Combines the Old Value and New Value

`reduce()` uses a `Reducer<V>` to combine the current aggregate with a new value. The aggregate type must match the input value type `V`, because the reducer takes two arguments of the same type and returns one value of that type.

Example summing transaction amounts per account:

```java
KStream<String, Long> transactions = builder.stream(
        "account-transactions",
        Consumed.with(Serdes.String(), Serdes.Long())
);

KTable<String, Long> balanceDeltaByAccount = transactions
        .groupByKey(Grouped.with(Serdes.String(), Serdes.Long()))
        .reduce(
                (currentTotal, newAmount) -> currentTotal + newAmount,
                Materialized.<String, Long, KeyValueStore<Bytes, byte[]>>as(
                        "account-amount-total"
                )
                .withKeySerde(Serdes.String())
                .withValueSerde(Serdes.Long())
        );
```

For values `100`, `50`, `-20` on the same account, the state becomes `100`, `150`, `130` respectively.

Another example is retaining the most recently processed value:

```java
KStream<String, String> values = builder.stream(
        "values",
        Consumed.with(Serdes.String(), Serdes.String())
);

KTable<String, String> latestProcessedValue = values
        .groupByKey(Grouped.with(Serdes.String(), Serdes.String()))
        .reduce(
                (currentValue, newValue) -> newValue,
                Materialized.<String, String, KeyValueStore<Bytes, byte[]>>as(
                        "latest-value-by-key"
                )
                .withKeySerde(Serdes.String())
                .withValueSerde(Serdes.String())
        );
```

Here "latest" means the record processed later in the partition/group's stream order, not necessarily the event with the highest business timestamp. If selection by event time is needed, compare timestamps inside the reducer and define a policy for late-arriving events.

`reduce()` fits when the aggregated state has the same type as the input value, such as numeric sums, min/max, or string combination. If you need to aggregate `OrderEvent` into a different state type like `CustomerSummary`, use `aggregate()`.

## 7. `aggregate()` Creates Arbitrary State Types

`aggregate()` is more flexible than `reduce()` because the aggregate type `VR` can differ from the input value type `V`. It requires three components:

- `Initializer<VR>` creates the initial state for each key when it first appears.
- `Aggregator<K, V, VR>` takes the key, new value, and current state to produce the next state.
- `Materialized` specifies the state store name and key/value Serdes for the state.

Example aggregating order count and total revenue per customer:

```java
public record CustomerSummary(long orderCount, long totalAmountCents) {
    public CustomerSummary add(long amountCents) {
        return new CustomerSummary(
                orderCount + 1,
                totalAmountCents + amountCents
        );
    }
}
```

```java
Serde<String> customerIdSerde = Serdes.String();
Serde<CustomerSummary> summarySerde = customerSummarySerde;

Materialized<String, CustomerSummary, KeyValueStore<Bytes, byte[]>> summaryStore =
        Materialized.<String, CustomerSummary, KeyValueStore<Bytes, byte[]>>as(
                "customer-order-summary"
        )
        .withKeySerde(customerIdSerde)
        .withValueSerde(summarySerde);

KTable<String, CustomerSummary> summaryByCustomer = orders
        .groupBy(
                (orderId, order) -> order.customerId(),
                Grouped.with(customerIdSerde, orderEventSerde)
        )
        .aggregate(
                () -> new CustomerSummary(0, 0),
                (customerId, order, current) ->
                        current.add(order.amountCents()),
                summaryStore
        );
```

`customerSummarySerde` is an application-provided Serde to serialize/deserialize `CustomerSummary`, implemented using JSON, Avro, or an appropriate format. `Bytes` and `KeyValueStore` are the standard store types when materializing aggregations into a key-value store.

On each event, the aggregator receives the customer's current state and returns a new state object. Using immutable records avoids mutating objects that might be shared or cached.

## 8. Comparing count, reduce, and aggregate

| Operation | Input Type | State | Result | Use Case |
|---|---|---|---|---|
| `count()` | Any `V` with valid Serde | `Long` | `KTable<K, Long>` | Counting records by key |
| `reduce()` | `V` | Also `V` | `KTable<K, V>` | Combining values of same type, like sum/min/max |
| `aggregate()` | `V` | Arbitrary `VR` | `KTable<K, VR>` | Building multi-field summaries or accumulators differing from input type |

Quick selection guide:

- Count how many events a customer triggered: `count()`.
- Sum `Long` amounts per account: `reduce(Long::sum)`.
- Compute order count, total revenue, and last seen timestamp together: `aggregate()` with a dedicated summary type.

Do not use `aggregate()` to replace every `count()` or `reduce()` case. Simpler operations make topologies easier to read and reduce maintenance overhead.

## 9. State Stores and Changelog Topics

`count`, `reduce`, and `aggregate` must persist state by key. Kafka Streams typically materializes state into a local state store, defaulting to RocksDB for persistent key-value stores. Local stores provide fast access while processing records.

To recover state if a process or machine is lost, Kafka Streams writes a changelog topic for the state store. When a task restarts or moves to another instance, state can be rebuilt by reading the changelog from Kafka. Thus, stateful aggregations do not live solely in application RAM.

Store names can be set via `Materialized.as("store-name")`. Stable names help identify stores and their corresponding changelog topics across deployments. Renaming a store can cause the application to create a new state store and require rebuilding/recomputing state under the new topology.

State stores can be queried via Interactive Queries if the application configures and routes requests across instances appropriately. However, a `KTable` in a topology and local store query APIs do not turn every instance into a global database; each instance owns only the state for its currently assigned tasks/partitions.

## 10. Repartitioning, State Stores, and Performance

A topology can involve multiple stages:

```mermaid
flowchart TD
    I[orders topic] --> S[select/grouping key]
    S --> R[Repartition topic if needed]
    R --> G[Group by key]
    G --> A[count / reduce / aggregate]
    A --> ST[(Local state store)]
    ST --> CH[(Changelog topic)]
    A --> O[Output KTable / toStream]
```

Several factors impact performance:

- **Partition count:** limits task and state-partition parallelism. Increasing partitions requires considering ordering, key distribution, and state overhead.
- **Repartition topics:** add network, serialization, and disk I/O. Avoid changing keys repeatedly without need.
- **Key skew:** a key with disproportionate traffic creates a hot partition and slows down its task relative to others.
- **State size:** large aggregates require more disk, cache, and restore time.
- **Changelog traffic:** each state update can emit a changelog record; high-frequency aggregations increase internal traffic.
- **Serdes:** heavy serializers/deserializers or large payloads raise CPU and latency.

When reviewing topologies, use `Topology.describe()` to inspect sources, processors, repartition topics, and sink nodes. Watch task/record processing metrics, commit latency, restore duration, RocksDB metrics, and consumer lag to find bottlenecks.

## 11. Null Keys, Null Values, and Invalid Data

Grouping and aggregation require a valid key to select state. Records with null keys cannot belong to a specific group; records with null values cannot be summed or aggregated like normal events either. Kafka Streams skips null keys or null values in the corresponding grouping/aggregation operations.

If null signifies a business operation such as deleting an entity, choose an appropriate model rather than expecting `count()` or a reducer to treat it like a normal record. In a KTable, a tombstone (key with null value) means deleting the key from the table. In a KStream, null values can appear as tombstones when reading a compacted topic, yet stream grouping/aggregation does not interpret them as decrementing a count or deleting an aggregate.

Validate and normalize keys before the grouping step:

```java
KStream<String, OrderEvent> validOrders = orders
        .filter((orderId, order) ->
                orderId != null && order != null && order.customerId() != null
        );
```

Invalid records can be routed to an error topic or dead-letter topic prior to aggregation, instead of silently leaving aggregated totals incomplete.

## 12. Event Time, Time Windows, and Continuous Aggregation

`count()`, `reduce()`, and `aggregate()` on `KGroupedStream` do not bound results by time; they maintain continuous totals per key. If you need order counts over 5-minute windows, combine grouping with windowing:

```java
KTable<Windowed<String>, Long> ordersPerFiveMinutes = orders
        .groupBy(
                (orderId, order) -> order.customerId(),
                Grouped.with(Serdes.String(), orderEventSerde)
        )
        .windowedBy(TimeWindows.ofSizeWithNoGrace(Duration.ofMinutes(5)))
        .count(
                Materialized.<String, Long, WindowStore<Bytes, byte[]>>as(
                        "orders-per-five-minutes"
                )
                .withKeySerde(Serdes.String())
                .withValueSerde(Serdes.Long())
        );
```

This is a 5-minute tumbling window example with no grace period; `WindowStore` is the state store type for windowed aggregations. If the system has late-arriving events, choose a suitable grace period and understand `TimestampExtractor`, stream time, and window store retention. The result is keyed by `Windowed<K>` rather than plain `K`.

When emitting updates in real time with late events, windowing can emit multiple updates for the same window. Output consumers must process updates by key/window rather than summing every update as if each record were a brand-new event.

## 13. Common Errors in Grouping and Aggregation

| Symptom | Common Cause | How to Check |
|---|---|---|
| Every group has only one record | Used `groupByKey()` when current key is unique per record/entity | Inspect actual topic keys and grouping goal |
| Incorrect totals per customer | Used `orderId` key instead of `customerId` | Check mapper in `groupBy()` and record keys after repartition |
| Serialization error on repartition | Missing or mismatched Serde for new key/value | Declare `Grouped.with(...)` and verify default Serdes |
| More internal repartition topics than expected | Changing keys multiple times or grouping after key-changing ops | Inspect `Topology.describe()` and minimize re-keying steps |
| One task lags far behind others | Hot key or partition skew | Measure record rate by key/partition; review partitioning |
| State lost or slow to restore | Large store/changelog, renamed store, or wrong retention config | Inspect changelog, restore metrics, and store name |
| Count exceeds unique entity count | Duplicate events or counting records instead of unique entities | Use event ID/deduplication or a KTable keyed by entity |
| Results subtracted/missing on tombstones | Confusing KStream and KTable semantics | Determine whether records are events or table changelogs |

## 14. Grouping and Aggregation Design Checklist

- Clarify the business question and select the right grouping key.
- Use `groupByKey()` when the existing key is already right; use `groupBy()` when deriving a new key from key/value.
- Understand when topologies need repartitioning and inspect internal topics with `Topology.describe()`.
- Declare key/value Serdes at the grouping step, especially when the new key type changes.
- Use `count()` to count records, `reduce()` for same-type value aggregation, and `aggregate()` for custom state types.
- Materialize state stores with stable names and Serdes when recoverable stateful aggregation is required.
- Remember results are `KTable` updates per key; `toStream()` emits table changes.
- Design deduplication if records may be replayed and counts must not double-count.
- Handle null keys/values before grouping; distinguish KTable tombstones from KStream events.
- Use explicit windowing when calculations are time-bounded.
- Monitor key skew, repartition traffic, state size, changelogs, and restore duration.

`groupByKey()` groups by the current key; `groupBy()` derives a new grouping key and typically requires repartitioning to place matching keys on the same partition. After grouping, `count()` counts records, `reduce()` combines values of the same type, and `aggregate()` builds arbitrary state. These operations return a `KTable` and rely on state stores/changelogs to persist and recover results over time.
