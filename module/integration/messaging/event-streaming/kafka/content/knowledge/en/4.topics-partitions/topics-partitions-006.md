# Custom Partitioning and Consistency Across Producers

Kafka stores each record in a specific partition of a topic. The producer determines the destination partition based on an explicitly specified partition, a partitioner, and metadata about the current partition count. When multiple producers write to the same topic, they must follow the same routing rules if records sharing a key must always land in the same partition.

Consistent partitioning enables Kafka to preserve ordering by a business key, such as `orderId`, `accountId`, or `tenantId`. If each producer computes partitions differently, records for the same entity can scatter across multiple partitions; consumers then cannot rely on single-partition order to process the sequence of changes correctly.

This article explains how Kafka chooses partitions, when a custom partitioner is needed, how to implement a Java partitioner, and which conditions must stay aligned across producers. The final sections clarify ordering limits, the impact of increasing partitions, and how to verify routing consistency.

## 1. How Does a Producer Choose a Partition?

When sending a record, a producer can provide:

- Topic: where the record is stored.
- Key: the identifier or routing key of the record.
- Value: the record content.
- Optional partition: a specific partition the application wants to write to.

If the record specifies a partition, the producer sends it to that partition. Otherwise, the producer uses a partitioner to pick a partition based on the key, value, topic metadata, and relevant configuration.

General flow:

```mermaid
flowchart TD
    A["Producer creates record"] --> B{"Partition specified?"}
    B -->|Yes| C["Use specified partition"]
    B -->|No| D{"Key present?"}
    D -->|Yes| E["Partitioner computes partition from key and metadata"]
    D -->|No| F["Partitioner picks partition per keyless policy"]
    C --> G["Send record to broker owning the partition"]
    E --> G
    F --> G
    G --> H["Record appended to end of partition log"]
```

With a Java producer using the default partitioner, the key is serialized into bytes and hashed to choose a partition. Records with identical key bytes and the same partition count typically land in the same partition. When the key is `null`, the producer may use batch-oriented distribution (sticky partitioning) to leverage batching; do not assume keyless records are distributed round-robin per record.

Crucially, **the partitioner runs on the producer side**. The broker receives the partition ID in the write request and stores the record in that partition; the broker does not re-run partitioner logic to validate the key. Therefore, two producers can send the same key to two different partitions if they use different algorithms, serializers, configurations, or metadata.

## 2. Choosing Keys by the Scope Requiring Order

Before writing a partitioner, determine which entity needs an independent order. The key should represent the business scope requiring sequential processing.

| Requirement | Suggested Key | Meaning |
|---|---|---|
| Changes to the same order must stay ordered | `orderId` | Every event of an order goes to the same partition |
| Transactions of an account must stay ordered | `accountId` | Every event of the account goes to the same partition |
| All events for a subscriber tenant must share a stream | `tenantId` | Same tenant is processed sequentially |
| Events from an IoT device must stay ordered | `deviceId` | Each device has one event sequence |
| Clickstream analytics, no per-user order needed | Key suited for load balancing | Evaluate distribution and parallel processing capacity |

For example, if an order emits events:

```text
OrderCreated
PaymentAuthorized
OrderPacked
OrderShipped
```

using `orderId` as the key places that order's events in the same partition. Consumers in the same group read the partition in log order, allowing them to observe the sequence in the order the broker wrote it.

If `tenantId` is used as the key, all orders for the same tenant also enter one partition. This can be helpful when tenant-wide ordering is needed, yet high-volume tenants can create hot partitions. Choose the narrowest key that still satisfies ordering requirements.

A good key typically has these characteristics:

- Stable throughout the entity's lifecycle.
- Generated under a uniform normalization rule.
- Distributed evenly enough to avoid a few partitions carrying most traffic.
- Reflects the exact scope needing ordering.
- Free of sensitive data whenever unnecessary.

Do not use the current timestamp as a key if the goal is per-entity ordering. Timestamps change between events, so events would scatter across different partitions.

## 3. When Should You Use the Default Partitioner?

For most applications, Kafka's default key-based partitioning is sufficient. If all producers use the same Kafka client and serializer, simply passing the same key routes corresponding records consistently.

Example in Java:

```java
ProducerRecord<String, String> record =
    new ProducerRecord<>(
        "orders",
        "order-123",
        "{\"eventType\":\"OrderConfirmed\"}"
    );

producer.send(record);
```

In this example, `order-123` is the key. The default producer serializes the key to bytes, applies the client's partitioning algorithm, and picks a partition from the topic's partition count.

Prefer the default partitioner when:

- You only need records with the same key to land in the same partition.
- Producers use the same Kafka client or have verified algorithm compatibility.
- There are no special routing rules by tenant, region, data type, or business shard.
- There is no need to preserve a custom hashing algorithm for compatibility with another system.

Do not write a custom partitioner just to tweak minor configuration behavior if the default partitioner already meets requirements. Custom routing code becomes part of the data contract; changing it can scatter events of the same entity across multiple partitions.

## 4. What Problems Does a Custom Partitioner Solve?

A custom partitioner is useful when routing must reflect business rules or remain compatible across multiple producer platforms.

Common scenarios:

- Using a shared, explicitly defined hash algorithm so Java, Python, and other clients route the same key identically.
- Routing by tenant or geographic region under controlled rules.
- Mapping keys into a predefined subset of partitions.
- Isolating a special record type onto dedicated partitions, if topic design permits.
- Maintaining compatibility with a legacy system that has a published partitioning algorithm.

A custom partitioner must avoid non-deterministic choices such as random partition selection, relying on current wall-clock time, process-local sequence counters, or in-memory state held only by one producer. If two producers do not share identical state, the same key can be routed differently.

### 4.1. Example: Using CRC32 for Consistent Key Routing

Suppose the `tenant-events` topic has both Java and Python producers. The requirement is that all events for the same `tenantId` go to the same partition. Producers agree on a contract:

1. The key is the normalized `tenantId`.
2. The key is UTF-8 encoded.
3. CRC32 is computed over those exact bytes.
4. The partition is selected as the remainder of CRC32 divided by the current partition count.

Here CRC32 is used solely as a deterministic routing hash, not for security integrity or data authentication.

### 4.2. Implementing a Partitioner in Java

The Kafka Java client provides the `org.apache.kafka.clients.producer.Partitioner` interface. The following example computes CRC32 over serialized key bytes:

```java
package example.kafka;

import java.util.Map;
import java.util.zip.CRC32;

import org.apache.kafka.clients.producer.Partitioner;
import org.apache.kafka.common.Cluster;

public class TenantCrc32Partitioner implements Partitioner {

    @Override
    public void configure(Map<String, ?> configs) {
        // No custom configuration needed in this example.
    }

    @Override
    public int partition(
            String topic,
            Object key,
            byte[] keyBytes,
            Object value,
            byte[] valueBytes,
            Cluster cluster) {

        if (keyBytes == null || keyBytes.length == 0) {
            throw new IllegalArgumentException(
                "tenant-events requires a non-empty tenantId key"
            );
        }

        Integer partitionCount = cluster.partitionCountForTopic(topic);
        if (partitionCount == null || partitionCount <= 0) {
            throw new IllegalStateException(
                "No partition metadata available for topic: " + topic
            );
        }

        CRC32 crc32 = new CRC32();
        crc32.update(keyBytes);

        return (int) (crc32.getValue() % partitionCount);
    }

    @Override
    public void close() {
        // No resources to close.
    }
}
```

Key points in this example:

- The algorithm operates on `keyBytes`, i.e., post-serialization data. This is essential so producers in other languages can implement the exact same contract.
- Producers must use the same key encoding rule. With `StringSerializer`, standardize on UTF-8 and string normalization rules.
- If the key is empty or null, the example actively rejects the send. For topics that must support keyless records, design a dedicated policy and implement it identically across every producer.
- Partition count is read from topic metadata. The partitioner must never hardcode a fixed partition count.
- CRC32 collisions can occur; that only puts two distinct keys into the same partition and does not break consistency for the same key.

Register the partitioner when configuring the producer:

```java
Properties props = new Properties();

props.put(
    ProducerConfig.BOOTSTRAP_SERVERS_CONFIG,
    "localhost:9092"
);
props.put(
    ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
    StringSerializer.class.getName()
);
props.put(
    ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
    StringSerializer.class.getName()
);
props.put(
    ProducerConfig.PARTITIONER_CLASS_CONFIG,
    TenantCrc32Partitioner.class.getName()
);

KafkaProducer<String, String> producer =
    new KafkaProducer<>(props);
```

Send an event using the tenant ID as key:

```java
String tenantId = "tenant-42";
String eventJson = """
    {
      "eventId": "evt-1001",
      "eventType": "TenantOrderCreated",
      "orderId": "order-123"
    }
    """;

ProducerRecord<String, String> record =
    new ProducerRecord<>("tenant-events", tenantId, eventJson);

producer.send(record);
```

With this design, events keyed by `tenant-42` sent by producers adhering to the same contract will pick the same partition as long as partition count and metadata stay consistent.

### 4.3. Why Serialized Key Bytes Must Match

Two strings may look similar yet produce different bytes if normalization or encoding differs. For example:

- `Tenant-42` and `tenant-42` differ in letter case.
- `tenant-42` and `tenant-42 ` differ due to a trailing space.
- One client uses UTF-8 while another uses a different encoding.
- One client serializes the key as quoted JSON while another sends a raw string.
- One client uses composite key `tenantId|orderId` while another uses only `tenantId`.

Because the partitioner hashes bytes, any of these mismatches can select different partitions. Define a key normalization function inside the producer contract, for example:

```text
tenantId = trim(input).toLowerCase(Locale.ROOT)
keyBytes = UTF8(tenantId)
partition = CRC32(keyBytes) % partitionCount
```

Normalization rules must match real identifier semantics. Do not blindly lowercase identifiers if the system treats uppercase and lowercase IDs as distinct. For binary IDs or UUIDs, standardize byte representation, byte order, and serialization format.

## 5. Conditions for Multiple Producers to Pick the Same Partition

Using the same partitioner algorithm alone is not enough. Producers must align across every factor affecting the result.

| Factor | How It Must Be Aligned | Risk When Divergent |
|---|---|---|
| Topic | Send to the same logical topic on the same cluster | Each topic has separate partition counts and data |
| Key | Same identifier value, same normalization rules | The same entity may be treated as distinct keys |
| Key serializer | Same byte representation, encoding, and schema | Different hashes even when keys look identical |
| Partitioner | Same algorithm, version, and configuration | One key may land in different partitions |
| Partition count | Observe the same current topic metadata | Same hash but different modulo divisor |
| Partition override | No ad-hoc overrides; if used, follow the same rule | Producer may bypass the custom partitioner |
| Topic routing | Same rule for choosing the topic | Events for one entity split across topics |

Across programming languages, do not assume different Kafka clients share the same default algorithm. For example, a Java client and a client in another language may hash or handle null keys differently. When cross-language compatibility is required, pick an explicitly documented algorithm, verify with shared test vectors, and implement it across every producer.

A partitioning contract should be managed as part of the event schema/contract. The contract should specify:

- Topic name and supported partition count.
- Key data type and normalization rules.
- Serializer, encoding, and how key bytes are produced.
- Hash algorithm, algorithm version, and modulo calculation.
- Behavior for null or empty keys.
- Rules for handling topic partition increases.
- Implementation and compatibility testing approach per language.

## 6. Impact of Increasing Partition Count

With the simple formula:

`partition = hash(key) % partitionCount`

changing the partition count can map the same key to a new partition.

Example:

| Key | Illustrative Hash | 4 Partitions | 6 Partitions |
|---|---:|---:|---:|
| `tenant-A` | 17 | 1 | 5 |
| `tenant-B` | 22 | 2 | 4 |
| `tenant-C` | 9 | 1 | 3 |

The hash numbers merely illustrate the modulo arithmetic. When a topic grows from 4 to 6 partitions, older records remain in their original partitions while new records for the same key may enter a different partition. At that point, a consumer group may read those two partitions independently and no longer observe a single unified order for that key.

This is a major risk when business logic depends on per-entity ordering. Increasing partitions neither moves older records to new partitions nor automatically re-sorts history.

Before increasing partitions, determine:

1. Does the topic require key-based ordering across the entire data lifecycle?
2. Do consumers rely on a single partition for sequential processing?
3. Is a transition window where old and new keys sit in two partitions acceptable?
4. Can you create a new topic and cut over at a clear business boundary?
5. Are all producers deployed in sync with the updated partition count configuration?

Common mitigation strategies:

- **Avoid increasing partitions on topics with strict ordering:** provision enough partitions upfront and scale broker/consumer resources within design bounds.
- **Migrate to a newly versioned topic:** create a new topic with the updated partition count and routing contract, then transition producers and consumers through a controlled procedure.
- **Use virtual shards:** hash keys onto a fixed number of logical shards, then map shards to physical partitions via a centrally managed routing table. When changing the mapping, still plan shard handoff and synchronization so two partitions do not concurrently receive events for one key during transition.
- **Accept controlled reordering:** suitable only when business logic includes sequence numbers, versions, or out-of-order detection mechanisms.

There is no simple partition-increase operation that arbitrarily redistributes keys while automatically preserving historical order across old and new partitions.

## 7. Ordering with Multiple Producers

Kafka guarantees record order within a partition in the order the broker appends records to the log. That does not mean Kafka knows business order or the chronological order in which producers created events.

Suppose Producer A creates `OrderPaid` at 10:00:00 and Producer B creates `OrderCancelled` at 10:00:01 for the same order. If both send concurrently, network latency and scheduling may cause the broker to receive `OrderCancelled` first. Kafka stores records in partition arrival/append order rather than re-sorting by `occurredAt`.

When multiple producers write to the same key, define who has authority to emit events and what order is authoritative. Design approaches include:

- Have a single service own event emission for an aggregate.
- Assign monotonically increasing per-aggregate sequence numbers and let consumers detect gaps or out-of-order arrivals.
- Use database versioning/optimistic locking to prevent two business flows from emitting conflicting changes.
- When transferring producer ownership, use an appropriate leader/lease or fencing mechanism to prevent stale writers from continuing to write.

Producer idempotence handles retries within a single producer session; it does not order events arriving from independent producers.

### 7.1. Enabling Idempotence and Configuring Acknowledgments

In Java applications, configure these properties explicitly:

```java
props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, "true");
props.put(ProducerConfig.ACKS_CONFIG, "all");
```

An idempotent producer prevents duplicates caused by retries within a producer session and preserves order under Kafka's supported configuration conditions. In modern client versions, idempotence is often enabled by default when compatible settings are used; declaring it explicitly makes operational intent clearer to read and audit.

To strengthen topic fault tolerance, pair with replication:

- Replication factor defines the number of partition copies.
- `acks=all` requires the partition leader to wait for current ISR replicas to confirm the write.
- `min.insync.replicas` specifies the minimum number of replicas that must be in the ISR to accept writes under `acks=all`.

For example, a topic with replication factor 3 and `min.insync.replicas=2`: when the ISR drops below 2, producers may receive errors instead of writing to a lone replica. Applications must handle errors and retry according to an appropriate policy.

Do not equate `acks=all` with every replica having written in every situation; it operates together with the ISR and `min.insync.replicas`.

### 7.2. Retries and Ordering Within One Producer

During retries, producer configuration must remain compatible with idempotence so resent requests do not invert order. Modern idempotent Kafka producers allow up to 5 unacknowledged requests per connection when idempotence is enabled; avoid setting `max.in.flight.requests.per.connection` beyond what the client supports. Disabling idempotence or using incompatible retry settings can allow retried requests to cause duplicates or alter observed order.

For business errors that cannot be retried indefinitely, cap retry attempts and wait times, and provide a mechanism to route failed events to a separate error stream. Producer retries do not replace idempotent processing on the consumer side.

### 7.3. Transactions Do Not Create Global Ordering Across Producers

Kafka transactions can atomically write multiple records across multiple partitions within the scope of one producer's transaction, and can include consumer offsets in consume-transform-produce flows. Transactions do not establish a global order across distinct producers.

When using `transactional.id`, each logical producer needs a stable, unique identifier per deployment design. Kafka uses the transactional ID to identify and fence older producer instances when a new instance takes over the same logical producer. Never share one transactional ID between two independent producers unless one is replacing the other for the same logical writer.

## 8. Hot Partitions and Load Balancing

Choosing keys to preserve ordering always involves a trade-off. All events sharing a key must enter the same partition, so a key with excessive traffic can make that partition hot.

For example, if `tenantId` is used and one tenant accounts for 60% of total traffic, the partition receiving that tenant can become a bottleneck while other partitions sit idle. Adding consumers cannot parallelize a single partition within the same consumer group.

Options to consider:

- Choose a higher-cardinality key, such as `orderId` instead of `tenantId`, if ordering is only needed per order.
- Split large tenants into logical shards when business rules allow losing tenant-wide total order.
- Separate topics by data group or load tier if consumption contracts permit.
- Monitor bytes in/out, record rates, consumer lag, and per-partition record distribution.
- Test with realistic traffic distributions, not just uniformly random keys.

Do not append random suffixes to keys solely to balance load if per-entity ordering requirements still apply. Doing so splits events of the same entity across multiple partitions.

## 9. Testing Consistency Across Producers

Do not test only whether a single producer sends successfully. Test across multiple independent producers, especially when they use different languages, client versions, or configurations.

A minimal test suite can include:

1. Create a topic with a fixed partition count for the test.
2. Send the same set of keys from at least two independent producers.
3. For each key, record the partition each producer expects to select.
4. Read records with a consumer and inspect the actual partition metadata.
5. Send consecutive events for the same key from the same producer and verify in-partition order.
6. Repeat with mixed case, whitespace, Unicode characters, and boundary keys.
7. Test null/empty keys to confirm the agreed policy holds.
8. Run cross-language compatibility tests using the exact same set of test vectors.

You can check which partition records landed in using the console consumer:

```bash
kafka-console-consumer.sh \
  --bootstrap-server localhost:9092 \
  --topic tenant-events \
  --from-beginning \
  --property print.key=true \
  --property print.partition=true \
  --property print.offset=true
```

To test the algorithm directly, build a test vector suite containing key bytes and partition counts. For example:

| UTF-8 Key | Partition Count | Expected Result |
|---|---:|---:|
| `tenant-a` | 4 | Computed as CRC32(keyBytes) modulo 4 |
| `tenant-b` | 4 | Computed as CRC32(keyBytes) modulo 4 |
| `tenant-a` | 8 | May differ from the 4-partition result |

Production test vectors should store exact CRC32 values and expected partitions in source code or contract documentation so every language executes the same test suite. Do not let each team invent separate ad-hoc tests.

Distinguish between the expected partition computed by the partitioner and the final partition in the record. If an application specifies the partition directly in `ProducerRecord`, the custom partitioner does not determine that record's partition. Therefore, code reviews should also audit places constructing records with explicit partition arguments.

## 10. Multi-Producer Partitioning Design Checklist

Before moving a topic into use, verify:

- [ ] You identified which entity requires ordering and selected the key at that exact scope.
- [ ] All producers target the same topic and cluster.
- [ ] Keys have explicit normalization and serialization rules.
- [ ] Producers share the same partitioner or identical algorithm contract.
- [ ] Behavior for null/empty keys is explicitly defined.
- [ ] Partition count and the impact of increasing partitions have been evaluated.
- [ ] No producer arbitrarily specifies partitions outside the contract.
- [ ] Producer reliability is configured properly, including idempotence, acknowledgments, and retries.
- [ ] An authoritative ordering source is defined when multiple producers emit for the same key.
- [ ] Cross-producer compatibility is verified using shared test vectors.
- [ ] Load distribution and consumer lag are monitored per partition.

Use these guiding rules:

- Use the default partitioner if standard key-based partitioning meets requirements.
- Use a custom partitioner when a business routing contract or cross-language compatibility must be explicitly specified and tested.
- Keep partition counts stable if key-based ordering must remain continuous across the entire data lifecycle.
- Choose keys at the smallest aggregate requiring ordering to limit hot partitions.
- Use idempotence, sequence numbers, and writer ownership controls to manage retries and business order across multiple producers.

Kafka only guarantees order within each partition. For multiple producers to maintain a consistent event sequence, the system must align keys, byte serialization, partitioning algorithms, partition counts, and emission authority. Those rules must be treated as a shared engineering contract—tested and evolved deliberately.
