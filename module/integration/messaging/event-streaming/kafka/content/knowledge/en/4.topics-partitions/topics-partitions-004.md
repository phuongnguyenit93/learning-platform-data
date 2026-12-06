# Choosing Keys by Entity and Business Ordering Requirements

In Kafka, a record's key is a design decision that directly determines which partition the record is written to. When chosen to match a business entity, related events can be routed to the same partition and maintain append order for that entity. If chosen arbitrarily, data may be scattered, skewed onto a single partition, or fail to satisfy business ordering requirements.

For event streaming systems built with Java or Spring Kafka, start with the question: **which events must be processed in order relative to one another?** The answer usually identifies a better key than starting from a DTO structure or topic name. For instance, if an order's state transitions through `OrderCreated`, `OrderPaid`, and `OrderShipped`, `orderId` is typically the right key. If balance changes must be serialized, `accountId` is generally the proper boundary.

## Lesson Objectives

After this lesson, you will be able to:

- Identify business ordering boundaries before choosing a key.
- Select a key based on the aggregate or entity that must be processed sequentially.
- Explain how Kafka uses the serialized key to select a partition.
- Recognize how null keys, skewed keys, composite keys, and partition count changes affect data streams.
- Implement key selection using the Java Kafka client and Spring Kafka.
- Distinguish ordering in the Kafka log from processing completion order in the application.

## 1. Start from Business Ordering Requirements

Ordering is not always needed across an entire topic. Most systems only need to serialize changes related to the same entity. For example:

| Business Stream | Events Requiring Order | Typical Suitable Key |
|---|---|---|
| Orders | `OrderCreated`, `OrderPaid`, `OrderShipped`, `OrderCancelled` | `orderId` |
| Accounts | `MoneyDeposited`, `MoneyWithdrawn`, `AccountFrozen` | `accountId` |
| Inventory | `StockReceived`, `StockReserved`, `StockReleased` | `warehouseId + sku` |
| Customer profiles | `CustomerRegistered`, `CustomerUpdated`, `CustomerDisabled` | `customerId` |
| IoT devices | Readings or state changes of the same device | `deviceId` |

The key should represent **the object whose events share a required order**, usually the aggregate root or corresponding stable identifier. Choosing the key at this scope routes events of the same entity to the same partition as long as partitioning rules remain unchanged.

### 1.1. Identify the Scope Requiring Serialization

Write down the business rule in one concrete sentence. For example:

- An order must not transition to `SHIPPED` before payment has been recorded.
- Transactions changing the balance of the same account must be applied in established order.
- Inventory updates for the same SKU at the same warehouse must be processed sequentially.

From that statement, identify the common identifier across those events. If the rule applies per order, use `orderId`; if per account, use `accountId`; if the same SKU across different warehouses is processed independently, use a composite key combining `warehouseId` and `sku`.

Do not pick a key simply because the field is handy in the payload. An order event might contain `customerId`, `orderId`, `regionId`, and `eventId`, yet each represents a different scope. If the requirement is per-order change ordering, using `customerId` bundles all orders of a customer into one partition and reduces parallelism without providing needed value.

### 1.2. A Key Is Not Necessarily an Event ID

`eventId` identifies a single event emission. The key usually identifies the entity the event describes. The two serve different purposes:

- `eventId`: supports deduplication, tracing, and identifying a specific event.
- Kafka key: supports routing and grouping related events into the same partition.

For instance, three events for the same order may have three distinct `eventId`s while sharing the key `ORD-2026-00421`. Using a fresh UUID as the key for every record can scatter the order's events across different partitions and eliminate the basis for per-order ordering.

```json
{
  "eventId": "evt-7f3c9a",
  "eventType": "OrderPaid",
  "orderId": "ORD-2026-00421",
  "occurredAt": "2026-11-20T09:15:00Z",
  "data": {
    "paymentId": "PAY-9021",
    "amount": 1250000
  }
}
```

For this record, the producer can use `ORD-2026-00421` as the key while keeping `evt-7f3c9a` inside the payload as the event ID. Consumers can use the event ID for deduplication, while Kafka uses the key for routing.

## 2. How Does Kafka Use Keys to Select Partitions?

When creating a record, a producer can specify an explicit partition. If omitted, the producer client's partitioner picks the partition. With the Kafka Java client's default partitioner and a non-`null` key, selection is typically based on a hash of the serialized key bytes and the current partition count. Consequently, the same key normally goes to the same partition within the topic as long as the serializer, partitioner, and partition count stay the same.

```text
Topic: orders (3 partitions)

key = ORD-101  ---> Partition 0: Created -> Paid -> Shipped
key = ORD-202  ---> Partition 1: Created -> Cancelled
key = ORD-303  ---> Partition 0: Created -> Paid
```

The diagram illustrates one possible partitioning result. Two different orders can still land in the same partition; that is normal. The goal is that events with the same key are consistently routed to one partition, not that each key gets its own dedicated partition.

Kafka stores records in the partition's log. Consumers read the log in append order, so if events for the same entity are written to the same partition in the required order, consumers can observe them in that order.

### 2.1. Keys Are Hashed After Serialization

Kafka brokers do not inspect Java types or business semantics of a key. The producer serializer converts the key to bytes before the partitioner computes the target. With the common default partitioner in the Kafka Java client, the hash is computed over the serialized bytes and mapped to the partition count.

This has two consequences:

- Producers must serialize the same logical identifier into the exact same byte sequence. For example, `ORD-101` should not be uppercase in one place and lowercase in another if both represent the same entity.
- If producers use different serializers or key normalization rules, the same business-visible value can yield different bytes and be routed to different partitions.

For string keys, `StringSerializer` is a simple choice if all producers follow the same encoding and normalization convention. For complex keys, define a stable schema and serialization rules compatible across application versions.

### 2.2. Producers Can Specify a Partition Directly

`ProducerRecord` allows passing a partition number. When specified, the producer uses that partition instead of letting the partitioner choose by key. This can be useful in architectures requiring custom mapping, but it shifts responsibility to the application: it must ensure the partition is valid and every producer follows the exact same rule.

If the goal is simply grouping events by entity, prefer keys and a clearly configured partitioner. Manual partition assignment using custom logic can cause bugs when partition counts change or when multiple services diverge on the algorithm.

## 3. Choosing Keys for Common Business Patterns

### 3.1. One Aggregate with Multiple Event Types

Suppose an order moves through states `CREATED`, `PAID`, `PACKED`, `SHIPPED`. Each transition emits a separate event. Use `orderId` as the key:

```text
Topic: orders

key = ORD-900
  offset 120: OrderCreated
  offset 121: OrderPaid
  offset 122: OrderPacked
  offset 123: OrderShipped
```

Events for the same order go to one partition so consumers read that partition in log order. Other orders can still be processed concurrently if they map to other partitions.

### 3.2. Multiple Entities Forming One Business Boundary

For inventory, SKU `SKU-88` may exist across multiple warehouses. If the requirement is to keep update order separate per SKU per warehouse, the key must include both warehouse ID and SKU:

```text
key = WH-01|SKU-88
key = WH-02|SKU-88
```

Using only `sku` groups different warehouses into the same partition even though they can be processed independently. Using only `warehouseId` groups every SKU in that warehouse together, reducing parallelism. A composite key represents the exact pair of identifiers for the object requiring serialization.

When joining multiple components, establish an unambiguous encoding rule. For instance, joining with `|` is safe only if components never contain that delimiter or are properly escaped. For complex identifiers, use a structured key type with a stable schema and serializer rather than ad-hoc string concatenation.

### 3.3. One Event Affecting Multiple Entities

A money transfer can affect both a source account and a destination account. Using `transactionId` as the key groups all events of that transfer together, yet different transfers on the same account may land on different partitions. Using `accountId` serializes each account, yet a single transfer affecting two accounts will not automatically share a total order across two partitions.

No single key alone creates atomic ordering across multiple entities or multiple partitions. You must define state ownership rules, update coordination, aggregate versions/sequences, and transaction handling. If the business requires a global order across all transfers, a single partition or an ordered coordinator may be required, accepting the corresponding throughput limit.

## 4. Characteristics of a Good Key

A suitable key should simultaneously satisfy the following requirements:

1. **Right ordering scope:** All events requiring serialization together share the same key.
2. **Stability:** The identifier does not change over the entity's lifecycle and is serialized consistently.
3. **Sufficiently even distribution:** Record volume across keys is not so skewed that a single partition becomes a bottleneck.
4. **No unnecessary loss of parallelism:** Avoid overly broad keys that group independent entities together.
5. **Lifecycle compatibility:** Operations teams understand the impact of changing partitioners, serializers, or partition counts.

Keys do not need to be unique across a topic. Many records sharing the same key is normal and is usually the very purpose of entity-based routing.

### 4.1. Avoiding Skewed Keys

Suppose an `orders` topic receives events from thousands of customers, but one large customer generates 40% of all records. Using `customerId` as the key when ordering is only needed per order funnels all events of that large customer into a single partition. That partition becomes a hot partition, increasing consumer lag and lowering overall throughput.

Choose the narrowest key that still satisfies ordering requirements. In this example, `orderId` distributes load better while preserving per-order ordering. However, if the business truly requires serializing all activity per customer, using `customerId` is an intentional trade-off that requires measuring real load.

You cannot arbitrarily split a hot key across multiple partitions while maintaining that key's total order. If one entity emits excessive event volume, revisit the domain model, apply rate limiting, split aggregates, or design sequence-based processing. Adding partitions does not automatically parallelize a single key while preserving full order.

### 4.2. Avoiding Null Keys When Per-Entity Ordering Is Needed

Records can have a `null` key. With modern default partitioners, producers typically use sticky partitioning to group keyless records into one partition for a batching window to improve batching efficiency. This does not guarantee that events of the same entity land in the same partition.

If business logic needs ordering by `orderId`, do not leave the key null and expect Kafka to infer the order ID from the value or headers. Extract the identifier and set it as the key before sending. Headers also do not automatically replace the key in the default partitioning algorithm.

## 5. Changing the Partition Count Can Affect Ordering

With the default partitioner, keys are mapped based on the current partition count. Increasing a topic's partition count can change the mapping. A key that previously routed to partition 1 may route to partition 4 after expanding the topic.

```text
Before increasing partitions             After increasing partitions
Topic orders: 3 partitions               Topic orders: 6 partitions

key ORD-900 -> partition 1               key ORD-900 -> partition 4
                                         
Old records remain in partition 1        New records may enter partition 4
```

At that point, old and new events for the same entity reside in two different partitions. Consumers have no shared log order to sort them automatically. Therefore, increasing partitions can affect key semantics, not just throughput.

Before expanding a topic with key-based ordering requirements, evaluate:

- Can producers and consumers pause to migrate or drain old data?
- Can you switch to a new topic, route by version, and control the cutover moment?
- Do you need a custom partitioner backed by a stable shard count?
- Can consumers use business sequence/version numbers to detect out-of-order or missing events?

There is no single migration procedure suitable for every system. Choose an approach based on acceptable downtime, backlog size, tolerance for duplicates, and recovery requirements.

## 6. Keys Are Only Part of the Ordering Guarantee

Keys route records of the same entity to the same partition, but keys alone do not guarantee the entire processing chain stays ordered. You must account for producer, broker, consumer, and target systems.

### 6.1. Write Ordering from Producers

With a single producer instance, records sent to the same partition are written in the order the broker appends them. Retries can complicate ordering if the producer sends multiple concurrent requests without suitable configuration. Enabling idempotence helps the producer handle retries safely and preserve ordering in Kafka-supported cases.

Example explicit producer configuration:

```java
props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true);
props.put(ProducerConfig.ACKS_CONFIG, "all");
props.put(ProducerConfig.MAX_IN_FLIGHT_REQUESTS_PER_CONNECTION, 5);
```

Modern Kafka client versions enable idempotence by default in many default configurations; configuring it explicitly makes the application's intent clear. When using idempotence, respect compatible client configuration constraints—especially `acks`, retries, and in-flight requests. Verify against your deployed client version.

If multiple producer instances emit events for the same entity, Kafka only writes in the order requests actually reach the partition. Having the same key does not inform Kafka which event comes first in business terms. There must be an ordering authority, such as an incrementing sequence/version on the aggregate, a transactional outbox with ordered publishing, or a single designated publisher per entity scope.

### 6.2. Processing Order in Consumers

In a traditional consumer group, a partition is assigned to at most one consumer at a time. A sequential poll loop can process records in the order received. However, if the consumer hands work off to a thread pool and completes side effects asynchronously, a later record may update the target system before an earlier record.

If order affects business state, keep processing sequential per partition or use controlled key-based coordination. Commit offsets only after corresponding work completes according to the chosen policy. If processing asynchronously, manage offsets strictly by safe contiguous progress—never commit past incomplete records.

### 6.3. Business Version Verification

For critical aggregates, payloads can include `aggregateVersion` or `sequenceNumber`. Consumers compare the received version against the current state to detect stale, duplicate, or out-of-order events.

```json
{
  "eventId": "evt-9002",
  "eventType": "OrderPaid",
  "orderId": "ORD-900",
  "aggregateVersion": 2,
  "data": {
    "paymentId": "PAY-77"
  }
}
```

If the consumer is at version 1 and receives version 2, it can apply the change. If it receives version 4 while expecting version 3, the consumer can pause, retry, request replay, or route the event to error handling depending on design. Business versions add detection capability; they do not replace partition ordering or synchronization mechanisms.

## 7. Implementing Key Selection with the Java Kafka Client

The following example publishes order events with `orderId` as the key. All events for the same order share the same key, while `eventId` remains inside the payload to identify each emission.

```java
import java.util.Properties;
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.producer.RecordMetadata;
import org.apache.kafka.common.serialization.StringSerializer;

public class OrderEventPublisher {
    public static void main(String[] args) throws Exception {
        Properties props = new Properties();
        props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
        props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName());
        props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName());
        props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true);
        props.put(ProducerConfig.ACKS_CONFIG, "all");

        try (KafkaProducer<String, String> producer =
                 new KafkaProducer<>(props)) {
            publish(producer, "ORD-900", "evt-1", "OrderCreated");
            publish(producer, "ORD-900", "evt-2", "OrderPaid");
            publish(producer, "ORD-900", "evt-3", "OrderShipped");
        }
    }

    private static void publish(
        KafkaProducer<String, String> producer,
        String orderId,
        String eventId,
        String eventType
    ) throws Exception {
        String value = "{\"eventId\":\"" + eventId + "\","
            + "\"eventType\":\"" + eventType + "\","
            + "\"orderId\":\"" + orderId + "\"}";

        ProducerRecord<String, String> record = new ProducerRecord<>(
            "orders", orderId, value
        );

        RecordMetadata metadata = producer.send(record).get();
        System.out.printf(
            "event=%s key=%s partition=%d offset=%d%n",
            eventType, orderId, metadata.partition(), metadata.offset()
        );
    }
}
```

The snippet uses one producer instance and sends sequentially to illustrate basic ordering. Production applications should use a JSON serializer or payload builder instead of string concatenation, handle exceptions by error type, and avoid synchronous `.get()` per record when high throughput is needed. Idempotence supports safe producer retries; it does not reorder out-of-order events generated by independent sources.

### 7.1. Composite Keys in Java

For inventory per warehouse and SKU, construct a standardized key:

```java
String key = warehouseId + "|" + sku;
ProducerRecord<String, String> record =
    new ProducerRecord<>("inventory-events", key, payload);
```

Only use this concatenation approach when identifier conventions forbid the delimiter or escaping is applied. In polyglot systems, publish the key format and verify that all producers emit identical bytes for the same entity.

## 8. Using Keys with Spring Kafka

`KafkaTemplate` supports sending a `ProducerRecord` or directly passing topic, key, and value. Explicit sends make the key clearly visible at the publish site:

```java
@Service
public class OrderEventPublisher {
    private final KafkaTemplate<String, String> kafkaTemplate;

    public OrderEventPublisher(KafkaTemplate<String, String> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public CompletableFuture<SendResult<String, String>> publish(
        String orderId,
        String payload
    ) {
        return kafkaTemplate.send("orders", orderId, payload);
    }
}
```

The snippet assumes Spring Kafka 3.x and that necessary imports and configuration exist in the application. On other versions, the return type of `send` may differ; verify against your actual dependency API.

A consumer can accept `ConsumerRecord` to inspect the key and partition metadata:

```java
@KafkaListener(topics = "orders", groupId = "order-projection")
public void onOrderEvent(ConsumerRecord<String, String> record) {
    String orderId = record.key();
    String payload = record.value();
    int partition = record.partition();
    long offset = record.offset();

    // Process sequentially per partition and check aggregate version if needed.
}
```

If the listener only accepts a DTO, the key may not appear inside the DTO depending on message converter configuration. When logic requires the key for aggregate verification or correlation logging, accept `ConsumerRecord`, `Message<?>` with the appropriate headers, or configure the converter to retain necessary metadata.

## 9. Testing Key Selection Decisions

Do not only test whether records send successfully. Directly verify that events for the same entity are routed consistently and consumers observe the expected order.

A test plan can include:

1. Create a test topic with a known partition count.
2. Emit multiple events for an entity, e.g., `ORD-900`, with event types in business order.
3. Interleave events for other entities to verify parallelism.
4. Inspect `RecordMetadata` or `ConsumerRecord` to confirm records with the same key land in the same partition.
5. Read the partition in log order and verify append order.
6. Test null keys, skewed keys, and composite keys to uncover unexpected behavior.
7. If partition increases are anticipated, run a dry test first and observe which keys remap.
8. Verify whether asynchronous consumer processing changes side-effect order.

Example expected results table:

| Key | Event | Expected Partition Under Same Config | Meaning |
|---|---|---|---|
| `ORD-900` | `OrderCreated` | 2 | First event of the order |
| `ORD-900` | `OrderPaid` | 2 | Same key, so same partition |
| `ORD-900` | `OrderShipped` | 2 | Same key, so same partition |
| `ORD-901` | `OrderCreated` | Could be 0, 1, or 2 | Different order may land on another partition or collide on the same one |

Specific partition numbers in the table are purely illustrative. Do not write tests asserting that a key must always map to a fixed partition number unless the partitioner and partition count are frozen in the test contract.

## 10. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using a random `eventId` as key for every event | Events of the same entity may go to different partitions | Use entity ID as key; keep `eventId` separately in payload |
| Choosing `customerId` when only per-order order is needed | Multiple orders for one customer pile into one partition | Choose `orderId` if that is the true ordering boundary |
| Using a null key and expecting Kafka to read the key from value | No entity-based routing guarantee | Explicitly assign the key in the producer |
| Choosing a heavily skewed key | Hot partition, lag, and low throughput | Pick the narrowest key satisfying ordering; measure load distribution |
| Increasing partitions without evaluating mapping | Old and new events of the same key may sit in different partitions | Plan migration and verify sequence/version |
| Concurrent producers emitting and assuming key sorts events | Append order may differ from business order | Establish sequence and ordered publishing per aggregate |
| Consumer processing concurrently without coordination | Side effects may complete out of order | Serialize processing per partition/key and manage safe commits |
| Concatenating composite keys without escaping | Two distinct entities can produce the same key string | Use a canonical schema format or clear encoding rules |

## 11. Decision Process for Selecting a Topic Key

Before implementing a producer, answer these questions in order:

1. **Which business rule needs ordering?** Write down the before/after conditions for events.
2. **Which entity owns that rule?** Pick the aggregate root or corresponding identifier.
3. **Do one or multiple identifiers form the entity?** If multiple parts, design a composite key with a stable format.
4. **Does the key have suitable load distribution?** Estimate key count, per-key frequency, and hot-partition risk.
5. **Do all producers serialize the key identically?** Standardize casing, encoding, nulls, and schema versions.
6. **Can the partition count change?** Define the topic scaling procedure and impact on ordering.
7. **Does the producer have a reliable source of ordering?** Consider idempotence, sequence/version, outbox, and per-aggregate sequential publishing.
8. **Does the consumer preserve side-effect order?** Verify concurrency, thread pools, retries, and offset commits.

## 12. Self-Check Exercise

An e-commerce platform emits `OrderCreated`, `OrderPaid`, `OrderCancelled`, and `CustomerAddressChanged`. Each customer can have multiple orders. Answer the following:

1. If state changes must stay ordered individually per order, should `customerId` or `orderId` be chosen as the key? Explain.
2. If inventory events need ordering per SKU within each warehouse, propose a composite key.
3. Why is `eventId` usually unsuitable as a key for aggregate ordering requirements?
4. If the partition count increases, why might new events for a key no longer land in the same partition as old events?
5. If two producer instances emit events for the same `orderId`, does the key itself guarantee correct business ordering?
6. If a consumer processes records with a thread pool and commits offsets immediately after submitting tasks, what risk arises?

Hint: choose the key based on the object needing serialization; keep event ID separate; consider partition mapping when scaling topics; and control ordering from event creation through side-effect completion.

## Conclusion

A good key stems from business ordering boundaries. Selecting a stable identifier for the aggregate or entity requiring sequential processing lets Kafka route related events to the same partition while allowing independent entities to be processed in parallel. To preserve end-to-end ordering, coordinate the key with the partitioner, producer configuration, event emitter, consumer concurrency, and commit strategy. Changes to partition count or key serialization must be treated as changes that can alter data stream behavior.
