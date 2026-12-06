# enable.idempotence, producer ID, and sequence number

A Kafka producer may have to resend a Produce request when the broker has already written the record but the acknowledgement was lost in transit. If the resend is treated as a brand-new request, the same record can be appended a second time. The idempotent producer solves this retry scenario by attaching a producer identity and sequence numbers to record batches so the broker can recognize duplicate sends.

Three components to understand are:

- **enable.idempotence:** enables idempotent sending on the producer.
- **Producer ID (PID) and producer epoch:** identify the producer session and producer generation.
- **Sequence number:** numbers records per producer and per partition so the broker detects duplicates or out-of-order requests.

This mechanism improves send reliability during retries. It does not by itself guarantee a business event appears only once across application restarts, multiple independent producers, or external systems outside Kafka.

## 1. The duplicate problem during producer retries

Suppose the application sends an `OrderPaid` event to topic `orders`:

1. Producer sends a Produce request to the partition leader.
2. Broker appends the record to the partition log.
3. Broker sends an acknowledgement back to the producer.
4. The network connection drops before the producer receives the acknowledgement.
5. The producer does not know whether the broker wrote successfully and must retry.

If the broker appends the retried request as a new record, the log can contain two identical entries. The application saw a timeout error, yet the first record was actually written.

~~~mermaid
sequenceDiagram
    participant P as Idempotent producer
    participant B as Partition leader

    P->>B: Produce batch (PID, epoch, sequence)
    B->>B: Append batch
    B--xP: Acknowledgement lost
    P->>B: Retry same batch, same sequence
    B->>B: Check producer state
    B-->>P: Recognize duplicate, return appropriate result
~~~

If the producer resends the same batch with the same identity and sequence, the broker can recognize that request as a retry of already-appended data. The broker does not append another copy for a sequence that has already been accepted.

This is the problem the idempotent producer solves. It does not rely on comparing key/value contents to guess whether two records are identical.

## 2. What is idempotence?

An idempotent operation can be executed again without changing the outcome achieved after the first execution. In a Kafka producer, this means internal retries of the same send do not create duplicate entries in the partition log.

The producer achieves this by attaching protocol metadata to record batches:

- PID identifies the producer.
- Epoch identifies the producer's generation.
- Sequence number identifies the batch/record position in the producer's send stream to a partition.

The broker uses that metadata to validate requests before appending. If the sequence was already recorded, the broker knows it is a duplicate; if the sequence is out of order, the broker can reject the request.

Idempotence applies per producer and per partition. Two independent producers sending the same JSON with the same key are still two separate senders and can produce two records. Kafka does not automatically know those two payloads represent the same business transaction.

## 3. Producer ID (PID) and producer epoch

### 3.1. How is a Producer ID assigned?

The Producer ID is an internal identifier assigned by Kafka to the producer. When initializing idempotent state, the producer communicates with the broker using the InitProducerId protocol. The broker issues a PID to identify the producer during sending.

PID is not:

- `client.id` set by operators in configuration.
- `group.id` of a consumer.
- The record's key.
- A business event ID.
- A partition offset.

PID is managed internally by the Kafka client. Normal applications do not generate PIDs themselves or embed PIDs into payloads.

### 3.2. Epoch represents the producer generation

The producer epoch is a generation number tied to the PID. It helps the broker recognize when an older producer generation has been superseded or no longer has write authority in certain producer-coordination scenarios.

This is especially important for transactional producers. When a new producer initializes with the same `transactional.id`, the broker can bump the epoch and fence the old producer using that same logical identity. The old producer is then prevented from continuing to write as the active owner.

To visualize:

| Component | Role |
|---|---|
| Producer ID | Identifies the producer at the protocol layer |
| Producer epoch | Distinguishes producer generations |
| `transactional.id` | Stable logical identifier configured by the application for a transactional producer |
| `client.id` | Label for logs, metrics, and observability |

You do not need to configure `transactional.id` just to enable idempotence. A regular idempotent producer still uses a broker-assigned PID, without multi-partition transaction semantics or transactional-ID fencing like a transactional producer.

### 3.3. What happens when a producer restarts?

For an idempotent producer without `transactional.id`, a new instance normally receives a new PID. Sequence numbers start a new sequence under the new PID. If the application explicitly resends the same business event after restarting, the broker treats it as a new send because the PID/sequence differs.

A transactional producer with a stable `transactional.id` can recover its logical identity and bump the epoch to fence the old instance. However, fencing does not deduplicate an event that the application actively sends again in a new transaction. An event ID or business-layer idempotency mechanism is still required to prevent duplicates across restarts.

## 4. How are sequence numbers used?

A sequence number is an internal ordinal attached by the producer to records sent to a partition. Sequences are tracked per combination of producer identity and partition, not as a single global counter for an entire topic or cluster.

Example of a producer with PID 7001 sending to two partitions:

| Partition | Illustrative sequence numbers |
|---|---|
| orders-0 | 0, 1, 2, 3, 4 |
| orders-1 | 0, 1, 2 |
| payments-0 | 0, 1 |

Each partition has its own sequence. Having sequence 4 on `orders-0` does not mean `orders-1` must use sequence 5.

The producer sends batches containing the corresponding sequences. The broker maintains per-partition producer state to determine the next valid sequence and recognize previously written batches.

### 4.1. Retries reuse the sequence

Suppose a producer sends batches to `orders-0`:

| Send attempt | PID | Epoch | Batch sequence | Outcome |
|---|---:|---:|---:|---|
| Initial send | 7001 | 0 | 10–12 | Broker appends |
| Retry due to lost acknowledgement | 7001 | 0 | 10–12 | Broker recognizes batch already written |
| Next batch | 7001 | 0 | 13–14 | Broker appends new records |

The crucial point is that a retry of the same batch keeps the same sequence. If the producer renumbered the retried batch with a new sequence, the broker could not recognize it as the earlier send.

### 4.2. Sequence is not offset

Sequence number and offset have different meanings:

| Criterion | Sequence number | Partition offset |
|---|---|---|
| Used to | Identify send order of one producer | Locate a record in a partition log |
| Scope | One PID/epoch on one partition | One partition |
| Managed by | Generated by producer, validated by broker | Assigned by broker on append |
| Shared across producers? | No | Yes; all records in a partition share the same offset space |
| Directly used by apps? | Typically no | Yes; consumers read and commit offsets |

If two different producers write to the same partition, each producer has its own sequences while records from both receive offsets in the same partition log.

## 5. How does the broker detect duplicates and out-of-order writes?

The broker checks the batch's PID, epoch, and sequence before appending. For each partition, the broker maintains the producer state needed to know the latest accepted sequence and validate the next request.

There are three basic cases:

1. **Valid new sequence:** the next batch in order; the broker can append it.
2. **Previously accepted sequence:** the broker recognizes a retry/duplicate and does not append another copy.
3. **Invalid or out-of-order sequence:** the broker returns an appropriate protocol error, such as out-of-order sequence or invalid producer epoch.

The broker does not deduplicate by reading and comparing full JSON payloads. If the application calls `send()` twice for the same event and the two calls get different sequences, the broker treats them as two new records.

This explains why idempotence protects retries managed by the producer client, whereas duplicates from application logic must be handled separately.

## 6. Configuring enable.idempotence

Explicit configuration example for a Kafka Java producer:

~~~properties
bootstrap.servers=kafka-1:9092,kafka-2:9092,kafka-3:9092
key.serializer=org.apache.kafka.common.serialization.StringSerializer
value.serializer=org.apache.kafka.common.serialization.StringSerializer
client.id=orders-producer
enable.idempotence=true
acks=all
retries=10
max.in.flight.requests.per.connection=5
~~~

Related properties:

| Property | Role | Requirement when idempotence is enabled |
|---|---|---|
| `enable.idempotence` | Enables PID/sequence and retry deduplication | Set `true` |
| `acks` | Acknowledgement level | Must be `all` |
| `retries` | Number of producer retries on retriable errors | Must be greater than 0 |
| `max.in.flight.requests.per.connection` | Unacknowledged requests per connection | No greater than 5 |

In modern Kafka clients, idempotence is enabled by default when related settings are compatible; older versions may have different defaults. Declaring it explicitly makes configuration and application intent easier to audit.

If you enable idempotence while setting `acks` to something other than `all`, `retries=0`, or `max.in.flight.requests.per.connection` above the limit, the producer can reject the configuration on startup. Check the documentation of the `kafka-clients` version in use.

### 6.1. Why is max.in.flight.requests.per.connection capped?

A producer can send multiple requests before waiting for earlier responses, which boosts throughput. However, if an earlier request fails and needs a retry while a later request already succeeded, ordering can become complicated.

The idempotent producer uses sequence numbers and broker-side validation to preserve correctness within Kafka's supported bounds. In modern clients, up to 5 uncompleted requests per connection are supported when idempotence is enabled.

Do not push this setting past the limit just to force throughput. Measure batching, linger, compression, partition distribution, and network before changing settings.

## 7. Java producer example with idempotence enabled

The example below uses `StringSerializer`, `acks=all`, and idempotence. The application creates one producer and reuses it rather than creating a new one per record.

~~~java
import java.util.Properties;

import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.serialization.StringSerializer;

public class IdempotentOrderProducer {

    public static void main(String[] args) {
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

        props.put(ProducerConfig.CLIENT_ID_CONFIG, "orders-producer");
        props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true);
        props.put(ProducerConfig.ACKS_CONFIG, "all");
        props.put(ProducerConfig.RETRIES_CONFIG, 10);
        props.put(
            ProducerConfig.MAX_IN_FLIGHT_REQUESTS_PER_CONNECTION,
            5
        );

        try (KafkaProducer<String, String> producer =
                 new KafkaProducer<>(props)) {

            ProducerRecord<String, String> record =
                new ProducerRecord<>(
                    "orders",
                    "order-123",
                    """
                    {
                      "eventId": "evt-1001",
                      "eventType": "OrderPaid",
                      "orderId": "order-123"
                    }
                    """
                );

            producer.send(record, (metadata, exception) -> {
                if (exception != null) {
                    System.err.println(
                        "Send failed: " + exception.getMessage()
                    );
                    return;
                }

                System.out.printf(
                    "topic=%s partition=%d offset=%d%n",
                    metadata.topic(),
                    metadata.partition(),
                    metadata.offset()
                );
            });

            producer.flush();
        }
    }
}
~~~

Key points to note:

- `eventId` in the JSON is an application-generated business identifier; it is distinct from Kafka's internal PID and sequence number.
- The producer keeps the same PID/sequence across internal protocol retries.
- `flush()` waits for pending sends to complete before closing in this short example.
- In long-running services, create the producer during application lifecycle and reuse it; do not flush after every record.
- `retries=10` is an illustrative value. Total delivery time is still bounded by `delivery.timeout.ms`.

## 8. How does idempotence differ from a transactional producer?

Idempotent producers and transactional producers are related, yet address different scopes.

| Mechanism | Primary guarantee | Required configuration |
|---|---|---|
| Idempotent producer | Internal retries do not duplicate a resent batch | `enable.idempotence=true` |
| Transactional producer | Groups multiple Kafka operations to commit or abort atomically; supports producer generation fencing | `transactional.id`, `initTransactions()`, begin/commit/abort |
| Idempotent consumer/business logic | Same business event processed repeatedly without repeating side effects | Event ID, unique constraint, or idempotency key |

Simply enabling idempotence does not require `transactional.id`. If you need atomic writes across multiple partitions or need to combine reading offsets with writing output in Kafka, consider Kafka transactions.

Example initializing a transactional producer:

~~~java
props.put(
    ProducerConfig.TRANSACTIONAL_ID_CONFIG,
    "orders-publisher-instance-1"
);

KafkaProducer<String, String> producer =
    new KafkaProducer<>(props);

producer.initTransactions();

try {
    producer.beginTransaction();

    producer.send(orderRecord);
    producer.send(auditRecord);

    producer.commitTransaction();
} catch (Exception exception) {
    producer.abortTransaction();
    throw exception;
}
~~~

This is an abridged illustrative example; real applications must handle transaction exceptions, timeouts, fencing, and producer lifecycle according to the exact client version.

`transactional.id` must be managed intentionally:

- Concurrent instances need distinct transactional IDs if they are independent logical producers.
- When an instance restarts to replace the same logical producer, reusing that ID fences the old instance via a new epoch.
- Two independent instances must not accidentally share a transactional ID, because the new instance will revoke the old instance's write permission.
- Consumers wishing to read only committed transaction data must use `isolation.level=read_committed`.

Kafka transactions do not automatically span relational databases or HTTP services. If a database write and a Kafka send must be atomic together, design an outbox or corresponding coordination mechanism.

## 9. What an idempotent producer guarantees vs. does not guarantee

| Scenario | Handled by idempotence? | Explanation |
|---|---|---|
| Broker appended batch but response was lost; producer retries same batch | Yes | Same PID/epoch/sequence lets broker recognize duplicate |
| Request retried due to network error within same producer session | Yes, within supported retry mechanism | Client preserves matching send metadata |
| Application calls `send()` twice for the same payload | No | Two calls produce two records with different sequences |
| Application restarts and resends old event with a new PID | Not automatically | New PID starts a new sequence stream |
| Two independent services emit the same event | No | Each producer has its own identity and sequences |
| Consumer executes side effects twice | No | Requires idempotent consumer or event ID |
| Writes to multiple partitions must commit atomically | Not by idempotence alone | Requires a transactional producer |
| Writing to Kafka and a database in one transaction | No | Kafka transactions do not encompass ordinary database transactions |

Therefore, a business system usually combines multiple layers:

1. Producer idempotence to handle protocol retries.
2. Stable event IDs to identify business events.
3. Transactional outbox so events are not lost between database commit and publish.
4. Consumer idempotency to protect side effects when records are replayed.
5. Kafka transactions when atomicity across operations inside Kafka is needed.

## 10. Ordering and multiple partitions

Sequence numbers are managed separately per producer and per partition. They do not create a global order across partitions.

If a producer sends events with the same `orderId` to the same partition, Kafka can maintain the append order of those events in that partition. Idempotence prevents retries from scrambling order under supported configuration conditions.

If records are distributed to different partitions, sequences on one partition cannot be directly compared with sequences on another partition. If the business requires per-order ordering, use `orderId` as the key and ensure producers use the same partitioning rules.

When multiple independent producers write to the same key, idempotence does not order business events across those producers. An authoritative emitter, business sequence, or dedicated coordination mechanism is required.

## 11. Monitoring and handling sequence errors

Several symptoms can appear when a producer encounters PID, epoch, or sequence issues:

| Symptom | Possible meaning | Resolution |
|---|---|---|
| Rising retry rate | Producer hitting transient errors or slow broker/network | Check request latency, brokers, and network |
| Out-of-order sequence | Broker received a sequence mismatched with expected state | Check producer lifecycle, in-flight config, and prior errors |
| Invalid producer epoch | Epoch is no longer valid against broker state | Check transactional ID, fencing, and duplicate instance IDs |
| Producer fenced | Another producer took over the same transactional ID | Check transactional ID and instance management |
| Delivery timeout | Producer could not deliver record within time limit | Check brokers, ISR, timeouts, and retry policy |

Do not catch every sequence error and immediately spin up a new producer. Some errors are fatal for the current producer or require proper transaction recovery procedures. Classify exceptions by type and follow your Kafka client version's guidance.

Useful metrics to monitor:

- `record-retry-rate`: rate of records requiring retries.
- `record-error-rate`: rate of failed record sends.
- Request latency and pending requests.
- Send success rate.
- Producer fencing/transaction errors if using transactional producers.
- Broker request errors and partition ISR state.

## 12. Testing the idempotent producer

A test can be built in staging:

1. Create a test topic with appropriate partitions and replication.
2. Initialize a producer with idempotence enabled, `acks=all`, and valid in-flight configuration.
3. Send a sequence of events with distinct event IDs, recording partition/offset metadata.
4. Induce a brief network fault while the producer is sending to trigger retries.
5. Restore connectivity and wait for the producer to finish or return a final error.
6. Read the topic from the beginning and inspect event IDs, partitions, and offsets.
7. Compare against the number of events the application sent, while distinguishing internal retries from calling `send()` a second time.
8. Restart the producer and resend an old event ID to verify that business event IDs need their own deduplication mechanism.
9. If using a transactional ID, run two instances with the same ID to observe fencing and verify the old instance can no longer write.

Do not rely on sending the same payload twice to prove idempotence. Two `send()` calls are two new operations; tests must trigger retries of the same send or simulate a lost response after the broker received the request.

## 13. Idempotent producer configuration checklist

- [ ] `enable.idempotence=true` is explicitly enabled or verified as the client default.
- [ ] `acks=all`.
- [ ] `retries` is greater than 0 with an appropriate delivery timeout.
- [ ] `max.in.flight.requests.per.connection` does not exceed 5.
- [ ] Producer is reused with proper lifecycle management.
- [ ] PID is not confused with client ID, transactional ID, or event ID.
- [ ] Understand that sequence numbers are managed separately per producer and per partition.
- [ ] Distinguish internal retries from application-level event resends.
- [ ] Event IDs and consumer idempotency exist for business flows needing deduplication across restarts.
- [ ] `transactional.id` is used only when transactions/fencing are needed and managed per logical producer.
- [ ] Monitor retries, errors, latency, and sequence/fencing errors.
- [ ] Tested retries during network faults and verified actual records in the topic.

The idempotent producer allows Kafka to recognize retries of the same send via PID, epoch, and sequence numbers. The producer maintains a separate sequence per partition; the broker validates this sequence to avoid duplicate appends when acknowledgements are lost. This mechanism only protects retries within the producer protocol. To prevent duplicates across restarts, multiple producers, or side effects outside Kafka, systems still need event IDs, outbox, idempotent consumers, or appropriate transactions.
