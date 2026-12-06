# Distinguishing null key, null value, and empty messages

In Apache Kafka, a record can have a null key, a null value, or both fields set to null. A record can also contain an empty value, such as an empty string or a byte array of length 0. These cases look similar when looking only at application logs, but Kafka handles them differently, especially when a topic has log compaction enabled.

Distinguishing these cases accurately helps prevent accidental data deletion, mispartitioning of event streams, and missed records when consumers rebuild state. The most important rule is: **a null key is not a tombstone; a null value only carries tombstone semantics when paired with a non-null key on a compacted topic; an empty value is still a real payload.**

## 1. Record structure and the meaning of null

A Kafka record contains metadata and data, among which the fields applications typically care about are:

- **Topic:** the stream to which the producer writes the record.
- **Partition:** the partition containing the record.
- **Offset:** the position of the record within the partition.
- **Key:** data that identifies or partitions the record; can be null.
- **Value:** the record's payload; can be null.
- **Timestamp and headers:** time and supplementary metadata.

At the data layer, key and value are represented as bytes. Each field can be null or a sequence of bytes. A byte sequence of length 0 is still different from null: null means there is no byte value, whereas an empty array is a valid byte value containing zero bytes.

| Case | Key | Value | Record exists in Kafka? | Common meaning |
|---|---|---|---|---|
| Null key | null | Has data | Yes | Record without an identifying key |
| Null value | Has key | null | Yes | Can be a tombstone on a compacted topic |
| Both key and value are null | null | null | Yes | Record with no key and no payload; not a tombstone |
| Empty value | May be null or have key | Byte array of length 0 | Yes | Payload exists but is empty |
| No record sent | Not applicable | Not applicable | No | No record, new offset, or event for consumer to read |

Two expressions that are often conflated must be distinguished:

- **Record with null value:** the producer still sends a record; the record can have a partition, offset, timestamp, and headers.
- **No record:** the producer sends nothing to Kafka; the consumer receives no corresponding record.

Calling send for a record with a null value is not equivalent to skipping the send call.

## 2. Null key: record without an identifying key

A null key means the record's key field contains no data. The record can still have a normal value, timestamp, and headers.

For example, a service emitting heartbeats or independent metrics:

~~~java
ProducerRecord<String, String> record =
    new ProducerRecord<>("system-events", (String) null, "heartbeat");

producer.send(record);
~~~

The record above is still written to the `system-events` topic. It simply carries no key.

### How does a null key affect partitioning?

With the default partitioner of modern Kafka producers, keyless records are typically directed to a sticky partition to batch records and improve send efficiency. Once the batch completes or the partitioner switches to another batch, subsequent keyless records may go to a different partition. If the producer specifies an explicit partition or uses a custom partitioner, partitioning rules depend on that configuration.

Therefore, a null key provides no guarantee that events related to the same entity will always land in the same partition. If business logic requires ordering per customer, order, or account, send a stable key such as `customerId`, `orderId`, or `accountId`.

When the key is non-null, the default partitioner typically uses the serialized key bytes to select a partition. With the same key, same serialization, and unchanged partition count, records usually land in the same partition. Ordering is guaranteed by Kafka within that partition.

### Null key in a compacted topic

Log compaction relies on the key to identify which records belong to the same entity. Records with a null key do not participate in key-based deduplication and latest-record retention. Therefore, do not emit keyless records into a compacted topic if you expect them to be compacted per entity.

If a topic only enables `compact`, null-key records may not be removed by key-based compaction. If you need to bound storage for such records, consider an appropriate retention policy, such as combining `compact` and `delete` when the topic design allows.

## 3. Null value: payload does not exist

A null value means the serialized value is null—that is, the Kafka record has no payload byte sequence. The record still exists and can still carry a key, timestamp, headers, partition, and offset.

Example:

~~~java
ProducerRecord<String, String> record =
    new ProducerRecord<>("customer-state", "customer-42", null);

producer.send(record);
~~~

The record above has key `customer-42` and a null value. Its meaning depends on the topic configuration.

### Null value on a regular topic

If a topic only uses the `delete` cleanup policy, a null value does not automatically delete an older record or a database row. It is simply a record with a null payload. Consumers can read the record and must decide how to handle it per the application's data contract.

Kafka does not infer on its own that null means deleting a customer, canceling an order, or clearing a field.

### Null value on a compacted topic: tombstone

If a topic has log compaction enabled, a record with a non-null key and a null value is called a **tombstone**. A tombstone marks that the state of the corresponding key has been deleted.

For example, the `customer-state` topic stores the latest state of each customer:

| Offset | Key | Value | Interpretation |
|---:|---|---|---|
| 10 | customer-42 | ACTIVE | Customer is active |
| 18 | customer-42 | SUSPENDED | Latest state changes to suspended |
| 27 | customer-42 | null | Tombstone: deletes this key's state |

When the log cleaner runs, Kafka can remove older records for `customer-42` and retain the tombstone for a configured period. After the tombstone retention period expires, a subsequent compaction pass can remove the tombstone itself. As a result, older values for the key are cleaned from the compacted log.

Several points to remember:

- A tombstone must have a non-null key to identify the state to delete.
- The topic must have `compact` enabled in its cleanup policy for a tombstone to carry key-deletion semantics.
- Compaction runs in the background; sending a tombstone does not delete older records from disk immediately.
- Tombstones are kept for the duration configured by `delete.retention.ms` before becoming eligible for removal.
- Consumers rebuilding a state store must account for tombstone retention time. A consumer that lags too far behind or starts reading after the tombstone has been cleaned may miss the deletion marker.

A topic can use `cleanup.policy=compact` or combine `compact,delete`. When combining both policies, records are also subject to time- or size-based retention alongside compaction.

### Tombstones are not full domain events

A tombstone is suitable for representing deletion of current state per key in a compacted topic. If the system needs to retain business history such as who deleted the customer, why it was deleted, when it happened, or legal audit requirements, emit a domain event with an explicit payload, such as `CustomerDeleted`. A tombstone can be emitted alongside it to update the compacted state topic.

## 4. Empty value: payload exists but contains no content

An empty value is a byte sequence of length 0. This is non-null data. Kafka stores a record with an empty value as a valid payload.

Example with `StringSerializer`:

~~~java
ProducerRecord<String, String> record =
    new ProducerRecord<>("customer-state", "customer-42", "");

producer.send(record);
~~~

An empty string serializes to a byte array of length 0. The record still has a non-null value, so it is **not a tombstone**.

Several representations to distinguish:

| Application-level value | Serialized bytes (example) | Is Kafka value null? |
|---|---|---|
| Java `null` with `StringSerializer` | null | Yes |
| Empty string `""` with `StringSerializer` | Byte array of length 0 | No |
| Empty JSON string | Two bytes representing quotation marks | No |
| JSON literal `null` | Bytes representing the letters `null` | No |
| Empty JSON object `{}` | Bytes representing opening and closing braces | No |

The serializer determines how an application object is converted into bytes. Kafka only sees the serialization output. For example, the literal string `"null"` or JSON literal `null` is an ordinary byte payload; it is not a Kafka null value.

With byte arrays, you can inspect this explicitly:

~~~java
byte[] emptyPayload = new byte[0];

ProducerRecord<String, byte[]> record =
    new ProducerRecord<>("raw-events", "event-42", emptyPayload);

producer.send(record);
~~~

If a consumer receives a value that is a non-null byte array with length 0, it has received a record with an empty payload.

## 5. Comparing the three cases in Java and Spring Kafka

With a producer using `StringSerializer`, you can create all three types of records as follows:

~~~java
@Service
public class KafkaRecordPublisher {
    private final KafkaTemplate<String, String> kafkaTemplate;

    public KafkaRecordPublisher(
            KafkaTemplate<String, String> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public void publishWithoutKey(String event) {
        // Record exists, but key is null.
        kafkaTemplate.send("system-events", null, event);
    }

    public void publishTombstone(String customerId) {
        // Only acts as a tombstone if the topic has log compaction enabled.
        kafkaTemplate.send("customer-state", customerId, null);
    }

    public void publishEmptyValue(String customerId) {
        // Value is an empty string, not a tombstone.
        kafkaTemplate.send("customer-state", customerId, "");
    }
}
~~~

All three calls send a record. They differ in key and value:

- `publishWithoutKey` sends a null key and a non-empty value.
- `publishTombstone` sends a non-null key and a null value.
- `publishEmptyValue` sends a non-null key and an empty value.

If `kafkaTemplate.send` is not called, no record is sent. Do not use a nullable business variable without clearly defining its meaning: skip the event, emit a tombstone, or emit a record with an empty payload.

## 6. Consumers must check for null before checking content

When reading with `ConsumerRecord`, the application can check key and value separately:

~~~java
@Component
public class CustomerStateListener {
    @KafkaListener(
        topics = "customer-state",
        groupId = "customer-projection"
    )
    public void consume(ConsumerRecord<String, String> record) {
        String key = record.key();
        String value = record.value();

        if (value == null) {
            if (key != null) {
                // Tombstone on a compacted topic:
                // delete the corresponding customer state.
                deleteCustomerState(key);
            } else {
                // Record has neither key nor value.
                // Handle according to the application's data contract.
            }
            return;
        }

        if (value.isEmpty()) {
            // Empty payload: record still has a value.
            handleEmptyPayload(key);
            return;
        }

        // Payload has content.
        updateCustomerState(key, value);
    }

    private void deleteCustomerState(String customerId) {
        // Remove state from read model or state store.
    }

    private void handleEmptyPayload(String key) {
        // Handle empty payload per business convention.
    }

    private void updateCustomerState(String key, String value) {
        // Update current state.
    }
}
~~~

This snippet illustrates the branching logic, not a business policy applicable to every topic. Before treating a null value as a delete request, the consumer must know whether the topic has a tombstone contract. If the topic does not use compaction or the application defines null differently, handle it per the corresponding contract.

Several notes when writing a consumer:

1. Check for null value before calling `isEmpty()`, `length`, or deserializing the payload.
2. When tombstones are permitted, check the key to identify the entity to delete.
3. Do not automatically convert null into an empty string in a mapping layer, as doing so destroys the ability to detect tombstones.
4. When deserializing JSON or Avro, distinguish a Kafka null from a valid payload encoding a null value in that data format.
5. When using Spring Kafka with a simple payload parameter, consider accepting `ConsumerRecord` when you need to inspect key, value, offset, and headers together.

## 7. Common design mistakes

### Confusing a null key with a tombstone

A record with a null key and a non-null value does not delete the state of any key. It is just a keyless record. A tombstone requires a non-null key together with a null value on a compacted topic.

### Using an empty string to delete data

An empty string is a real payload. Log compaction does not treat it as a deletion marker. If you need to delete state by key, send a null value per the tombstone contract.

### Assuming a null value always deletes old records

On a topic using only the `delete` cleanup policy, a null value does not trigger key-based deletion. Tombstone semantics belong to log compaction.

### Merging null and empty during deserialization

A mapping layer might turn null into an empty string, or a serializer might encode a null value into bytes. When that happens, the consumer loses the information needed to distinguish a tombstone from a valid payload. Standardize serializers, schemas, and data contracts between producer and consumer.

### Assuming tombstones are deleted immediately

A tombstone is written like any other record and is processed across background compaction passes. If a consumer maintains a state copy, it must apply the tombstone upon reading it. When rebuilding state from scratch, design tombstone retention and bootstrap procedures appropriately.

### Using a null key for data requiring entity-level ordering

Keyless records have no stable entity-based partitioning mechanism. If ordering by `customerId` or `orderId` is needed, use a stable key and keep an appropriate partitioner configuration.

## 8. Design conventions to apply

Before implementing producers and consumers, agree on a clear contract for each topic:

| Question | Convention to define |
|---|---|
| Is the key required? | Choose a stable business key if ordering or compaction is needed |
| Is a null key allowed? | Specify which record types are allowed without a key |
| What does a null value mean? | Explicitly specify whether tombstones are used |
| Does the topic use compaction? | Define `cleanup.policy` and tombstone retention time |
| Is an empty value valid? | Define whether it is an empty payload or invalid data |
| How does the consumer handle tombstones? | Delete state by key and ensure the operation is safe to repeat |
| Which serializer/schema is used? | Ensure null, empty, and format-level null values are not conflated |

For topics storing latest state per entity, a common convention is:

- Key always holds the entity ID.
- Non-null value holds the latest state.
- Null value is a tombstone to delete state by key.
- Empty value is used only if the application explicitly defines empty payloads as valid.
- Consumers process tombstones idempotently so redelivery does not cause inconsistencies.

For topics storing domain events, it is usually better to use events with clear schemas and names, such as `CustomerCreated`, `CustomerUpdated`, or `CustomerDeleted`. A deletion event with a payload preserves the reason, timestamp, and actor if needed by business logic. Do not use tombstones as a substitute for all deletion events in event history.

## 9. Conclusion

Null key, null value, and empty value are three distinct data states. A null key indicates the record has no key for entity identification or partitioning. A null value indicates the record has no payload; when paired with a non-null key on a compacted topic, it can act as a tombstone marking state deletion. An empty value is still a real payload and does not trigger key-based deletion.

When designing a Kafka topic, clearly define the key, serializer, cleanup policy, and contract between producer and consumer. Properly distinguishing these three cases preserves entity-level ordering, ensures accurate log compaction, and prevents accidentally turning an empty payload into an unintended deletion.
