# Read, Transform, and Write Pipeline with Kafka Transactions

This hands-on lab builds an event streaming pipeline that reads records from an input topic, validates and transforms the data, writes results to output topics, and commits input offsets within the same Kafka transaction. When the pipeline fails mid-way, Kafka can abort both the output writes and the offset commit so a retry leaves no half-written results behind.

The lab uses orders as the example. Valid events are normalized and written to `orders.accepted`; invalid events are written to `orders.rejected` along with a reason. The consumer only advances offsets once the transaction containing the corresponding outputs is committed.

## 1. Expected Outcomes

After completing this lab, you will be able to:

- Design a keyed, partitioned read-transform-write pipeline.
- Distinguish business data errors from retriable infrastructure errors.
- Configure a transactional producer and an appropriate consumer.
- Atomically write output records and input offsets inside one transaction.
- Use `read_committed` so consumers read only committed data.
- Understand the roles of `transactional.id`, producer fencing, and consumer group generation.
- Test crashes before commit, send failures, rebalances, and restarts.
- Structure the same pipeline using both the plain Kafka client and Spring Kafka.

This pipeline provides exactly-once processing within the scope of Kafka read-process-write when configured and used properly. It does not automatically cover databases, HTTP APIs, email, or side effects outside Kafka.

## 2. Pipeline Architecture

~~~mermaid
flowchart LR
    P["Order producer"] --> R[("orders.raw")]
    R --> W["Order pipeline consumer"]
    W --> V{"Validate"}
    V -->|"Valid"| T["Normalize / enrich"]
    V -->|"Invalid"| D["Build rejection"]
    T --> A[("orders.accepted")]
    D --> X[("orders.rejected")]
    A --> C["Commit output + input offsets"]
    X --> C
    C --> G["Consumer group position"]
~~~

In a single processing cycle, the pipeline performs three sets of operations:

1. Poll a batch of records from `orders.raw`.
2. Send each result to `orders.accepted` or `orders.rejected`.
3. Send the next offset of each partition into the transaction, then commit the transaction.

If the commit succeeds, outputs and input offsets take effect together. If the transaction is aborted, outputs from that transaction are hidden from `read_committed` consumers, and input offsets are not committed by that transaction. The pipeline can re-read the batch.

Never call `consumer.commitSync()` separately for these offsets after the transaction. Doing so decouples offsets from outputs and breaks the atomicity guarantee this lab establishes.

## 3. Topic and Event Contract Design

### 3.1. Topics Used

| Topic | Role | Suggested cleanup policy |
|---|---|---|
| `orders.raw` | Inbound order events | `delete` per business retention |
| `orders.accepted` | Normalized valid orders | `delete` or `compact` depending on downstream needs |
| `orders.rejected` | Validation-failed events with reason | `delete` with retention sufficient for investigation |
| `orders.audit` (optional) | Pipeline business audit trail | `delete` or `compact` per contract |

Each topic has its own partitions. Use `orderId` as the record key so events for the same order route to the same partition within a topic, preserving per-key order inside that partition.

If ordering across topics is needed, Kafka provides no global ordering between `orders.accepted` and `orders.rejected`. Downstream consumers must rely on event IDs, aggregate versions, or business sequences to determine business order.

### 3.2. Inbound Event

Example JSON record on `orders.raw`:

~~~json
{
  "eventId": "evt-10001",
  "orderId": "order-9001",
  "customerId": "customer-42",
  "currency": "VND",
  "amount": 1250000,
  "items": [
    {"sku": "KB-01", "quantity": 1, "unitPrice": 900000},
    {"sku": "MS-02", "quantity": 1, "unitPrice": 350000}
  ],
  "occurredAt": "2026-11-20T09:30:00Z"
}
~~~

Minimum pipeline validations:

- `eventId`, `orderId`, and `customerId` are non-empty.
- `currency` is in the supported currency set.
- `amount` is greater than 0 and does not exceed business limits.
- `items` is non-empty; quantity and unit price are valid.
- Line-item sum matches `amount` per agreed rounding rules.

In real systems, use `BigDecimal` for money, schema versioning, and explicit contract validation. The example above uses integers to keep the lab simple.

### 3.3. Outbound Events

Valid events on `orders.accepted` can be normalized as follows:

~~~json
{
  "eventId": "evt-10001",
  "orderId": "order-9001",
  "customerId": "customer-42",
  "currency": "VND",
  "amount": 1250000,
  "status": "ACCEPTED",
  "processedAt": "2026-11-20T09:30:01Z",
  "pipelineVersion": "1"
}
~~~

Invalid events on `orders.rejected` retain information needed for investigation:

~~~json
{
  "eventId": "evt-10002",
  "orderId": "order-9002",
  "status": "REJECTED",
  "reasonCode": "INVALID_AMOUNT",
  "reason": "amount must be greater than zero",
  "originalPayload": "{...}",
  "pipelineVersion": "1"
}
~~~

Do not include unnecessary sensitive data in the rejected topic. Separate stable machine-readable `reasonCode` values from human-readable `reason` strings; avoid using raw exception messages directly as a long-term contract.

## 4. Create Topics for the Lab

On the lab cluster, create three topics with equal partition counts for easy key-distribution tracking:

~~~bash
kafka-topics.sh --bootstrap-server localhost:9092 --create --topic orders.raw --partitions 3 --replication-factor 1
kafka-topics.sh --bootstrap-server localhost:9092 --create --topic orders.accepted --partitions 3 --replication-factor 1
kafka-topics.sh --bootstrap-server localhost:9092 --create --topic orders.rejected --partitions 3 --replication-factor 1
~~~

Replication factor 1 is suitable only for a single-broker local cluster. In multi-broker clusters, pick RF based on durability targets, e.g., RF=3 and `min.insync.replicas=2` when enough brokers/failure domains exist.

Verify topics:

~~~bash
kafka-topics.sh --bootstrap-server localhost:9092 --describe --topic orders.raw
kafka-topics.sh --bootstrap-server localhost:9092 --describe --topic orders.accepted
kafka-topics.sh --bootstrap-server localhost:9092 --describe --topic orders.rejected
~~~

Keep output topic partition counts aligned with your partitioning strategy if the same `orderId` must keep mapping consistently. Increasing partition counts can change hash partitioning for new keys; do not treat keeping the same key on the same partition number after a partition count change as an invariant guarantee.

## 5. Configure Consumer and Producer

### 5.1. Consumer

Important properties:

~~~properties
bootstrap.servers=localhost:9092
group.id=orders-pipeline-v1
key.deserializer=org.apache.kafka.common.serialization.StringDeserializer
value.deserializer=org.apache.kafka.common.serialization.StringDeserializer
enable.auto.commit=false
auto.offset.reset=earliest
isolation.level=read_committed
max.poll.records=10
max.poll.interval.ms=300000
~~~

- `enable.auto.commit=false`: the application does not commit offsets independently of the transaction.
- `isolation.level=read_committed`: reads only records from committed transactions and skips aborted records.
- `group.id`: identifies the consumer group running the pipeline.
- `max.poll.records`: bounds batch record count to control processing duration.
- `max.poll.interval.ms`: must be large enough to cover batch processing and commit time.

`auto.offset.reset=earliest` applies only when the group has no valid committed offset yet. It is not a retry or recovery mechanism for arbitrary failures.

### 5.2. Transactional Producer

~~~properties
bootstrap.servers=localhost:9092
key.serializer=org.apache.kafka.common.serialization.StringSerializer
value.serializer=org.apache.kafka.common.serialization.StringSerializer
acks=all
enable.idempotence=true
transactional.id=orders-pipeline-instance-1
transaction.timeout.ms=60000
~~~

Call `initTransactions()` before processing records. `transactional.id` must be stable for a logical worker instance and unique across concurrently running workers. If two concurrent producers share the same ID, the newer producer can fence the older one. This protects against two instances writing under the same transaction identity.

When running multiple replicas, inject a distinct instance ID per replica, such as a StatefulSet ordinal or worker slot. Never hard-code the same `transactional.id` across all pods. When using Spring Kafka, configure a unique transaction ID prefix per instance.

`acks=all` and idempotence provide durability and eliminate duplicates from producer retries within a session; transactions extend atomicity across multiple records and consumer offsets. They do not replace one another.

## 6. Error Handling Rules

Not every error should be retried indefinitely.

| Error type | Example | Pipeline handling |
|---|---|---|
| Business error unfixable by retry | Missing order ID, negative amount, unsupported currency | Write to `orders.rejected` and commit input offset in the same transaction |
| Transient processing error | Enrich service temporarily unreachable, recoverable dependency failure | Abort transaction; do not commit input offset; retry with bounded backoff |
| Kafka send error | Broker unavailable, timeout, not enough replicas | Abort if transaction is still in a valid state; retry/restart per policy |
| Producer fenced | Duplicate `transactional.id` or old instance replaced | Stop the old producer; initialize proper instance identity |
| Schema/serialization error | Unparseable payload or incompatible schema | If identified as bad data, write rejected per policy; code/schema deployment bugs require stopping and alerting |
| Config/authorization error | ACL deny, TLS/SASL failure | Do not retry indefinitely; fix identity, certificate, or ACLs |

Key insight: a business-invalid record is still a processed record. Writing it to `orders.rejected` and committing its offset inside the transaction keeps the consumer from getting permanently stuck on that record. Conversely, when Kafka or a dependency experiences a transient fault, abort the transaction so input offsets do not advance and the batch can be reprocessed.

If a batch contains both valid records and business-invalid records, you can send each to `accepted`/`rejected` respectively within the same transaction. If an infrastructure error happens mid-batch, abort the entire transaction; the next poll will re-read the uncommitted input records.

## 7. Implementation with the Kafka Java Client

### 7.1. Initialize Consumer and Producer

The code illustrates one transaction per poll batch. `OrderTransformer` implements the lab's business logic; the transformer returns an output topic and JSON payload, or a rejected result if validation fails.

~~~java
Properties consumerProps = new Properties();
consumerProps.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
consumerProps.put(ConsumerConfig.GROUP_ID_CONFIG, "orders-pipeline-v1");
consumerProps.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG, StringDeserializer.class.getName());
consumerProps.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG, StringDeserializer.class.getName());
consumerProps.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");
consumerProps.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
consumerProps.put(ConsumerConfig.ISOLATION_LEVEL_CONFIG, "read_committed");
consumerProps.put(ConsumerConfig.MAX_POLL_RECORDS_CONFIG, "10");

Properties producerProps = new Properties();
producerProps.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
producerProps.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG, StringSerializer.class.getName());
producerProps.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG, StringSerializer.class.getName());
producerProps.put(ProducerConfig.ACKS_CONFIG, "all");
producerProps.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, "true");
producerProps.put(ProducerConfig.TRANSACTIONAL_ID_CONFIG, "orders-pipeline-instance-1");
producerProps.put(ProducerConfig.TRANSACTION_TIMEOUT_CONFIG, "60000");
~~~

~~~java
OrderTransformer transformer = new OrderTransformer(new ObjectMapper());
~~~

Upon client initialization, call `initTransactions` once before processing. Subscribe the consumer to `orders.raw`. Each poll batch is processed inside an independent transaction.

### 7.2. Process Batch and Commit Offsets in the Same Transaction

~~~java
try (KafkaConsumer<String, String> consumer =
             new KafkaConsumer<>(consumerProps);
     KafkaProducer<String, String> producer =
             new KafkaProducer<>(producerProps)) {

    producer.initTransactions();
    consumer.subscribe(List.of("orders.raw"));

    while (true) {
        ConsumerRecords<String, String> batch =
                consumer.poll(Duration.ofMillis(500));

        if (batch.isEmpty()) {
            continue;
        }

        try {
            producer.beginTransaction();

            Map<TopicPartition, OffsetAndMetadata> offsets =
                    new HashMap<>();

            for (TopicPartition partition : batch.partitions()) {
                List<ConsumerRecord<String, String>> partitionRecords =
                        batch.records(partition);

                for (ConsumerRecord<String, String> input : partitionRecords) {
                    OrderResult result = transformer.transform(input.value());

                    ProducerRecord<String, String> output =
                            new ProducerRecord<>(
                                    result.topic(),
                                    input.key(),
                                    result.payload());

                    input.headers().forEach(header ->
                            output.headers().add(header));

                    producer.send(output).get(2, TimeUnit.SECONDS);
                }

                ConsumerRecord<String, String> last =
                        partitionRecords.get(partitionRecords.size() - 1);

                offsets.put(partition,
                        new OffsetAndMetadata(last.offset() + 1));
            }

            producer.sendOffsetsToTransaction(
                    offsets,
                    consumer.groupMetadata());

            producer.commitTransaction();

        } catch (ProducerFencedException fenced) {
            // This instance has been replaced by another producer.
            // Stop the worker; do not keep using a fenced producer.
            throw fenced;

        } catch (Exception processingFailure) {
            try {
                producer.abortTransaction();
            } catch (Exception abortFailure) {
                processingFailure.addSuppressed(abortFailure);
                throw new IllegalStateException(
                        "Could not confirm abort status; worker restart required",
                        processingFailure);
            }

            if (processingFailure instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }

            throw new IllegalStateException(
                    "Batch aborted; retry or restart required per policy",
                    processingFailure);
        }
    }
}
~~~

Required imports include `org.apache.kafka.clients.consumer.*`, `org.apache.kafka.clients.producer.*`, `org.apache.kafka.common.TopicPartition`, `org.apache.kafka.common.errors.ProducerFencedException`, `java.time.Duration`, `java.time.Instant`, `java.util.*`, `java.util.concurrent.TimeUnit`, `com.fasterxml.jackson.core.JsonProcessingException`, and `com.fasterxml.jackson.databind.ObjectMapper`. Add Jackson Databind to the project.

`OrderResult` is an application data type, definable as a record on Java 16 and above:

~~~java
public record OrderResult(String topic, String payload) {}
~~~

On older Java versions, use an immutable class with `topic` and `payload` fields and their corresponding getters.

The transform function must always return one of the two designated topics:

- `orders.accepted` if the event is valid and normalized.
- `orders.rejected` if the event fails business validation.

Do not let unclassified parse/validation exceptions escape if policy dictates routing malformed payloads to the rejected topic. Conversely, transient dependency errors must be thrown so the transaction aborts rather than turning every failure into a rejected event.

### 7.3. Implement Transformation and Validation

Example DTOs using Java records (Java 16 and above):

~~~java
public record OrderInput(
        String eventId,
        String orderId,
        String customerId,
        String currency,
        long amount,
        List<OrderItem> items,
        Instant occurredAt) {}

public record OrderItem(String sku, int quantity, long unitPrice) {}

public record OrderOutput(
        String eventId,
        String orderId,
        String customerId,
        String currency,
        long amount,
        String status,
        Instant processedAt,
        String pipelineVersion) {}

public record RejectedOrder(
        String eventId,
        String orderId,
        String status,
        String reasonCode,
        String reason,
        String originalPayload,
        String pipelineVersion) {}
~~~

Sample transformer:

~~~java
public final class OrderTransformer {

    private final ObjectMapper mapper;

    public OrderTransformer(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public OrderResult transform(String payload) {
        if (payload == null || payload.isBlank()) {
            return rejected(null, null, "EMPTY_PAYLOAD",
                    "Empty payload", payload);
        }

        final OrderInput input;

        try {
            input = mapper.readValue(payload, OrderInput.class);
        } catch (JsonProcessingException malformedJson) {
            return rejected(null, null, "MALFORMED_JSON",
                    "Payload is not valid JSON", payload);
        }

        if (input == null) {
            return rejected(null, null, "EMPTY_EVENT",
                    "JSON payload does not contain an order object", payload);
        }

        String reasonCode = validate(input);
        if (reasonCode != null) {
            return rejected(input.eventId(), input.orderId(),
                    reasonCode, "Order failed business validation", payload);
        }

        OrderOutput output = new OrderOutput(
                input.eventId(),
                input.orderId(),
                input.customerId(),
                input.currency(),
                input.amount(),
                "ACCEPTED",
                Instant.now(),
                "1");

        try {
            return new OrderResult(
                    "orders.accepted",
                    mapper.writeValueAsString(output));
        } catch (JsonProcessingException serializationFailure) {
            throw new IllegalStateException(
                    "Cannot serialize accepted event", serializationFailure);
        }
    }

    private String validate(OrderInput input) {
        if (input.eventId() == null || input.eventId().isBlank()) {
            return "MISSING_EVENT_ID";
        }
        if (input.orderId() == null || input.orderId().isBlank()) {
            return "MISSING_ORDER_ID";
        }
        if (input.customerId() == null || input.customerId().isBlank()) {
            return "MISSING_CUSTOMER_ID";
        }
        if (input.currency() == null
                || !Set.of("VND", "USD").contains(input.currency())) {
            return "UNSUPPORTED_CURRENCY";
        }
        if (input.amount() <= 0) {
            return "INVALID_AMOUNT";
        }
        if (input.items() == null || input.items().isEmpty()) {
            return "EMPTY_ITEMS";
        }

        try {
            long total = 0;
            for (OrderItem item : input.items()) {
                if (item == null || item.sku() == null || item.sku().isBlank()
                        || item.quantity() <= 0 || item.unitPrice() < 0) {
                    return "INVALID_ITEM";
                }
                total = Math.addExact(total,
                        Math.multiplyExact((long) item.quantity(), item.unitPrice()));
            }
            if (total != input.amount()) {
                return "AMOUNT_MISMATCH";
            }
        } catch (ArithmeticException overflow) {
            return "AMOUNT_OVERFLOW";
        }

        return null;
    }

    private OrderResult rejected(
            String eventId,
            String orderId,
            String reasonCode,
            String reason,
            String originalPayload) {

        RejectedOrder rejected = new RejectedOrder(
                eventId,
                orderId,
                "REJECTED",
                reasonCode,
                reason,
                originalPayload,
                "1");

        try {
            return new OrderResult(
                    "orders.rejected",
                    mapper.writeValueAsString(rejected));
        } catch (JsonProcessingException serializationFailure) {
            throw new IllegalStateException(
                    "Cannot serialize rejected event", serializationFailure);
        }
    }
}
~~~

This code illustrates validation for the lab. In production, limit payload sizes stored in the rejected topic, redact sensitive data, define currency/rounding policies, and manage schema versions. JSON parse errors are classified as invalid data; output serialization errors or dependency failures are still thrown so the transaction rolls back.

If using Java 11 or earlier, replace records with immutable POJOs and getters. Add Jackson Databind along with the necessary DTO and `java.time` imports to the project.

### 7.4. Why Send Offsets Into the Transaction?

Suppose a batch reads offsets 10, 11, and 12 from partition 0. The next offset to commit is 13. If the batch reads from multiple partitions, a next offset is required for each partition:

~~~text
orders.raw-0: read 10, 11, 12 -> commit offset 13
orders.raw-1: read 20, 21     -> commit offset 22
orders.raw-2: read 7          -> commit offset 8
~~~

Kafka stores consumer group offsets per partition. `sendOffsetsToTransaction` includes these offsets in the same transaction as the output records. `consumer.groupMetadata()` supplies generation and member metadata so the broker can verify the consumer group is still in a valid generation. If partitions were revoked and old metadata is stale, the transaction cannot arbitrarily commit offsets belonging to a previous owner.

Do not use the last read offset without adding 1: the committed offset represents the next record position to read, not the offset of the last processed record.

### 7.5. Transaction Boundaries and Limitations

A single transaction can include multiple output records and offsets for multiple input partitions. Commit only after every record in the batch has been transformed and sent successfully.

If a send fails:

- Do not commit batch offsets.
- Abort the transaction if the producer is still in an abortable state.
- Do not re-write outputs outside the transaction.
- Retry the batch after backoff or let a supervisor restart the worker.

If a producer is fenced, it has lost ownership of the transactional ID. Do not continue the loop with that instance. Start a new producer with proper identity after confirming the old instance has stopped.

For commit timeouts or coordinator errors, transaction status may need resolution according to the protocol. Never manually commit offsets to patch over an uncertain state; close/recreate the producer per client guidelines and inspect the transaction coordinator before continuing.

Kafka's exactly-once applies to output records and consumer offsets included inside the Kafka transaction. If transformations call a database, REST API, send email, or write to a filesystem, those side effects do not automatically roll back with the Kafka transaction. Use outbox/inbox, idempotency keys, or external system transaction boundaries to handle those cases.

## 8. Implementation with Spring Kafka

Spring Kafka allows the listener container to manage transactions. When the listener completes successfully, the container sends record/batch offsets into the Kafka transaction and commits. Any `KafkaTemplate` sharing the same `ProducerFactory` participates in the active transaction.

### 8.1. Configure Producer Factory and Transaction Manager

Example Java configuration:

~~~java
@Bean
DefaultKafkaProducerFactory<String, String> ordersProducerFactory(
        KafkaProperties kafkaProperties,
        Environment environment) {

    Map<String, Object> props =
            kafkaProperties.buildProducerProperties();

    props.put(ProducerConfig.ACKS_CONFIG, "all");
    props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true);

    DefaultKafkaProducerFactory<String, String> factory =
            new DefaultKafkaProducerFactory<>(props);

    String instanceId = environment.getRequiredProperty("app.instance-id");
    factory.setTransactionIdPrefix("orders-pipeline-" + instanceId + "-");
    return factory;
}

@Bean
KafkaTemplate<String, String> ordersKafkaTemplate(
        ProducerFactory<String, String> ordersProducerFactory) {
    return new KafkaTemplate<>(ordersProducerFactory);
}

@Bean
KafkaTransactionManager<String, String> ordersKafkaTransactionManager(
        ProducerFactory<String, String> ordersProducerFactory) {
    return new KafkaTransactionManager<>(ordersProducerFactory);
}
~~~

`app.instance-id` must differ across concurrently running instances. Spring Kafka combines the prefix with a suffix to form the producer transactional ID. Every `KafkaTemplate` used inside the listener must obtain its producer from the same `ProducerFactory` managed by the transaction manager.

For example, configure `app.instance-id` as `worker-1` on the first replica and `worker-2` on the second replica. Never assign the same value to two concurrently active instances.

### 8.2. Configure the Listener Container

~~~java
@Bean
ConcurrentKafkaListenerContainerFactory<String, String>
ordersTransactionalListenerFactory(
        ConsumerFactory<String, String> consumerFactory,
        KafkaTransactionManager<String, String> ordersKafkaTransactionManager) {

    ConcurrentKafkaListenerContainerFactory<String, String> factory =
            new ConcurrentKafkaListenerContainerFactory<>();

    factory.setConsumerFactory(consumerFactory);
    factory.getContainerProperties()
            .setKafkaAwareTransactionManager(ordersKafkaTransactionManager);

    return factory;
}
~~~

Minimum required consumer factory settings:

~~~properties
enable.auto.commit=false
isolation.level=read_committed
group.id=orders-pipeline-v1
~~~

With a transactional listener, the container begins a transaction before invoking the listener. If the listener completes normally, offsets are sent into the transaction and committed. If the listener throws an exception, the transaction rolls back and the input offset is not committed by that transaction.

Configuration APIs may vary slightly across Spring Kafka versions. Verify against the exact dependency version you are using; the example above uses the listener container API with `KafkaAwareTransactionManager`.

### 8.3. Read, Transform, and Write Listener

~~~java
@Component
class OrderPipelineListener {

    private final KafkaTemplate<String, String> kafkaTemplate;
    private final OrderTransformer transformer;

    OrderPipelineListener(
            KafkaTemplate<String, String> kafkaTemplate,
            OrderTransformer transformer) {
        this.kafkaTemplate = kafkaTemplate;
        this.transformer = transformer;
    }

    @KafkaListener(
            topics = "orders.raw",
            groupId = "orders-pipeline-v1",
            containerFactory = "ordersTransactionalListenerFactory")
    public void process(ConsumerRecord<String, String> input)
            throws Exception {

        OrderResult result = transformer.transform(input.value());

        kafkaTemplate.send(
                result.topic(),
                input.key(),
                result.payload()).get(10, TimeUnit.SECONDS);
    }
}
~~~

In this example, `send` is awaited to completion so publish failures propagate back to the listener. If the transformer returns a rejected result, the listener still sends the record to `orders.rejected` and returns normally; the container commits the rejected record together with the input offset.

If a dependency fails transiently, the transformer throws an exception. The container rolls back the transaction; the input record will be redelivered according to the configured rollback/recovery mechanism. Never catch and swallow the exception if you want the transaction to roll back.

### 8.4. Retry and Dead-Letter Handling in Spring Kafka

Retry configuration must distinguish transient faults from unrecoverable errors:

- Transient faults: roll back the transaction and retry with bounded backoff.
- Business data errors: send to `orders.rejected` inside the listener transaction and return.
- Code/schema or authorization errors: stop or alert per policy; avoid infinite retries.
- After exhausting max retries: apply an explicitly designed recovery/DLT policy.

If using `DefaultAfterRollbackProcessor` to recover records to a DLT, decide whether the DLT send runs inside a new transaction, how recovered offsets are committed, and how record loss is avoided. Configure transaction/recovery options according to your Spring Kafka version. Never assume every `DeadLetterPublishingRecoverer` automatically shares the exact transactional semantics of the listener.

Do not combine a transactional listener with manual offset commit commands. Let the container manage the listener's offsets.

## 9. Run the Lab End-to-End

### 9.1. Prepare the Environment

Prerequisites:

- A running lab Kafka cluster reachable at `localhost:9092`.
- Three topics: `orders.raw`, `orders.accepted`, and `orders.rejected`.
- A Java project with Kafka clients or Spring Kafka compatible with the broker.
- Kafka Java client, Jackson Databind; if implementing with Spring, add Spring Kafka (using the version managed by the Spring Boot BOM).
- Jackson Databind if using the JSON transformer above.
- A unique instance ID for each running worker.

If using a secured cluster, update the bootstrap servers and add security properties for producers/consumers. Never use a superuser principal for the application; grant read permissions on `orders.raw`, write permissions on `orders.accepted`/`orders.rejected`, and the required transactional ID permissions.

### 9.2. Produce a Valid Event

Run the console producer with `:` as the key separator:

~~~bash
kafka-console-producer.sh --bootstrap-server localhost:9092 --topic orders.raw --property parse.key=true --property key.separator=:
~~~

Enter one line:

~~~text
order-9001:{"eventId":"evt-10001","orderId":"order-9001","customerId":"customer-42","currency":"VND","amount":1250000,"items":[{"sku":"KB-01","quantity":1,"unitPrice":900000},{"sku":"MS-02","quantity":1,"unitPrice":350000}],"occurredAt":"2026-11-20T09:30:00Z"}
~~~

Key `order-9001` helps the partitioner route events for the same order to the same partition. Application producers must uphold this contract; if the key is empty or differs from `orderId`, per-aggregate ordering may break.

### 9.3. Produce an Invalid Event

Send an event with `amount` equal to 0 or whose item total mismatches `amount`:

~~~text
order-9002:{"eventId":"evt-10002","orderId":"order-9002","customerId":"customer-42","currency":"VND","amount":0,"items":[{"sku":"KB-01","quantity":1,"unitPrice":900000}],"occurredAt":"2026-11-20T09:31:00Z"}
~~~

The transformer should produce a rejected event with the appropriate `reasonCode`. The input offset is committed only when the rejected output commits inside the transaction.

### 9.4. Start the Pipeline and Read Results

Start either the native Java worker or the Spring Kafka worker. Use consumer group `orders-pipeline-v1` and a unique transactional ID/prefix for the instance.

Read the accepted topic:

~~~bash
kafka-console-consumer.sh --bootstrap-server localhost:9092 --topic orders.accepted --from-beginning --property print.key=true --consumer-property isolation.level=read_committed
~~~

Read the rejected topic:

~~~bash
kafka-console-consumer.sh --bootstrap-server localhost:9092 --topic orders.rejected --from-beginning --property print.key=true --consumer-property isolation.level=read_committed
~~~

Inspect key, `eventId`, `status`, `pipelineVersion`, and `reasonCode`. The accepted topic should not contain records for rejected orders; each input event should produce exactly one outcome according to the contract.

### 9.5. Inspect Consumer Group Offsets

Use the following command to view group status:

~~~bash
kafka-consumer-groups.sh --bootstrap-server localhost:9092 --describe --group orders-pipeline-v1
~~~

Compare `CURRENT-OFFSET`, `LOG-END-OFFSET`, and `LAG` for each partition. Offsets advance only after the transaction containing the corresponding outputs commits. Lag may temporarily appear while a transaction is open or the consumer is processing a batch.

### 9.6. Simulate a Crash Before Commit

In the lab environment, insert a test hook after the producer finishes sending outputs but before `sendOffsetsToTransaction`/`commitTransaction`. Log a marker so you know the worker reached that point, then kill the process abruptly.

Expected results:

1. Because the transaction did not commit, outputs are not visible to `read_committed` consumers.
2. The consumer group offset was not committed by that transaction.
3. Restart the worker with the same `transactional.id` for the logical instance.
4. `initTransactions` completes resolution of the unfinished prior transaction per protocol.
5. The worker re-reads the input records and processes them in a new transaction.
6. After commit succeeds, downstream `read_committed` consumers see one outcome for the input event.

Never use the same `transactional.id` for two concurrently running processes. If you start a new instance while the old instance is still alive, the new producer fences the old one; that is expected behavior, though it should be observed intentionally in the lab.

### 9.7. Simulate a Dependency Failure

Temporarily make the transformer throw an exception for a selected event before sending output. Verify the transaction rolls back and the input offset does not advance. Restore the dependency and restart/retry the worker; the event should be reprocessed.

Do not convert dependency errors into rejected events. The rejected topic is for data violating the business contract, not a catch-all sink for operational failures.

## 10. Test Matrix and Acceptance Criteria

Run each case on a dedicated lab cluster, saving output topics, consumer group offsets, and worker logs.

| ID | Scenario | Expected outcome |
|---|---|---|
| TX-01 | Valid event | Exactly one accepted event; input offset advances |
| TX-02 | Business validation failure | Exactly one rejected event; input offset advances |
| TX-03 | Malformed JSON | Rejected event with `reasonCode` `MALFORMED_JSON`; input offset advances |
| TX-04 | Transient exception before send | Transaction rolls back; input offset does not advance |
| TX-05 | Output send fails | No committed output; input offset does not advance |
| TX-06 | Crash after send but before commit | `read_committed` sees no output from the incomplete transaction; offset uncommitted |
| TX-07 | Restart with same `transactional.id` after crash | Input is reprocessed; only one committed outcome is observed |
| TX-08 | New producer uses same `transactional.id` while old producer is alive | Old producer is fenced and cannot continue writing |
| TX-09 | Rebalance mid-batch | Stale group metadata cannot commit offsets for the new generation; worker handles rollback/recovery |
| TX-10 | Downstream uses `read_committed` | Reads only outputs from committed transactions |
| TX-11 | Downstream uses `read_uncommitted` in lab | May observe uncommitted or aborted transaction records; illustrates isolation differences |
| TX-12 | Crash after successful commit | Input offset has advanced; restart does not reprocess the committed batch |

Acceptance criteria:

- Every input record is classified as accepted or rejected per the business contract.
- Outputs and input offsets never diverge on transaction commit/abort.
- No downstream `read_committed` consumer observes outputs from an aborted transaction.
- Rebalances and producer fencing never allow an old consumer owner to commit offsets.
- Worker restarts produce no duplicate committed outputs for the same input within the Kafka pipeline scope.
- Logs capture enough context to trace transactions, partitions, offsets, and `eventId` without leaking sensitive payloads.

To verify accurately, use a test consumer with a dedicated group and `isolation.level=read_committed`. Avoid reading outputs with a tool defaulting to `read_uncommitted` and mistakenly concluding that aborted records were successfully published.

## 11. Pipeline Tuning and Operations

### 11.1. Batch Size and Processing Duration

One transaction per poll batch reduces overhead compared to one transaction per record, but overly large batches lengthen open transaction duration and increase how much work must be retried on abort.

Tune together:

- `max.poll.records`: maximum records returned in one poll.
- `max.poll.interval.ms`: maximum allowed time between consecutive polls.
- `transaction.timeout.ms`: how long the broker allows a transaction to remain open before timing out.
- `max.block.ms` and `request.timeout.ms`: client wait bounds for metadata/buffers/requests.
- Partition count and concurrency: determine consumer group parallelism.

Batch processing time plus send/commit duration must stay well below `max.poll.interval.ms` with adequate headroom. `transaction.timeout.ms` must cover the batch without exceeding the broker's `transaction.max.timeout.ms`. If external processing outside Kafka takes too long, decouple that step or use an idempotent asynchronous workflow instead of holding a transaction open.

### 11.2. Throughput and Transaction Size

- Increase partitions when higher parallelism is needed, after re-evaluating key distribution and ordering.
- Choose `max.poll.records` based on payload size, transform duration, and transaction latency.
- Use appropriate producer batching/compression to reduce network overhead.
- Monitor buffer exhaustion, request latency, and broker throttling.
- Avoid overly large transactions; large transactions increase memory, coordinator work, and recovery time.
- Bound the number of output records per input event and the size of rejected payloads.

### 11.3. Consumer Visibility and Last Stable Offset

A `read_committed` consumer reads only up to the Last Stable Offset (LSO), the boundary of stable data preceding any open transactions. A long-running transaction can prevent records appended afterward from becoming visible to `read_committed` consumers even though they are already in the log.

Therefore, monitor transaction duration and timeouts, and never let workers hold transactions open while waiting on slow dependencies. This is a common reason downstream lag climbs even while brokers continue accepting produce traffic.

### 11.4. Metrics and Logs to Monitor

| Category | Signals |
|---|---|
| Consumer | Per-partition lag, poll interval, rebalance count, records consumed |
| Producer | Send latency, record errors, buffer wait, request retries |
| Transaction | Commit latency, abort count, transaction timeouts, fencing errors |
| Broker | Under-replicated partitions, request queues, disk/network throughput |
| Pipeline | Accepted/rejected rates, validation `reasonCode`, processing duration |
| Reliability | Restart count, retry count, batch replay count, DLQ/rejected growth |

Exact JMX metric names depend on the Kafka/client version and exporter setup. Verify real metrics exposed in your running release, then set alerts aligned with pipeline SLOs.

## 12. Common Errors and Resolutions

| Symptom | Cause | Resolution |
|---|---|---|
| Producer starts but transaction fails | `initTransactions` not called or invalid transactional ID | Call `initTransactions` once before processing; check broker transaction config |
| `ProducerFencedException` | Two instances using the same `transactional.id` | Ensure unique IDs across running instances; stop the old instance |
| Transaction timeout | Large batch or slow dependency | Reduce batch size, optimize transforms, adjust timeout within broker limits |
| Consumer lag grows while transaction is open | LSO held back by a long-running transaction | Shorten transaction duration; find stalled workers |
| Output exists but input offset did not advance | Output written outside transaction or offset committed independently | Include both outputs and offsets in the same transaction |
| Input offset advances but output is missing | Offset committed separately before output | Remove manual commits; use `sendOffsetsToTransaction` or transactional container |
| Transactions abort repeatedly | ACLs, producer fencing, rebalances, or send errors | Check root cause; inspect group generation and transactional ID permissions |
| Consumer reads uncommitted records | `isolation.level` is `read_uncommitted` | Set `read_committed` for consumers that must see only committed data |
| Downstream consumer does not see outputs immediately | Transaction not yet committed or LSO blocked | Check transaction coordinator, commit latency, and open transactions |
| Duplicates in database/API | Side effects outside Kafka transaction | Use idempotency keys, inbox/outbox, or target-system transactions |

## 13. Limitations and Design Principles

1. Input topics, output topics, and consumer group offsets must belong to the same Kafka cluster for a Kafka transaction to commit outputs and offsets atomically. Kafka transactions do not span two independent clusters.
2. Exactly-once here refers to read-process-write inside Kafka. Databases, REST APIs, email, and filesystems do not automatically participate in Kafka transactions.
   An idempotent producer prevents duplicate retries at the producer protocol level; it does not deduplicate two input records at different offsets carrying the same `eventId`. When business logic requires deduplication, define a stable `eventId` and implement inbox/idempotency at the consumer or target system.
3. Ordering is guaranteed only within a single partition. Maintain consistent keys and partitioning contracts; do not assume global order across multiple partitions or multiple output topics.
4. Downstream consumers need `read_committed` if they must not observe records from uncommitted or aborted transactions.
5. `transactional.id` must be unique among concurrent producer instances; producer fencing is the mechanism enforcing ownership.
6. Transaction timeout, max poll interval, and processing duration must be designed together.
7. The rejected topic is not a dumping ground for every error. Reserve it for records violating the contract; infrastructure errors require retry/rollback and configuration errors require alerts.

## 14. Completion Checklist

- [ ] Created `orders.raw`, `orders.accepted`, and `orders.rejected`.
- [ ] Inbound producer uses `orderId` as the key.
- [ ] Consumer disables auto commit and uses `read_committed`.
- [ ] Producer enables idempotence, `acks=all`, and a distinct `transactional.id`.
- [ ] Calls `initTransactions` before processing batches.
- [ ] Each batch has explicit `beginTransaction` and commit/abort handling.
- [ ] Accepted/rejected outputs are sent within the transaction.
- [ ] Next offset for each partition is computed accurately as last offset + 1.
- [ ] Calls `sendOffsetsToTransaction` with `consumer.groupMetadata()`.
- [ ] Never calls `commitSync`/`commitAsync` for the same input offsets.
- [ ] Spring Kafka listener container and `KafkaTemplate` share the same `ProducerFactory`.
- [ ] Business errors write to rejected; transient errors trigger rollback.
- [ ] Crash before commit and restart have been tested.
- [ ] Producer fencing and rebalances have been tested.
- [ ] Downstream `read_committed` sees only committed transactions.
- [ ] Metrics, logs, retries, and rejected rates are monitored.
- [ ] External side effects have appropriate idempotency/outbox/inbox protections.

A transactional read-transform-write pipeline binds output records and input offsets together in a single atomic Kafka commit. When processing succeeds, the consumer group advances alongside the outputs; when a transaction aborts, outputs remain hidden from `read_committed` consumers and inputs can be reprocessed. Achieving these semantics requires disabling auto commit, using a transactional producer with a unique ID, sending offsets via `sendOffsetsToTransaction` or letting a Spring Kafka transactional listener container manage them, and testing crash, rebalance, and fencing scenarios.
