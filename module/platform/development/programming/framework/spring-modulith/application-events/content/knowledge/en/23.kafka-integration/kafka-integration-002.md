# Kafka `ProducerRecord` in Spring Modulith

When an application event needs to be sent to Kafka, the integration layer must convert the business event into a Kafka record containing enough information for the broker to route it and for consumers to understand it. In the Kafka Java Client, `ProducerRecord<K, V>` is the object that describes the message to be sent: topic, optional partition, optional timestamp, key, value, and headers.

In a Spring Modulith architecture, business modules should publish application events using domain language. An adapter at the integration boundary then decides how to map the event into a `ProducerRecord`. As a result, the event-publishing module does not depend on the Kafka client, topic names, serializers, or partition configuration.

## 1. What Is a `ProducerRecord`?

`ProducerRecord<K, V>` belongs to the Kafka Java Client (`org.apache.kafka.clients.producer`). It is a class describing a record that a producer sends to Kafka. The word *record* here refers to a Kafka message record; it is not synonymous with a Java `record` declaration.

A producer record has the following main components:

| Component | Meaning |
|---|---|
| `topic` | Destination topic for the message; this is required |
| `partition` | Target partition; can be left unset so the producer partitioner selects it |
| `timestamp` | Timestamp associated with the record; can be assigned automatically by the producer |
| `key` | Key for identifying or partitioning the message; may be null |
| `value` | Message body; may be null in the case of a tombstone or a payload-less message |
| `headers` | Key and byte-value metadata attached to the message |

Basic flow:

```mermaid
flowchart TD
    A[Application event] --> B[Kafka adapter]
    B --> C[Map topic, key, value, headers]
    C --> D[ProducerRecord]
    D --> E[Serializer]
    E --> F[Kafka producer]
    F --> G[Broker topic partition]
    G --> H[Consumer]
```

`ProducerRecord` is an input descriptor for the producer. It does not send the message by itself, does not guarantee the message has been persisted by the broker, and does not define the entire business contract of the event.

## 2. Creating a Producer Record

You can create a record with a topic and value:

```java
ProducerRecord<String, String> record =
    new ProducerRecord<>("orders", "order completed");
```

Or provide a key and value:

```java
ProducerRecord<String, String> record =
    new ProducerRecord<>("orders", "order-1042", "completed");
```

When you need control over partition and timestamp, you can use a fuller constructor:

```java
ProducerRecord<String, String> record =
    new ProducerRecord<>(
        "orders",
        null,                   // let the partitioner choose the partition
        System.currentTimeMillis(),
        "order-1042",
        "completed"
    );
```

The examples above use `String` for readability. In a real application, the key and value types must match the serializers configured for the producer. Specifying a partition is an operational decision that affects ordering and load distribution; do not hardcode a fixed partition without a clear reason.

## 3. Choosing the Topic

The topic defines the logical data stream into which the message flows. For integration events, the topic should be mapped from the event type or logical target via centralized configuration.

Example:

| Event type | Logical target | Illustrative topic |
|---|---|---|
| `order.completed` | `orders` | `orders.events` |
| `payment.authorized` | `payments` | `payments.events` |
| `shipment.dispatched` | `shipping` | `shipping.events` |

The topic names in the table are examples; the application must align its naming convention with the Kafka platform. Never construct topic names directly from untrusted data in the payload. If dynamic routing is needed, use a governed configuration registry and validate which event types are permitted to be sent to which targets.

With Spring Modulith, `@Externalized` can declare which events are externalized and their corresponding logical targets. The logical target must be mapped to a physical topic by the integration adapter or transport configuration. Do not assume the string inside the annotation is always the Kafka topic name in every environment.

## 4. Keys and Partition Selection

The key is a byte sequence after serialization, used by the partitioner to decide which partition a record goes to when no partition is explicitly specified. With the default partitioner, a stable key generally ensures records with the same key go to the same partition, allowing consumers to observe their order within that partition.

Example using an aggregate ID as the key:

```java
ProducerRecord<String, byte[]> record = new ProducerRecord<>(
    "orders.events",
    event.orderId().toString(),
    payload
);
```

Choosing an aggregate-based key is typically useful when events for the same order must be processed in order. Other options include:

- `orderId`: keeps events for the same order in the same partition.
- `customerId`: groups events by customer if the business requires per-customer ordering.
- `tenantId`: groups events by tenant, though high-traffic tenants can create a hot partition.
- `null`: no key; the partitioner determines distribution based on configuration and Kafka version.

Avoid using a single constant key for all messages, as it can concentrate all load onto one partition. Also avoid generating a new random UUID for every message when the goal is per-aggregate ordering, as events for the same aggregate can become scattered.

If the application specifies `partition` directly in `ProducerRecord`, the partitioner no longer chooses the destination partition for that record. You must ensure the partition exists in the topic and that configuration does not break when the partition count changes. Hardcoding numeric partitions increases coupling to Kafka topology and is generally harder to operate than using keys.

Kafka ordering is only guaranteed within a single partition. Keys do not create global ordering across multiple partitions or multiple topics. If business logic requires per-aggregate ordering, producers and consumers must share the same key convention and handle offsets/processing appropriately.

## 5. Timestamp

The timestamp in `ProducerRecord` is the time associated with the record. If unspecified, the producer can assign a timestamp at send time. How the broker stores and interprets timestamps depends on topic/broker configuration, especially the configured timestamp type such as producer creation time (`CreateTime`) or broker append time (`LogAppendTime`).

For business events, `occurredAt` in the payload represents when the business event happened. The Kafka timestamp serves record semantics and broker operations. These two values can differ: an event might be created at 10:00, while a worker retries sending it at 10:05. When measuring latency or auditing, keep `occurredAt` in the event contract and be clear about what the broker timestamp represents.

Do not use timestamps as event IDs or deduplication keys. Multiple events can share the same millisecond timestamp, and machine clocks can drift.

## 6. Headers and Metadata

Headers allow attaching metadata without stuffing everything into the payload. Each header has a key and a byte-array value; the same header key can appear multiple times. Producers and consumers must agree on header names, encoding, and how duplicate headers are handled.

Example:

```java
import java.nio.charset.StandardCharsets;
import org.apache.kafka.common.header.internals.RecordHeader;

record.headers().add(new RecordHeader(
    "event-id",
    event.eventId().toString().getBytes(StandardCharsets.UTF_8)
));

record.headers().add(new RecordHeader(
    "event-type",
    "order.completed".getBytes(StandardCharsets.UTF_8)
));
```

Commonly useful headers:

| Header | Purpose |
|---|---|
| `event-id` | Identifies an event across retries and deduplication |
| `event-type` | Selects the corresponding handler or DTO |
| `schema-version` | Selects the schema/mapper for deserialization |
| `content-type` | Describes payload format, e.g., JSON or Avro |
| `correlation-id` | Links processing steps within the same business flow |
| `traceparent` | Propagates trace context according to supported tracing standards |
| `tenant-id` | Routes or applies tenant scope if permitted by the contract |

Headers are transport metadata and do not authenticate identity or access rights by themselves. Consumers should not trust `tenant-id`, `producer`, or `event-type` solely because they appear in headers. Producers must be authorized to publish, and consumers must verify the source, validate the contract, and enforce tenant scope.

Do not put access tokens, passwords, secrets, or large payloads into headers. Sensitive metadata can be exposed via broker tooling, logs, and tracing. Only transmit necessary data and protect the broker with TLS/ACLs.

## 7. Key and Value Serializers

The Kafka producer sends bytes. `ProducerRecord<K, V>` has generic types, but the key and value must be converted into byte arrays by serializers before being written to the broker.

Producers typically configure two separate serializers:

- `key.serializer`: converts the key into bytes.
- `value.serializer`: converts the payload into bytes.

Example properties configuration:

```properties
key.serializer=org.apache.kafka.common.serialization.StringSerializer
value.serializer=org.apache.kafka.common.serialization.ByteArraySerializer
```

With JSON, the application can serialize a DTO to `byte[]` using Jackson before creating the record, or use a JSON serializer compatible with Spring Kafka and the current configuration. When using a Schema Registry with Avro/Protobuf, producers and consumers must agree on schema subjects, versions, and compatibility policies.

Do not serialize JPA entities or objects with lazy relations directly. Map them to stable integration DTOs, avoiding proxies and internal state. When schemas change, verify that existing consumers can still read new messages.

Serialization can fail before the message is even sent, for example due to unsupported data types or schema mismatches. Serialization errors must be distinguished from broker timeout errors. Retrying the broker will not fix an unserializable payload.

## 8. Sending a `ProducerRecord` with `KafkaTemplate`

In Spring Kafka, `KafkaTemplate` provides the message-sending API and has overloads that directly accept a `ProducerRecord`. This is helpful when the adapter needs to explicitly specify the key, partition, timestamp, or headers.

Example with Spring Kafka 3.x:

```java
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;

import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.header.internals.RecordHeader;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.support.SendResult;

public class OrderKafkaPublisher {

    private final KafkaTemplate<String, byte[]> kafkaTemplate;
    private final ObjectMapper objectMapper;

    public OrderKafkaPublisher(
        KafkaTemplate<String, byte[]> kafkaTemplate,
        ObjectMapper objectMapper
    ) {
        this.kafkaTemplate = kafkaTemplate;
        this.objectMapper = objectMapper;
    }

    public CompletableFuture<SendResult<String, byte[]>> publish(
        OrderCompleted event
    ) throws JsonProcessingException {
        byte[] payload = objectMapper.writeValueAsBytes(event);

        ProducerRecord<String, byte[]> record = new ProducerRecord<>(
            "orders.events",
            null,
            event.occurredAt().toEpochMilli(),
            event.orderId().toString(),
            payload
        );

        record.headers().add(new RecordHeader(
            "event-id",
            event.eventId().toString().getBytes(StandardCharsets.UTF_8)
        ));
        record.headers().add(new RecordHeader(
            "event-type",
            "order.completed".getBytes(StandardCharsets.UTF_8)
        ));

        return kafkaTemplate.send(record);
    }
}
```

This example illustrates mapping an event to a record and sending it with `KafkaTemplate`; `OrderCompleted`, `ObjectMapper`, and application imports must be declared in the actual project. Spring Kafka 3.x uses `CompletableFuture` for send results; older versions have different future APIs, so check against your dependency version.

If you do not need custom headers or partition control, convenience overloads like `send(topic, key, value)` may suffice. They still construct a record underneath. Use `ProducerRecord` directly when you want to make all metadata explicit at the adapter boundary.

## 9. Handling Asynchronous Send Results

Send calls typically return a future because the Kafka producer sends asynchronously. Upon completion, Spring Kafka's `SendResult` provides the sent record and `RecordMetadata` from the broker. The metadata can reveal the topic, partition, offset, and timestamp of the written record.

Example:

```java
return kafkaTemplate.send(record)
    .whenComplete((result, error) -> {
        if (error != null) {
            log.error(
                "Kafka send failed: eventId={}",
                event.eventId(),
                error
            );
            return;
        }

        var metadata = result.getRecordMetadata();
        log.info(
            "Kafka event sent: eventId={}, topic={}, partition={}, offset={}",
            event.eventId(),
            metadata.topic(),
            metadata.partition(),
            metadata.offset()
        );
    });
```

Do not log full payloads. On send failures, record the event ID, topic, attempt, and cause. On success, broker metadata is valuable for tracing and investigation. Avoid blocking business threads waiting for send results if your architecture is designed for asynchronous processing; if synchronous behavior is required, define timeouts and evaluate the impact on throughput.

A successfully completed future indicates the producer received a result according to the configured acknowledgment policy. Durability guarantees depend on `acks`, replication, ISR, and broker configuration. `acks=0`, `acks=1`, and `acks=all` provide different acknowledgment levels. Choose the policy based on data-loss tolerance, latency, and fault-tolerance requirements.

## 10. Retries, Idempotence, and Producer Reliability

The Kafka producer offers retry and idempotence settings to handle send failures within a producer session. `enable.idempotence` enables Kafka to deduplicate producer retries according to broker-supported mechanisms. It does not make the entire database → application event → Kafka → consumer pipeline exactly-once.

Settings to understand together:

- `acks`: acknowledgment level the broker must return before the send is considered successful.
- `retries`: number of times the producer retries on retriable errors; exact behavior depends on version and related settings.
- `enable.idempotence`: helps prevent duplicates from producer retries within the semantics Kafka provides.
- `delivery.timeout.ms`: upper time limit the producer spends attempting to complete a send.
- `request.timeout.ms`: time to wait for a response to a single request.
- `max.in.flight.requests.per.connection`: number of unacknowledged requests per connection; must be configured compatibly when ordering and idempotence matter.

In modern Kafka clients, idempotence may be enabled by default in many configurations, but the application should verify behavior against its actual version and settings. Do not copy properties from an old guide without checking compatibility.

At the application level, duplicates can still occur if the broker received the record but the application stopped before recording publication completion. If the Spring Modulith Event Publication Registry or a recovery worker resends the event, the same event ID can appear again. Consumers need idempotency keyed by event ID to avoid repeating business effects.

## 11. Integrating `ProducerRecord` with Spring Modulith

Spring Modulith organizes inter-module communication through application events and the Event Publication Registry. An externalized event can be passed to a Kafka adapter; the adapter is responsible for converting the event into a message and sending it.

Typical flow of responsibilities:

1. A business module publishes an event such as `OrderCompleted`.
2. The Event Publication Registry records the publication according to its persistence configuration.
3. The externalization integration or adapter selects events to send externally.
4. The adapter maps the event type/target to a topic.
5. The adapter constructs a `ProducerRecord` with key, value, timestamp, and headers.
6. `KafkaTemplate` or a Kafka producer sends the record.
7. The send outcome is reflected back into the publication lifecycle according to the integration in use.

Do not embed `ProducerRecord` in domain events and do not let business modules import `KafkaTemplate`. Those types belong to transport infrastructure. If Kafka were replaced with another broker, event contracts and publishing modules should not have to change.

The Event Publication Registry and a Kafka record are two distinct concepts. The registry tracks publications on the application side; `ProducerRecord` describes a message to be sent to Kafka. The registry is not a Kafka topic, and instantiating a `ProducerRecord` does not automatically register or complete a publication in Spring Modulith.

When using a built-in externalization integration, use the extension points supported by your exact Spring Modulith/Spring Kafka version. If building a custom adapter, clearly define transaction boundaries, acknowledgments, retries, and how results are reported back to the publication lifecycle. Do not assume adapter pseudocode represents framework APIs.

## 12. Transactions and the Gap Between Database and Kafka

A database transaction and a Kafka send are two separate resources. If a service updates the database and then sends directly to Kafka, two scenarios can happen:

- Database commits, but Kafka send fails: external systems do not receive the event.
- Kafka receives the record, but the database rolls back or publication state is not recorded: external systems observe an event that does not match committed state, or the event gets sent again.

The Spring Modulith Event Publication Registry helps track publications and supports recovery based on persistence configuration. It does not turn a standard database transaction and an independent Kafka send into a single shared atomic transaction. Kafka transactions have their own semantics and do not automatically encompass database transactions.

For high-reliability requirements, design the flow around publication persistence, controlled retries, and idempotent consumers; or use an outbox/CDC pattern suited to your architecture. Only use Kafka transactions when atomicity between Kafka operations is needed within the scope Kafka transactions support. Do not call the entire solution exactly-once if database or external side effects sit outside that transaction.

## 13. Error Handling and Failure Classification

Errors when sending records can happen at several stages:

| Stage | Example | How to Handle |
|---|---|---|
| Payload creation | Mapping failure, missing required fields | Fix event contract or mapper; do not retry indefinitely |
| Key/value serialization | Serializer does not support the data type | Fix serializer/schema and test with fixtures |
| Metadata resolution | Topic does not exist or broker metadata unavailable | Check topic/configuration; retry transient errors |
| Request sending | Timeout, network exception, broker unavailable | Retry according to policy and delivery timeout |
| Authorization | Invalid ACL or credentials | Fix permissions/secrets; avoid tight retry loops |
| Broker rejection | Record too large or quota exceeded | Adjust size/quotas or distribution strategy |
| Consumer decoding | Incompatible schema | Maintain compatible contracts or upgrade consumers |

Serialization errors typically occur as the producer prepares to send, before the broker persists the record. Transient network and broker errors can be retried; payload or authorization errors require fixing the root cause. Never catch all exceptions and treat the send as successful, as that can mark a publication complete when the message was never stored.

## 14. Record Size and Payload Limits

A record consists of key, value, and headers; total size must stay within producer, broker, topic, and consumer limits. Large payloads increase memory pressure, network cost, replication time, and the likelihood of message-size errors.

Recommended practices:

- Send only fields consumers need; do not send entire entity graphs.
- Avoid embedding large files or blobs directly in events; store objects in storage and send a reference with appropriate access controls.
- Align size limits across producers, brokers, and consumers.
- Monitor p95/p99 record sizes by event type.
- Check header count and header size; do not use headers as a secondary payload store.
- If compression is needed, evaluate CPU overhead, compatibility, and producer/broker compression settings.

Do not raise message size limits on the producer in isolation. Related limits on brokers and consumers must also be compatible, and changes can impact memory and latency across the entire cluster.

## 15. Record Security

Kafka records may be stored on brokers, replicated, kept per retention policies, and surfaced in operational tooling. Therefore, do not place secrets or unnecessary sensitive data into values or headers.

- Use TLS for producer-broker connections.
- Grant least-privilege publish ACLs per topic.
- Manage credentials via a secret manager or secure configuration mechanism.
- Scope consumer permissions by topic and environment.
- Encrypt or tokenize sensitive data when required by contract.
- Do not log payloads or credentials in logs or unhandled exceptions.
- Establish retention and data-handling processes aligned with organizational policy.

Headers can also be read by broker tooling and tracing. Do not treat headers as a confidential channel. For tenant routing, tenant ID is only metadata; consumers must still authenticate the producer and enforce tenant authorization before accessing data.

## 16. Testing Producer Records

Adapter tests should verify every field of the record, not merely assert that a send method was called.

| Case | What to Verify |
|---|---|
| Valid event | Topic, key, and value are mapped accurately |
| Aggregate with multiple events | Key remains stable per aggregate to support ordering |
| Unspecified partition | Partitioner can choose based on key/configuration |
| Header metadata | Event ID, event type, and schema version use correct encoding |
| Timestamp | Represents the intended time under the chosen convention |
| Payload serialization error | Not faked as a send success |
| Broker timeout | Failure is recorded and handled according to retry policy |
| Broker acknowledgment | Topic/partition/offset metadata is observed accurately |
| Resent event | Consumer idempotency prevents repeated business effects |
| Invalid topic mapping | Adapter rejects or reports an observable error |

In unit tests, you can mock `KafkaTemplate` and capture the `ProducerRecord` to inspect topic, key, partition, timestamp, value, and headers. In integration tests, use an embedded test Kafka broker or Testcontainers to verify serializers, partitioning, acknowledgments, and real consumers. Mocks cannot prove partitioner or broker behavior.

When testing asynchronous sends, await future completion using test synchronization mechanisms rather than arbitrary `Thread.sleep` calls. Tests must verify both success and exception branches so errors are not lost in unobserved callbacks.

## 17. Observability and Diagnostics

Monitor the producer at both application and broker levels:

- Count of successful/failed records sent by topic and event type.
- Send latency and timeout rate.
- Retry count, record size, and serialization error count.
- Message distribution across partitions and key hot spots.
- Count of records rejected by brokers due to authorization or size limits.
- Backlog of incomplete publications in the Event Publication Registry if the registry manages the send flow.

When a send succeeds, `RecordMetadata` provides topic, partition, offset, and timestamp useful for investigation. Logs should include the event ID, topic, normalized key if non-sensitive, partition, offset, attempt, and correlation/trace ID. Avoid using unbounded event IDs or customer IDs as metric labels due to high cardinality.

If many records pile onto one partition, review the key and partition count. If send latency rises, check broker availability, replication, buffer pressure, network, and acknowledgment policy. If errors spike immediately after a deployment, check serializers, schema versions, topic mappings, and ACLs.

## 18. Pre-Release Checklist for a Kafka Adapter

- [ ] Business modules publish application events independently of the Kafka client.
- [ ] The adapter maps event types/targets to explicitly configured topics.
- [ ] Keys are chosen based on ordering and load-distribution requirements.
- [ ] Partitions are not hardcoded without an operational reason.
- [ ] Timestamp and `occurredAt` have clearly distinguished meanings.
- [ ] Headers use consistent encoding, naming, and semantics.
- [ ] Key/value serializers are compatible with consumers and schemas.
- [ ] Payloads are small, stable, and free of unnecessary sensitive data.
- [ ] `acks`, idempotence, retries, and delivery timeout match requirements.
- [ ] Asynchronous send results are observed and errors are not swallowed.
- [ ] Event Publication Registry/outbox and consumer idempotency handle redelivery.
- [ ] Tests cover record mapping and Kafka integration.
- [ ] Metrics/logs cover latency, failures, partition skew, and publication backlog.
- [ ] TLS, ACLs, and secret management are configured per environment.

`ProducerRecord` is the handoff point between the application's event contract and Kafka's message model. Choosing the right topic, key, partition, timestamp, value, and headers enables brokers to route and consumers to process messages properly. Keeping record creation inside the adapter, combined with compatible serializers, explicit acknowledgments, controlled retries, and consumer idempotency, keeps the Kafka integration reliable without pulling Kafka into business modules.
