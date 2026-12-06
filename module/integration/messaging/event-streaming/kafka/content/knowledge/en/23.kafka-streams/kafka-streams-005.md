# filter, map, mapValues, flatMap, and selectKey

The Kafka Streams DSL provides operators to filter records, transform keys/values, and expand one record into multiple records. The five operators **filter**, **map**, **mapValues**, **flatMap**, and **selectKey** appear in almost every data processing topology.

The key to understanding them is knowing which part of the record each operator affects. filter decides whether to keep or drop a record; map can change both key and value; mapValues changes only the value; flatMap can produce zero, one, or many records; selectKey recomputes only the key. These differences impact partitioning, ordering, SerDes, and how Kafka Streams optimizes the topology.

## 1. Records in Kafka Streams

A record in a KStream can be viewed as a pair:

\[
(key,\ value)
\]

For example, the orders.raw topic contains:

| Key | Value |
|---|---|
| order-101 | 101\|customer-7\|PAID\|250000 |
| order-102 | 102\|customer-8\|NEW\|180000 |
| order-103 | 103\|customer-7\|PAID\|320000 |

KStream represents an immutable stream of records over time. Each DSL operator logically produces a new KStream; input records are not mutated in place.

~~~mermaid
flowchart LR
    A["orders.raw<br/>(key, value)"] --> B["filter"]
    B --> C["map"]
    C --> D["mapValues"]
    D --> E["flatMap"]
    E --> F["selectKey"]
    F --> G["orders.customer-events"]
~~~

The operators in this lesson are stateless transformations: they do not need to retain state across multiple records. They normally execute inside Kafka Streams processor tasks and can be composed into a topology.

The examples use Java 17 and several illustrative domain records:

~~~java
import java.util.List;

record OrderEvent(
    String orderId,
    String customerId,
    String status,
    long totalAmount,
    List<OrderItem> items
) {}

record OrderItem(String productId, int quantity) {}
record OrderSummary(String orderId, String customerId, long totalAmount) {}
record OrderView(String orderId, String status, long totalAmount) {}
record OrderLine(String orderId, String productId, int quantity) {}
~~~

SerDes for domain records must be supplied according to the application's schema/serializers; for example, JSON, Avro, or Protobuf.

Summary of callbacks and output characteristics for these operators:

| Operator | Callback Receives | Callback Returns | Output Key |
|---|---|---|---|
| filter | key, value | boolean | Keeps old key |
| map | key, value | one KeyValue | May change |
| mapValues | value or key + value | new value | Keeps old key |
| flatMap | key, value | Iterable<KeyValue> | May change |
| flatMapValues | value or key + value | Iterable<value> | Keeps old key |
| selectKey | key, value | new key | Changes key, keeps value |

The corresponding API callbacks are Predicate, KeyValueMapper, ValueMapper, and ValueMapperWithKey. Generic types allow transforming input K/V into output KR/VR.

## 2. filter: Keep Only Records Matching a Condition

filter takes a predicate over key and value. If the predicate returns true, the record is forwarded; if false, the record is dropped from that stream branch.

~~~java
KStream<String, OrderEvent> paidOrders =
    orders.filter((key, event) ->
        event != null && "PAID".equals(event.status())
    );
~~~

In this example, only orders with status PAID are forwarded. Both the key and value of the record are preserved.

### filterNot

filterNot is the inverse of filter: it keeps records when the predicate returns false.

~~~java
KStream<String, OrderEvent> nonPaidOrders =
    orders.filterNot((key, event) ->
        event != null && "PAID".equals(event.status())
    );
~~~

### When to Use filter?

- Drop events outside the processing scope.
- Keep only paid orders.
- Discard records failing data quality checks.
- Select a subset of events before routing to another processing branch.

filter does not change keys, values, partitions, or the relative order of kept records within the same partition. Nor does it automatically write dropped records to another topic. If you need to save invalid records, create a separate branch or use an appropriate error-handling mechanism.

### Watch Out for Null Values

A Kafka record can have a key and a null value, such as a tombstone. Predicates can receive null values, so check for null before accessing fields:

~~~java
KStream<String, OrderEvent> validOrders =
    orders.filter((key, event) ->
        key != null
            && event != null
            && event.orderId() != null
    );
~~~

If business logic needs to process tombstones, do not filter them out thoughtlessly. Determine whether a tombstone means deleting a key from state or should simply be ignored in the current event branch.

## 3. map: Transform Both Key and Value

map takes the current key and value and returns a new KeyValue. It lets you change both key and value, as well as their data types.

~~~java
KStream<String, OrderSummary> summaries =
    orders.map((oldKey, event) -> KeyValue.pair(
        event.orderId(),
        new OrderSummary(
            event.orderId(),
            event.customerId(),
            event.totalAmount()
        )
    ));
~~~

Here:

- The old key may be a different identifier.
- The new key is event.orderId().
- The new value is OrderSummary.
- The value type changed from OrderEvent to OrderSummary.

map is useful for normalizing keys, changing data schemas, combining fields, or projecting records into a new representation.

### Example Changing Both Key and Value

~~~java
KStream<String, String> normalized =
    rawOrders.map((oldKey, rawValue) -> {
        String[] fields = rawValue.split("\\|", -1);
        String orderId = fields[0].trim();
        String customerId = fields[1].trim();
        String status = fields[2].trim().toUpperCase(Locale.ROOT);

        String newValue = customerId + "|" + status;
        return KeyValue.pair(orderId, newValue);
    });
~~~

For an input with key source-row-9 and value 101|customer-7|paid|250000, the output has key 101 and value customer-7|PAID.

### map Can Affect Partitioning

The new key may differ from the old key. If the record subsequently enters key-dependent operations such as groupByKey, join, or aggregation, Kafka Streams may need to repartition to bring records with the same key to the right partition.

Do not use map merely to change values when the key must stay intact. In that case, mapValues expresses intent more clearly and allows Kafka Streams to preserve partitioning metadata.

## 4. mapValues: Transform Only the Value

mapValues changes the value while preserving the key. This is the right choice when business logic only needs to compute or convert the payload.

~~~java
KStream<String, OrderView> views =
    orders.mapValues(event ->
        new OrderView(
            event.orderId(),
            event.status(),
            event.totalAmount()
        )
    );
~~~

The key remains order-101; only the value is converted from OrderEvent to OrderView.

### Can mapValues Access the Key?

There is an overload accepting both key and value via ValueMapperWithKey:

~~~java
KStream<String, String> descriptions =
    orders.mapValues((key, event) ->
        "Order " + key + " has status " + event.status()
    );
~~~

This overload still preserves the key. It simply gives the mapper read access to the key when computing the new value.

### Why Is mapValues Usually More Efficient Than map?

Kafka Streams knows mapValues does not alter the key, so it can retain partitioning metadata and avoid an unnecessary repartition before subsequent key-based operations. That is why you should prefer mapValues whenever there is no need to change the key.

Note that this only means mapValues does not introduce a new repartition requirement itself. If an upstream map, flatMap, or selectKey already changed the key, mapValues does not clear the repartition requirement flagged by the earlier operator.

| Criterion | map | mapValues |
|---|---|---|
| Reads input key | Yes | Yes with ValueMapperWithKey overload |
| Changes key | Yes | No |
| Changes value | Yes | Yes |
| Changes value type | Yes | Yes |
| Preserves key/partitioning metadata | Not guaranteed | Yes |
| Use when | Recomputing key and/or value | Only recomputing value |

## 5. flatMap: One Record Produces Multiple Records

flatMap takes a record and returns an Iterable<KeyValue<KR, VR>>. From one input record, the mapper can emit:

- Zero records: drops the record from the branch.
- One record: similar to map.
- Multiple records: fans out one event into several events.

Example where an order contains multiple products; emit one record per product:

~~~java
KStream<String, OrderLine> orderLines =
    orders.flatMap((orderKey, event) -> {
        if (event == null || event.items() == null) {
            return List.of();
        }

        return event.items().stream()
            .map(item -> KeyValue.pair(
                event.orderId(),
                new OrderLine(
                    event.orderId(),
                    item.productId(),
                    item.quantity()
                )
            ))
            .toList();
    });
~~~

An order with three items emits three OrderLine records. If the item list is empty, the mapper returns an empty list and no records are emitted.

### How Does flatMap Differ from map?

| Input | map | flatMap |
|---|---|---|
| One record | One output KeyValue | Iterable containing 0, 1, or more KeyValues |
| Changes key | Yes | Yes |
| Fan-out | Not directly | Yes |
| Drops record via empty output | No | Yes |

flatMap is suitable for splitting a composite event into smaller events, expanding lists, breaking apart payloads, or emitting multiple event types from one input.

### Ordering During Fan-Out

Outputs produced by a single mapper invocation are forwarded in the order returned by the iterable within the same processor invocation. However, across multiple tasks/partitions or parallel downstream processing, there is no global ordering across partitions. If ordering for the same entity matters, keep keys stable and design partitioning accordingly.

## 6. flatMapValues: Expand Values While Keeping the Key

If you need to produce multiple values from one record while keeping the same key on every output, flatMapValues is simpler than flatMap.

~~~java
KStream<String, String> productIds =
    orders.flatMapValues(event ->
        event == null || event.items() == null
            ? List.of()
            : event.items().stream()
                .map(OrderItem::productId)
                .toList()
    );
~~~

An order with three products generates three records, all retaining the original order key.

| Operator | Changes Key? | Can Emit Multiple Records? |
|---|---:|---:|
| flatMap | Yes | Yes |
| flatMapValues | No | Yes |

flatMapValues is the right choice when the key is already correct and you only need to unpack a list of values. Because the key is preserved, Kafka Streams also preserves partitioning metadata for the input key.

## 7. selectKey: Recompute Key, Keep Value

selectKey receives the current key/value and returns a new key. The value stays unchanged:

~~~java
KStream<String, OrderEvent> ordersByCustomer =
    orders.selectKey((orderKey, event) ->
        event == null ? null : event.customerId()
    );
~~~

For example, a record initially has key order-101; after selectKey, the key becomes customer-7 while the value remains OrderEvent.

Common use cases:

- Switching from order ID to customer ID to process by customer.
- Changing the key to account ID before aggregating balances.
- Standardizing keys from a field inside the payload.
- Aligning records to the same logical key before joining/grouping.

### selectKey Does Not Immediately Repartition

selectKey updates the record's key inside the topology, but does not immediately write the entire stream to a repartition topic. If a key-dependent operation such as groupByKey follows, Kafka Streams can automatically insert an internal repartition node/topic when needed. If you want to explicitly control the redistribution point, you can call repartition():

map and flatMap can also change keys; if the topology proceeds to group/join/aggregate by the new key, inspect the topology description to verify a repartition node appears in the right place.

~~~java
KStream<String, OrderEvent> byCustomer =
    orders.selectKey((orderKey, event) -> event.customerId())
        .repartition(
            Repartitioned.with(
                Serdes.String(),
                orderEventSerde
            )
        );
~~~

Repartitioning creates an intermediate stream redistributed by the new key. This incurs serialization, internal topic write/read, and network costs. Use it only when downstream semantics require partitioning by the new key or when you want explicit topology control.

If you only call to() to write to another topic, the sink producer uses the new key and the target topic's partitioner to pick partitions as configured. That does not mean steps prior to to() were repartitioned by the new key.

## 8. Combining Operators in a Topology

Suppose the orders.raw topic has values in the format:

~~~text
orderId|customerId|status|amount
~~~

Example:

~~~text
key=source-1 value=101|customer-7|PAID|250000
key=source-2 value=102|customer-8|NEW|180000
key=source-3 value=103|customer-7|PAID|320000
~~~

The topology below performs:

1. filter: keep only valid PAID orders.
2. map: change key from source key to order ID and trim the value.
3. mapValues: normalize payload without changing order ID.
4. flatMap: emit two events per order.
5. selectKey: change key to customer ID.
6. to: write events to the output topic.

~~~java
import java.util.List;
import java.util.Locale;

import org.apache.kafka.common.serialization.Serdes;
import org.apache.kafka.streams.StreamsBuilder;
import org.apache.kafka.streams.kstream.Consumed;
import org.apache.kafka.streams.kstream.KStream;
import org.apache.kafka.streams.kstream.KeyValue;
import org.apache.kafka.streams.kstream.Produced;

public class OrderTopology {

    public static void build(StreamsBuilder builder) {
        KStream<String, String> raw =
            builder.stream(
                "orders.raw",
                Consumed.with(Serdes.String(), Serdes.String())
            );

        KStream<String, String> paidEvents = raw
            .filter((sourceKey, value) -> isValidPaidOrder(value))
            .map((sourceKey, value) -> {
                String[] fields = value.split("\\|", -1);
                String orderId = fields[0].trim();
                String customerId = fields[1].trim();
                String status = fields[2].trim();
                String amount = fields[3].trim();

                return KeyValue.pair(
                    orderId,
                    customerId + "|" + status + "|" + amount
                );
            })
            .mapValues((orderId, payload) -> {
                String[] fields = payload.split("\\|", -1);
                return fields[0] + "|"
                    + fields[1].toUpperCase(Locale.ROOT) + "|"
                    + fields[2];
            })
            .flatMap((orderId, payload) -> {
                String[] fields = payload.split("\\|", -1);
                String customerId = fields[0];
                String amount = fields[2];

                return List.of(
                    KeyValue.pair(
                        orderId,
                        "ORDER_PAID|" + customerId + "|" + orderId
                    ),
                    KeyValue.pair(
                        orderId,
                        "AMOUNT_PAID|" + customerId + "|" + amount
                    )
                );
            })
            .selectKey((orderId, event) ->
                event.split("\\|", -1)[1]
            );

        paidEvents.to(
            "orders.customer-events",
            Produced.with(Serdes.String(), Serdes.String())
        );
    }

    private static boolean isValidPaidOrder(String value) {
        if (value == null) {
            return false;
        }

        String[] fields = value.split("\\|", -1);
        return fields.length == 4
            && !fields[0].isBlank()
            && !fields[1].isBlank()
            && "PAID".equalsIgnoreCase(fields[2]);
    }
}
~~~

With inputs for order 101 and 103, the topology emits events keyed by customer-7. Order 102 is filtered out because its status is NEW. mapValues only uppercases the status while preserving the customer ID. The output values contain two event types: ORDER_PAID and AMOUNT_PAID.

This example uses String to focus on DSL semantics. In real applications, use schemas/POJOs and corresponding SerDes instead of string concatenation; validate inputs before parsing and define how malformed records are handled.

## 9. SerDes When Changing Data Types

SerDes (Serializer/Deserializer) govern how keys/values convert between Java objects and Kafka byte arrays. Source streams declare input SerDes; sinks or stateful operators may require SerDes for the new types.

| Operator | Effect on Data Types | What to Check |
|---|---|---|
| filter | Does not change key/value types | SerDes stay the same |
| map | May change key and value types | SerDes for new key/value at sink or repartition |
| mapValues | May change value type | New value SerDe at sink/state store |
| flatMap | May change key/value types | SerDes for new output |
| selectKey | May change key type | New key SerDe when repartitioning or writing to topic |

For example, when a key changes from String to Long, downstream steps need a Long SerDe. If Produced.with(Serdes.String(), ...) is configured while the actual key is Long, serialization fails.

Kafka Streams may need to serialize data when writing to repartition topics or state stores. Thus, SerDe errors can occur mid-topology, not just at sources/sinks.

## 10. Keys, Partitions, and Ordering After selectKey/map

Kafka guarantees order within a single partition. Records with the same key are usually routed by the default partitioner to the same partition of a topic. However, after changing a key inside a topology, records continue processing in their source partitions until a repartition or sink step occurs.

Example:

~~~text
Source topic:
partition 0: order-101 -> customer-7
partition 1: order-103 -> customer-7
~~~

After selectKey(customerId), both records have key customer-7, yet they may still be running on two separate source tasks/partitions. If you subsequently aggregate by customer, Kafka Streams must repartition to move records for the same customer onto the same partition of a repartition topic.

Do not assume selectKey automatically guarantees global ordering per customer. If ordering by entity is needed:

- Use the same stable key for every event of that entity.
- Repartition before stateful operations on the new key.
- Avoid external asynchronous processing that reorders completion.
- Assess impacts when changing partition counts or partitioners.

## 11. Nulls and Tombstones Across Operators

In Kafka, records with a null value are commonly used as tombstones. A KStream can receive such records; mappers must handle them deliberately.

| Operator | Note on Null Values |
|---|---|
| filter | Predicate can receive null; check null before reading fields |
| map | Mapper receives null; decide whether to skip, transform, or emit an appropriate record |
| mapValues | Mapper receives null; returning null still produces a record with a null value |
| flatMap | Mapper receives null; can return an empty iterable to drop the record |
| selectKey | Mapper receives null; can return a null key, though null keys are unsuitable for key-partitioned operations |

An output record with a null value can still carry tombstone semantics at a sink. Do not accidentally turn parse failures into null values if downstream treats that as deleting a key.

If a topology uses a KTable, tombstones carry delete semantics for table state. In a KStream, a null record is simply an event in the stream; how downstream interprets it depends on operators and conversions to a KTable/changelog.

## 12. Stateless Mappers and Error Handling

Mappers should be deterministic and free of side effects:

- Do not call payment APIs or send emails directly inside mapValues.
- Do not write to external databases inside flatMap.
- Do not produce results depending on mutable state shared across tasks.
- Do not assume a mapper executes strictly once; tasks can recover and reprocess records.

If external service calls are required, consider separating them into a dedicated consumer/service with explicit retries, idempotency, and error observability.

Parse errors or exceptions inside a mapper can fail the stream task depending on exception handlers and app configuration. Define a clear strategy:

- Validate schemas/fields before transforming.
- Route invalid records to a quarantine/DLQ branch if the topology design supports it.
- Log topic, partition, offset, and correlation ID; avoid logging sensitive payloads.
- Configure production exception handlers matching error severity.

Do not use filter to silently discard malformed data if auditing or later remediation is required.

## 13. Testing Topologies

Kafka Streams provides TopologyTestDriver to test the DSL without running a real broker. Tests can create input topics, pipe records, and read output topics in memory.

Example test skeleton:

~~~java
import java.util.List;
import java.util.Properties;

import org.apache.kafka.common.serialization.Serdes;
import org.apache.kafka.streams.KeyValue;
import org.apache.kafka.streams.StreamsConfig;
import org.apache.kafka.streams.TopologyTestDriver;
import org.apache.kafka.streams.TestInputTopic;
import org.apache.kafka.streams.TestOutputTopic;
import org.apache.kafka.streams.StreamsBuilder;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderTopologyTest {

    @Test
    void filtersAndExpandsPaidOrders() {
        StreamsBuilder builder = new StreamsBuilder();
        OrderTopology.build(builder);

        Properties props = new Properties();
        props.put(StreamsConfig.APPLICATION_ID_CONFIG, "orders-test");
        props.put(StreamsConfig.BOOTSTRAP_SERVERS_CONFIG, "dummy:9092");

        try (TopologyTestDriver driver =
                new TopologyTestDriver(builder.build(), props)) {

            TestInputTopic<String, String> input =
                driver.createInputTopic(
                    "orders.raw",
                    Serdes.String().serializer(),
                    Serdes.String().serializer()
                );

            TestOutputTopic<String, String> output =
                driver.createOutputTopic(
                    "orders.customer-events",
                    Serdes.String().deserializer(),
                    Serdes.String().deserializer()
                );

            input.pipeInput(
                "source-1",
                "101|customer-7|PAID|250000"
            );
            input.pipeInput(
                "source-2",
                "102|customer-8|NEW|180000"
            );

            List<KeyValue<String, String>> records =
                output.readKeyValuesToList();

            // Expect two outputs for order 101; order 102 is filtered out.
            assertEquals(2, records.size());
        }
    }
}
~~~

This example requires kafka-streams-test-utils matching the kafka-streams version and JUnit 5. The imports above illustrate the classes used; in real projects, build the topology under test and add assertions for specific keys/values. Sources and sinks in the topology must declare explicit SerDes as in the combined-operators example.

Test cases should cover:

1. Valid PAID records are kept.
2. NEW records are filtered out.
3. map changes the key to the correct order ID.
4. mapValues keeps the key while normalizing the value.
5. flatMap produces the right number of outputs.
6. selectKey switches the key to customer ID.
7. Null input values do not throw NullPointerException.
8. Output SerDes match the key/value types after transformation.
9. Repartitioning before groupByKey routes identical keys to the same partition.

## 14. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Unexpected output key | Used mapValues when key change was needed | Use map or selectKey |
| Mapper fails to compile | Returned value instead of KeyValue in map/flatMap | Check generic types and return type |
| Received one output when multiple needed | Used map instead of flatMap | Use flatMap or flatMapValues |
| Records for same entity aggregated wrongly | New key not repartitioned before key-based operation | Use groupBy/groupByKey properly or repartition() |
| SerializationException | SerDe does not match key/value type after operator | Configure new SerDe at source, repartition, or sink |
| NullPointerException | Mapper accessed fields when value was null | Check for null before processing |
| Tombstone semantics lost | Filter or mapper dropped null records unintentionally | Design delete semantics explicitly |
| Topology slow after map/flatMap | Heavy parsing in mapper or excessive fan-out | Optimize transformations, cap fan-out, monitor throughput |

## 15. Self-Check Exercises

1. How does filter differ from map in its output?
2. Why can mapValues help avoid unnecessary repartitioning?
3. When should you choose map instead of selectKey?
4. How many outputs can flatMap emit for one input?
5. How does flatMapValues differ from flatMap in preserving keys?
6. Does selectKey immediately write records to a repartition topic?
7. Why might changing a key before groupByKey require repartitioning?
8. If mapValues returns null, what semantics might downstream receive?
9. Why should you avoid calling external APIs with side effects inside mappers?
10. What test cases are needed for tombstones and SerDes?

## Conclusion

The five DSL operators have distinct responsibilities: filter selects records; map transforms both key/value; mapValues transforms only the value and preserves the key; flatMap expands one record into multiple key/value pairs; selectKey recomputes the key and keeps the value. flatMapValues is a complementary option when expanding multiple values while preserving the original key.

When combining them, track data types and SerDes after each transformation, handle nulls/tombstones intentionally, and remember that changing a key does not mean repartitioning has happened yet. If downstream groups, joins, or aggregates by the new key, ensure proper repartitioning. Mappers should be deterministic, side-effect-free, and tested with valid records, malformed data, and tombstones.
