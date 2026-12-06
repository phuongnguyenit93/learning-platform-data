# Tombstones and key-based deletion semantics

In Apache Kafka, a record can carry a **key** and a **value**. For a topic with log compaction enabled, the combination of a **non-null key and a null value** has a special meaning: it is a *tombstone* (a deletion marker record). A tombstone signals that the current state of the corresponding key has been deleted. Kafka uses this marker when cleaning compacted logs; consumers can also use it to remove the key from their state tables or local data stores.

Tombstones commonly appear in topics storing the latest state per key, such as customer state, account state, or configuration. To understand this behavior accurately, distinguish three separate actions: the application emitting a deletion marker, the consumer applying the deletion to its own state, and Kafka cleaning older records from the log. These three actions are related but do not happen simultaneously.

## 1. A tombstone is a record with a key and a null value

A tombstone is a Kafka record with:

- **Non-null key:** identifies the entity or data entry to delete, such as `customer-42`.
- **Null value:** indicates deletion of that key in the context of a compacted topic.
- **Record metadata:** can still have timestamp, headers, partition, and offset just like any other record.

For example, the `customers.state` topic stores the latest customer state by `customerId`. A normal record might look like:

~~~text
topic:     customers.state
key:       customer-42
value:     {"name":"An","tier":"GOLD"}
partition: 1
offset:    105
~~~

When the customer is removed from current state, the producer sends a new record with the same key and a null value:

~~~text
topic:     customers.state
key:       customer-42
value:     null
partition: 1
offset:    132
~~~

The record at offset 132 is a tombstone. It does not contain a customer object with `deleted=true`; the null value itself serves as the deletion signal in a compacted topic. When a consumer reads the tombstone, it understands that key `customer-42` should be removed from its maintained state.

The key requirement is crucial. Kafka compaction matches records by key within each partition. If the key is null, the broker has no identifier to know which entry to delete. A record with a null key and a null value cannot substitute for a key-based tombstone.

## 2. Tombstone vs. empty value or the string `"null"`

Not every payload that looks empty is a tombstone. Kafka distinguishes a null value from a non-null value representing empty content:

| Sent value | Meaning at Kafka record level | Is it a tombstone? |
|---|---|---|
| null | No payload value | Yes, if key is non-null and topic uses compaction |
| Empty string (`""`) | Value of length 0 after serialization | No |
| Empty byte array (`byte[0]`) | Value exists but has 0 bytes | No |
| String `"null"` | Payload contains four characters `null` | No |
| JSON `{"deleted":true}` | Normal JSON payload with a `deleted` field | No |

For example, JSON `null` is encoded by the serializer into the character bytes `n`, `u`, `l`, `l`; that is still a non-null value with data. It differs from a `ProducerRecord` with a Java `null` value.

This distinction directly affects consumer logic. In a Java consumer, check `record.value() == null` to detect a tombstone. Do not use `isEmpty()` or compare strings with `"null"` as a replacement for this check.

## 3. How does log compaction use tombstones?

**Log compaction** is Kafka's log cleaning mechanism for retaining the latest state per key in each partition. It suits topics representing current state, where applications need the latest value of each entity rather than keeping every historical version of changes in the compacted log.

Suppose the `customers.state` topic receives the following records for the same key:

~~~text
offset  key           value
------  ------------  -------------------------------
100     customer-42   {"name":"An","tier":"SILVER"}
105     customer-42   {"name":"An","tier":"GOLD"}
132     customer-42   null
~~~

Before the cleaner runs, the log may contain all three records. When compaction processes eligible segments, Kafka recognizes the record at offset 132 as the latest state for key `customer-42`; older versions of the same key can be removed from the log. The tombstone is retained for a period of time so consumers have a chance to observe the deletion. After the tombstone retention period expires and log cleaning conditions are met, the tombstone itself can also be removed.

~~~mermaid
flowchart TD
    P["Producer sends key=customer-42<br/>value=null"] --> T["Compacted topic<br/>customers.state"]
    T --> L["Partition log<br/>offset 100: value SILVER<br/>offset 105: value GOLD<br/>offset 132: tombstone"]
    L --> C["Log cleaner runs compaction"]
    C --> R["Remove older versions<br/>per key"]
    R --> D["Retain tombstone for<br/>delete.retention.ms"]
    D --> X["Tombstone can be cleaned<br/>after retention period expires"]
    T --> U["Consumer reads tombstone"]
    U --> S["Delete customer-42 from<br/>state store / state table"]
~~~

Several points need to be understood clearly:

- **Compaction runs asynchronously.** Sending a tombstone does not make Kafka delete old records from disk immediately. The log cleaner processes segments according to broker schedules and conditions.
- **Compaction operates per partition.** Kafka does not merge the same key across different partitions. Producers and partitioners must route consistently so records of the same key go to the same partition.
- **Offsets are not renumbered.** After compaction, offset gaps can appear because older records have been removed. An offset remains a position in partition history, not a contiguous sequence number of remaining visible records.
- **Tombstones do not remain indefinitely.** Kafka retains the deletion marker for a configured period; afterward, the cleaner can remove the tombstone from the log.
- **Compaction is not a whole-topic delete.** A tombstone only marks data for the corresponding key as deleted in the compacted log.

## 4. Configuring a compacted topic

For a tombstone to carry key-deletion semantics in compaction, the topic must enable the `compact` policy in `cleanup.policy`.

Example meaningful configuration:

~~~properties
cleanup.policy=compact
delete.retention.ms=86400000
~~~

`cleanup.policy=compact` enables log compaction. `delete.retention.ms` determines how long Kafka retains tombstones before they become eligible for removal. The value `86,400,000` ms in the example equals one day; choose a duration based on the maximum time consumers need to catch up and observe deletions.

Some topics may combine both `compact` and `delete` in `cleanup.policy`. In that case, compaction still keeps the latest state per key while time- or size-based retention policies can remove old segments. Evaluate both mechanisms when designing state recovery capabilities.

`delete.retention.ms` is especially important for consumers maintaining local state. If a consumer already read an old value and then stops running longer than the tombstone retention period, that consumer may miss the deletion marker when it resumes. Stateful consumers must plan for timely catch-up, state rebuilding, or resynchronization when processing windows cannot be guaranteed.

## 5. Producer sending a tombstone in Java

With the Kafka Java Producer, send a tombstone by creating a `ProducerRecord` with a valid key and a Java `null` value. The following example uses `StringSerializer` for both key and value:

~~~java
import java.util.Properties;
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.serialization.StringSerializer;

public class CustomerStatePublisher {
    public static void main(String[] args) throws Exception {
        Properties properties = new Properties();
        properties.put(
            ProducerConfig.BOOTSTRAP_SERVERS_CONFIG,
            "localhost:9092"
        );
        properties.put(
            ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName()
        );
        properties.put(
            ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName()
        );

        try (KafkaProducer<String, String> producer =
                 new KafkaProducer<>(properties)) {
            ProducerRecord<String, String> tombstone =
                new ProducerRecord<>(
                    "customers.state",
                    "customer-42",
                    null
                );

            producer.send(tombstone).get();
        }
    }
}
~~~

In this example:

- `customers.state` is a topic configured with compaction.
- `customer-42` is the key of the entry to delete.
- `null` is a true null value, creating a tombstone.
- `send(...).get()` waits for the broker's acknowledgment so the example is easy to observe; real applications may use callbacks or asynchronous handling and must handle send errors.

If using a custom serializer, ensure it preserves null semantics rather than converting null into the string `"null"` or a custom marker payload. Consumers must also receive a null value from the deserializer to recognize the tombstone.

## 6. Consumer applying tombstones to state

Consumers reading a compacted topic typically maintain a state map by key. When receiving a record with a non-null value, the consumer inserts or updates the value. When receiving a tombstone, the consumer deletes the key from the map.

Example processing logic:

~~~java
import java.util.Map;
import org.apache.kafka.clients.consumer.ConsumerRecord;

static void applyRecord(
        ConsumerRecord<String, String> record,
        Map<String, String> stateStore) {
    String key = record.key();
    String value = record.value();

    if (key == null) {
        // Cannot identify entity by key.
        // Handle according to the application's own convention.
    } else if (value == null) {
        stateStore.remove(key);
    } else {
        stateStore.put(key, value);
    }
}
~~~

This snippet receives a polled record and a `Map` representing the application's state store. If the consumer persists state to a database, coordinate data updates and offset progress properly to avoid scenarios where an offset is committed before deleting the data, or the data is deleted and the record is reprocessed.

In Kafka Streams, a tombstone is represented by a null value for a key. For a `KTable`, a record with a null value is interpreted as deleting the key from the table. Transformations and joins on the table must account for the possibility of keys disappearing after receiving a tombstone.

Consumers should not assume each key appears only once. Before compaction completes, a consumer may read multiple versions of the same key before encountering the tombstone. State-building logic must apply records in offset order within each partition and handle repeated updates safely.

## 7. Tombstones are not business deletion events

Distinguish a tombstone from a business event such as `CustomerDeleted`.

~~~text
CustomerDeleted event:
key   = customer-42
value = {"eventType":"CustomerDeleted","reason":"requested"}

Tombstone:
key   = customer-42
value = null
~~~

`CustomerDeleted` is an event with a payload describing that a customer was deleted in business terms. It can carry the reason, timestamp, actor, and information needed for auditing. If stored in a non-compacted event history topic, this event remains part of history.

A tombstone is a deletion marker for a key in a compacted topic. It serves to maintain latest state and allows the cleaner to remove older versions of the key. After the tombstone retention period, the deletion marker itself can disappear from the log.

Therefore, if business history or audit evidence is needed, do not rely solely on tombstones in a compacted topic. You can emit a `CustomerDeleted` event to the business event topic while simultaneously emitting a tombstone to the compacted state topic so projection consumers know to remove the key.

## 8. Common design mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Sending value as the string `"null"` | Consumers receive a text payload; cleaner does not treat it as a tombstone | Send a true null value |
| Sending an empty value or JSON `null` | Record still has a payload and lacks tombstone semantics | Distinguish Kafka record-level null from JSON data |
| Sending a tombstone with a null key | Cannot identify which key to delete | Always provide a non-null key |
| Topic does not enable `cleanup.policy=compact` | Key-based compaction does not occur as expected | Check topic configuration |
| Same key routed to multiple partitions | Per-partition compaction does not remove versions in other partitions | Use stable key-based partitioning |
| Consumer misses the tombstone | Local state may retain deleted data | Catch up within tombstone retention or rebuild state |
| Using tombstones as the sole audit history | Deletion markers can be cleaned after retention expires | Store business events in an appropriate historical source |

When troubleshooting a key deletion issue, verify in order: the record's actual key, whether the value is truly null, whether compaction is enabled on the topic, which partition the record landed in, whether the consumer has read up to the tombstone offset, and whether tombstone retention is long enough for the consumer.

## 9. Check your understanding

1. What is the structure of a tombstone? — A record with a non-null key and a null value.
2. Is a value of the string `"null"` a tombstone? — No, that is a payload containing characters.
3. Does a tombstone delete data on disk as soon as the producer sends it? — No. The log cleaner performs compaction asynchronously.
4. Does compaction merge the same key across all partitions of a topic? — No. Compaction processes each partition independently.
5. Why is `delete.retention.ms` needed? — To keep the deletion marker long enough for consumers to receive and apply it.
6. Does a tombstone replace a `CustomerDeleted` event in business history? — No. Tombstones serve key-based state deletion in a compacted log; business events carry payloads and distinct historical meaning.

When using Kafka to store latest state by key, a tombstone is a critical signal enabling both the compacted log and consumers to maintain a shared understanding that an entry has been deleted. Ensure keys are routed consistently, null values are preserved through serializers, compaction is enabled on the topic, and consumers process deletion markers within the configured retention window.
