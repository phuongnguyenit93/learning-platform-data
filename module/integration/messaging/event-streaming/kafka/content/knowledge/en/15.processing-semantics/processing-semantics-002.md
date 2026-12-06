# Distinguishing Write Acknowledgment, Record Delivery, and Processing Completion

In Kafka, a record can be successfully sent by a producer, acknowledged by a broker, read by a consumer, and even processed by business logic. These are distinct milestones. Calling all of them "message processed" or "ACKed" makes it easy for applications to commit offsets too early, report success before data is durable, or create duplicate side effects on retry.

This lesson distinguishes four key milestones:

1. **Write acknowledgment:** the broker responds to the producer that the write request reached the configured acknowledgment level.
2. **Consumer delivery:** the consumer receives the record via Fetch/`poll()` or a listener container.
3. **Business processing completion:** the required business logic and side effects have completed.
4. **Offset commit:** the consumer group persists the next position to read.

Each milestone answers a different question. A producer ACK does not prove a consumer received the record; a consumer receiving the record does not prove business processing finished; and finishing processing does not mean the offset has been committed.

## 1. Lifecycle of a record through Kafka

A typical event flow:

~~~mermaid
sequenceDiagram
    participant A as Producer application
    participant P as Kafka Producer
    participant B as Broker leader
    participant R as ISR followers
    participant C as Consumer
    participant D as Downstream system
    A->>P: send(record)
    P->>B: Produce request
    B->>B: Append record to log
    B->>R: Replicate record
    R-->>B: Replica acknowledgment
    B-->>P: Produce response / ACK
    P-->>A: Future completes successfully
    C->>B: Fetch request
    B-->>C: Record batch
    C->>D: Invoke business processing
    D-->>C: Processing succeeded
    C->>B: Commit next offset
    B-->>C: Commit response
~~~

This flow has multiple independent failure points:

- The broker may write the record, but the response may be lost over the network.
- The producer may receive an ACK while the consumer is not running or is lagging.
- The consumer may fetch the record and crash before processing it.
- The consumer may complete the side effect but crash before committing the offset.
- The offset may commit successfully while the external side effect was not saved if the application commits in the wrong order.

Therefore, you must clarify what each ACK confirms and which component is responsible for the next step.

## 2. What does a producer ACK confirm?

The producer sends a `ProduceRequest` to the partition leader. The `acks` configuration determines what level of confirmation the producer waits for before considering the send request successful.

Kafka 4.4 has these values:

| `acks` | What the broker confirms | Risk |
|---|---|---|
| `0` | Producer does not wait for a broker response | Unknown whether the broker received/wrote the record; no retries based on broker errors |
| `1` | Leader wrote the record to its local log and responded | If the leader fails before followers replicate, the record can be lost when a new leader is elected |
| `all` or `-1` | Leader waits for replicas currently in the ISR to confirm | Strongest acknowledgment level; still depends on replication factor, ISR, and cluster configuration |

`acks=all` does not mean every initially configured replica must confirm. It means the leader waits for all replicas currently in the ISR. Replicas not in the ISR do not participate in that request's acknowledgment condition.

Kafka 4.4 defaults to `acks=all`. For producers requiring high durability, `acks=all` is typically combined with an appropriate replication factor and `min.insync.replicas`.

With `acks=0`, the producer receives no confirmation from the broker; the returned `RecordMetadata` has no valid broker offset (the offset is `-1`). Thus, callback or Future completion in this mode cannot be used as proof that the broker wrote the record.

### 2.1. Role of min.insync.replicas

`min.insync.replicas` is the minimum number of replicas that must be in the ISR for a broker to accept a write with `acks=all`.

For example:

- Topic has replication factor 3.
- `min.insync.replicas=2`.
- Currently 3 replicas in ISR: writes can be accepted and the leader waits for all 3 ISR replicas to confirm.
- One replica leaves ISR, 2 remain: writes can still be accepted.
- Only 1 replica remains in ISR: writes with `acks=all` are rejected with an error such as `NotEnoughReplicasException`.

This setting balances availability and durability. Setting `min.insync.replicas` higher than the number of replicas typically remaining healthy can prevent producers from writing during incidents. Setting it too low reduces record protection against broker failures.

Topic configuration example:

~~~properties
min.insync.replicas=2
~~~

The replication factor is set when creating the topic or changing replica assignments; not every topic setting can be changed by altering a single property. Verify actual topic configurations and ISR state.

### 2.2. A successful ACK is not successful business processing

When a producer callback receives `RecordMetadata`, that information indicates the broker responded successfully according to the selected `acks`. The metadata includes the topic, partition, and offset assigned by the broker.

It does **not** prove:

- A consumer has fetched the record.
- A listener has been invoked.
- A target database has committed.
- An email, payment, or external API has completed.
- A specific consumer group has committed the offset.

The producer only confirms the write under the contract between producer and broker. To know how far consumers have processed, inspect consumer groups, offsets, and downstream business state.

## 3. Successful sending in Java Producer

`KafkaProducer.send()` is an asynchronous API. Calling it typically buffers the record and returns a `Future`; sending the request, waiting for the ACK, and retrying happen on the sender thread.

~~~java
ProducerRecord<String, String> record =
        new ProducerRecord<>("orders", orderId, payload);

producer.send(record, (metadata, exception) -> {
    if (exception != null) {
        log.error("Kafka write failed, orderId={}", orderId, exception);
        return;
    }

    log.info(
        "Kafka write acknowledged: topic={}, partition={}, offset={}",
        metadata.topic(),
        metadata.partition(),
        metadata.offset()
    );
});
~~~

A successful callback is the milestone where the producer receives a successful send result per producer configuration. Do not name this log `order processed` or `payment completed`, because consumers/downstream systems have not yet confirmed.

If the application needs to wait for the result on the current thread, it can use:

~~~java
RecordMetadata metadata = producer.send(record).get();
~~~

Calling `.get()` blocks the current thread until the request completes or fails. Avoid using it across high-throughput paths without evaluating the impact.

### 3.1. How does an idempotent producer handle retries?

If a broker writes a record but the ACK is lost, the producer may not know whether the request succeeded. When retrying, the record risks being written twice.

An idempotent producer uses a producer ID and sequence number so the broker recognizes retried batches from the same producer session. This prevents retries caused by network/broker errors from creating duplicate records in the log.

Kafka 4.4 enables `enable.idempotence=true` by default if there are no conflicting settings. Idempotence requires:

- `acks=all`.
- `retries` greater than 0.
- `max.in.flight.requests.per.connection` not exceeding 5.

Idempotence protects internal producer retries. It does not automatically deduplicate when an application restarts and explicitly resends the same business event with a new `send()` call. For business workflows requiring deduplication across restarts, use a stable event ID and business-layer idempotency.

## 4. Which milestone is consumer delivery?

The consumer sends Fetch requests to the partition leader broker and receives record batches starting from its offset position. With the Java Consumer, the application receives records via `poll()`:

~~~java
ConsumerRecords<String, String> records =
        consumer.poll(Duration.ofMillis(500));

for (ConsumerRecord<String, String> record : records) {
    log.info(
        "Received topic={}, partition={}, offset={}",
        record.topic(),
        record.partition(),
        record.offset()
    );
}
~~~

When `poll()` returns records, the consumer position has advanced. That only indicates the Kafka client has delivered the records to the application in that poll. It does not prove `process(record)` has finished running.

Distinguish between:

- **Broker fetch response:** the broker returns a record batch to the consumer.
- **Consumer poll delivery:** the Kafka client returns records to application code.
- **Listener invocation:** a Spring Kafka container invokes the listener with a record.
- **Business completion:** the application finishes required business operations.
- **Offset commit:** the group coordinator stores the next offset to resume from later.

If an application logs "received" right after `poll()`, that log must not be interpreted as "processed".

### 4.1. Consumer position vs. committed position

The consumer position is the next offset that `poll()` will return. The position advances when the client receives records, even if the application has not finished processing them.

The committed position is the position durably stored for the consumer group. When a consumer restarts or a partition is assigned to another member, the consumer resumes from the committed offset.

The committed offset is the **next offset to read**, not the last processed offset. If records at offsets 10, 11, and 12 are all processed successfully, the committed position is 13.

Do not commit based on the number of fetched records if the application has not completed the corresponding processing.

## 5. What is business processing completion?

A record is considered business-processed when all mandatory side effects of that processing step have reached a successful state according to the application contract.

For example, a consumer handling `OrderCreated`:

1. Deserialize and validate the event.
2. Check whether the event ID has already been processed.
3. Write the order to the database.
4. Update projections or business state.
5. Record the processing outcome/idempotency key.
6. Commit the database transaction.
7. Only then confirm the Kafka offset according to the chosen strategy.

If an application merely deserializes the record, triggers an asynchronous handler, and returns immediately from the listener, the container may treat the listener as complete while the real work is still running. With asynchronous processing, bind acknowledgment to actual completion and preserve per-partition commit order.

### 5.1. Processing completed but offset uncommitted

This is a common failure window:

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant D as Database
    participant K as Kafka group coordinator
    C->>D: Write business result
    D-->>C: DB commit succeeded
    Note over C: Consumer crashes before offset commit
    C->>K: Restart and get partition again
    K-->>C: Return old committed offset
    C->>D: Reprocess record
~~~

The record is processed a second time because the offset was not committed. This is common at-least-once behavior. To avoid duplicate side effects, the database operation must be idempotent or use an inbox/deduplication table keyed by event ID.

### 5.2. Committing offset before processing completes

If the consumer commits the offset first and writes to the database afterward:

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant K as Kafka group coordinator
    participant D as Database
    C->>K: Commit next offset
    K-->>C: Commit succeeded
    Note over C: Consumer crashes before processing
    C->>K: Restart
    K-->>C: Start after committed record
    Note over C,D: Record unprocessed and skipped
~~~

The record may be skipped on subsequent reads even though the side effect never completed. This is commit-before-processing at-most-once behavior.

For most business systems, finishing processing before committing offsets is preferable; accept that records may be redelivered and design idempotent handlers.

## 6. Four milestones to observe and log naming

Use log/metric names that accurately reflect each milestone to avoid wrong conclusions during incident investigations.

| Milestone | Log example | What can be concluded |
|---|---|---|
| Producer send | `producer_send_started` | Application started sending |
| Broker ACK | `producer_acknowledged` | Broker confirmed per `acks` |
| Consumer receive | `consumer_received` | Client/listener received the record |
| Business completion | `business_processing_completed` | Mandatory side effects completed |
| Offset commit | `consumer_offset_committed` | Group coordinator persisted the checkpoint |

Include the following fields in logs:

- `eventId`: stable business identifier.
- `topic`, `partition`, `offset`: locates the record in Kafka.
- `groupId`, `clientId`: identifies the consumer group and client.
- `correlationId`/`traceId`: links steps across services.
- `attempt`: application-level processing/retry attempt number.
- `processingResult`: success, retrying, recovered, or failed.

Do not use `offset` as a global event ID. Offsets are unique only within a single partition; an appropriate identifier is typically the topic-partition-offset combination or a business-assigned event ID.

## 7. At-most-once, at-least-once, and exactly-once

These three terms describe how a system handles failures and record redelivery.

| Semantics | Typical order | Outcome on failure | Trade-off |
|---|---|---|---|
| At-most-once | Commit offset before processing | Processing may be lost; committed records are not replayed | Fewer duplicates, tolerates record loss |
| At-least-once | Process completely then commit | May reprocess if crashing before commit | Never skips records stored in Kafka within retention; requires idempotency |
| Exactly-once | Output and input offset committed atomically in an appropriate transaction | Transaction commits or aborts together | Higher complexity; guarantee scope must be defined |

### 7.1. At-most-once

The application commits the offset before executing side effects. If a crash happens after commit but before side effects finish, the record is not re-read from the committed offset.

Choose this only when losing some processing attempts is acceptable and avoiding duplicate processing matters more than avoiding data loss.

### 7.2. At-least-once

The application processes the record successfully before committing the next offset. If a crash occurs between the two steps, the record is redelivered. This is a common choice when data is critical and downstream can process idempotently.

Example:

~~~java
for (ConsumerRecord<String, String> record : records) {
    processAndPersistIdempotently(record);
}

consumer.commitSync(records.nextOffsets());
~~~

If one record fails, do not commit past it. If processing succeeds but the commit fails, the next run may receive the record again and re-run the handler.

### 7.3. Exactly-once must define its scope

"Exactly-once" is not a single ACK. Specify where exactly-once applies:

- Exactly-once writes to a Kafka log with an idempotent producer: retries within the same producer session do not create duplicates in the log.
- Exactly-once consume-transform-produce between Kafka topics: output records and input offsets are committed in the same Kafka transaction; downstream consumers use `read_committed`.
- Exactly-once side effects to databases/HTTP/email: Kafka transactions alone do not encompass external system transactions.

If a service calls a payment API and then commits the Kafka offset, a crash can occur after the payment succeeds but before the offset commits. When the record is redelivered, the API may be called again. You need an idempotency key on the payment service or an appropriate inbox/outbox/transaction mechanism.

## 8. Kafka transactions combine outputs and input offsets

In consume-transform-produce, a consumer reads input records, a producer sends output records, and input offsets are added to the same transaction.

Flow:

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant P as Transactional Producer
    participant K as Kafka brokers
    C->>K: Fetch input records
    K-->>C: Input batch
    P->>K: beginTransaction
    P->>K: Produce output records
    P->>K: sendOffsetsToTransaction(next offsets, group metadata)
    P->>K: commitTransaction
    K-->>P: Transaction committed
    Note over K: Output and input offsets acknowledged together
~~~

API-level Java example:

~~~java
Properties consumerProps = new Properties();
consumerProps.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
consumerProps.put(ConsumerConfig.GROUP_ID_CONFIG, "orders-transformer");
consumerProps.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
consumerProps.put(ConsumerConfig.ISOLATION_LEVEL_CONFIG, "read_committed");
consumerProps.put(
    ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class.getName()
);
consumerProps.put(
    ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class.getName()
);

Properties producerProps = new Properties();
producerProps.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
producerProps.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
producerProps.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
producerProps.put(ProducerConfig.TRANSACTIONAL_ID_CONFIG,
        "orders-transformer-instance-0");

KafkaConsumer<String, String> consumer =
        new KafkaConsumer<>(consumerProps);
KafkaProducer<String, String> producer =
        new KafkaProducer<>(producerProps);

producer.initTransactions();
consumer.subscribe(List.of("orders"));

while (running) {
    ConsumerRecords<String, String> records =
            consumer.poll(Duration.ofMillis(500));

    if (records.isEmpty()) {
        continue;
    }

    try {
        producer.beginTransaction();

        for (ConsumerRecord<String, String> record : records) {
            String transformed = transform(record.value());
            producer.send(new ProducerRecord<>(
                    "orders-enriched",
                    record.key(),
                    transformed
            ));
        }

        producer.sendOffsetsToTransaction(
                records.nextOffsets(),
                consumer.groupMetadata()
        );

        producer.commitTransaction();
    }
    catch (Exception e) {
        producer.abortTransaction();
        throw e;
    }
}
~~~

This is an illustrative skeleton. Production code must classify exceptions, handle fencing/aborts, close clients properly, manage lifecycle, and ensure the consumer position is appropriately restored after a transaction abort. Do not proceed to process the next batch as if the previous transaction committed when it failed.

A transactional producer needs a `transactional.id` that is stable and unique per logical instance. `initTransactions()` initializes the transactional producer and fences older producers using the same transactional ID. The consumer needs `enable.auto.commit=false`. Consumers reading transactional output should use `isolation.level=read_committed` so they do not see records from aborted or incomplete transactions.

### 8.1. Why is sendOffsetsToTransaction important?

If an application sends output successfully and then commits offsets using a separate `consumer.commitSync()`, two issues can happen:

- Output commits while input offset does not: input is re-read and output may be written again.
- Input offset commits while output transaction aborts: input is skipped even though no output exists.

`sendOffsetsToTransaction()` places the input's next offsets into the same transaction as the output. Kafka can commit or abort both atomically within Kafka's scope.

## 9. When side effects reside in a database or external service

Kafka transactions do not automatically form distributed transactions with PostgreSQL, MySQL, REST APIs, payment gateways, or email systems. Consistency boundaries must be designed separately.

### 9.1. Inbox/deduplication in the same database transaction

A common pattern is storing processed event IDs in the same database transaction as the side effect:

~~~sql
BEGIN;

WITH inserted AS (
    INSERT INTO processed_events(event_id)
    VALUES ('evt-123')
    ON CONFLICT (event_id) DO NOTHING
    RETURNING event_id
)
UPDATE orders
SET status = 'PROCESSED'
WHERE order_id = 'order-42'
  AND EXISTS (SELECT 1 FROM inserted);

COMMIT;
~~~

This SQL uses PostgreSQL syntax and illustrates the idea; `processed_events.event_id` needs a unique constraint or to be a primary key. If the event ID already exists, the CTE returns no rows, so the business update does not run. Real-world applications should also handle cases where an event ID repeats with a different payload, and ensure the inbox key and business update share a single database transaction.

Only after the DB transaction commits does the consumer commit the Kafka offset. If the consumer crashes before the Kafka commit, the record may be redelivered, but the inbox detects the already-processed event ID and prevents duplicate side effects.

### 9.2. Outbox when emitting events after database changes

If a request both updates a database and needs to emit an event, use the Transactional Outbox:

1. In one database transaction, write the business state and an outbox row.
2. A dispatcher/CDC reads the outbox and publishes to Kafka.
3. Once publishing is confirmed, mark or advance the outbox state per design.
4. Downstream consumers process idempotently by event ID.

Outbox prevents the "database committed but Kafka publish failed" gap without needing a distributed transaction between the database and Kafka. The dispatcher may publish duplicates when ACKs are lost, so event IDs and idempotency remain necessary.

### 9.3. External APIs need an idempotency key

If a consumer calls a payment, shipment, or REST API, pass a stable event ID or operation ID as an idempotency key if the service supports it.

Do not generate a new key on every retry. The receiving service can store the outcome of the first key and return the previous outcome when receiving the same key again, preventing a second side effect.

If the service does not support idempotency, you need a state reconciliation workflow or an adapter that durably persists operation state. You cannot infer that an API failed merely because the consumer timed out; the request may have completed on the server while the response was lost.

## 10. Spring Kafka: listener return and acknowledgment

With Spring Kafka, the listener container invokes the listener and manages commits according to `AckMode`. Understand that a listener returning means different things depending on the acknowledgment mode.

| AckMode | Commit milestone |
|---|---|
| `RECORD` | After the listener finishes processing each record |
| `BATCH` | After all records in the poll batch are processed |
| `TIME` | After the batch finishes and the commit time interval is reached |
| `COUNT` | After the batch finishes and the record count threshold is reached |
| `COUNT_TIME` | When either count or time condition is met |
| `MANUAL` | Listener calls `acknowledge()`, container applies batch-like commit semantics |
| `MANUAL_IMMEDIATE` | Commits immediately when acknowledge is called on the consumer thread |

Since Spring Kafka 2.3, the framework defaults to `enable.auto.commit=false` if not explicitly configured. `AckMode.BATCH` is the default for the listener container.

Record listener example with manual immediate acknowledgment:

~~~java
@KafkaListener(
    topics = "orders",
    groupId = "orders-projection",
    containerFactory = "manualAckFactory"
)
public void onOrder(
        ConsumerRecord<String, OrderEvent> record,
        Acknowledgment acknowledgment) {

    orderService.processAndPersist(record.value());
    acknowledgment.acknowledge();
}
~~~

Acknowledge only after `processAndPersist()` completes. If the listener returns before async work finishes, the container may commit prematurely depending on AckMode.

Factory configuration example:

~~~java
@Bean
ConcurrentKafkaListenerContainerFactory<String, OrderEvent>
manualAckFactory(ConsumerFactory<String, OrderEvent> consumerFactory) {
    var factory =
            new ConcurrentKafkaListenerContainerFactory<String, OrderEvent>();

    factory.setConsumerFactory(consumerFactory);
    factory.getContainerProperties()
            .setAckMode(ContainerProperties.AckMode.MANUAL_IMMEDIATE);

    return factory;
}
~~~

With retries and DLT, configure an error handler/recoverer. Only when recovery (for example, publishing the record to a DLT) succeeds according to policy should the failing record's offset advance. If publishing to the DLT fails, never silently commit the original record as if processing succeeded.

## 11. Failure matrix: what happens on a crash at each milestone?

| Crash point | Possible state | Recovery behavior | Protection |
|---|---|---|---|
| Before producer sends | No record in Kafka yet | Application needs to resend | Outbox or source retry |
| Broker writes but producer misses ACK | Record may already exist | Retry can create duplicates if non-idempotent | Idempotent producer, event ID |
| After producer ACK, before consumer fetch | Record confirmed by broker, not yet received by consumer | Consumer reads later | Monitor consumer lag |
| After fetch/poll, before business processing | Record delivered to app, offset uncommitted | Re-read after restart/rebalance | Commit after processing |
| After business processing, before offset commit | Side effect completed, old offset | Record may be redelivered | Inbox/deduplication/idempotent handler |
| After offset commit, before business processing | Offset advanced, side effect incomplete | Record may be skipped | Do not commit before processing |
| During Kafka transaction before commit | Transaction incomplete | Output hidden from `read_committed` consumers if aborted | Proper abort/recovery |
| After Kafka transaction commit | Output and input offset committed together | Resume after new input offset | `read_committed`, transaction handling |
| External API executed but consumer uncommitted | External side effect happened, old offset | API may be called again | Idempotency key/reconciliation |

This table shows that "ACK" must always include the component name and milestone. You cannot use a producer ACK to deduce database state or consumer offsets.

## 12. Choosing semantics based on business requirements

| Use case | Typically suitable design |
|---|---|
| Telemetry/metrics where small loss is tolerable | Consider `acks=1` or `acks=0` depending on loss tolerance; evaluate risks explicitly |
| Orders, payments, inventory | `acks=all`, appropriate replication/min ISR; consumer processes then commits; idempotency/inbox |
| Consume-transform-produce between Kafka topics | Idempotent/transactional producer, send offsets to transaction, downstream `read_committed` |
| Syncing Kafka to a database | At-least-once + inbox/deduplication in DB; or connector supporting offset/output atomicity |
| Sending emails or calling REST APIs | Stable event ID, idempotency key, bounded retries, and reconciliation |
| Sending failed records to a DLT | Advance offset only after recovery/DLT publish succeeds; deduplicate DLT by event ID |

No `acks` setting alone guarantees end-to-end exactly-once. `acks` controls write acknowledgment; consumer commits control read position; external business operations require their own consistency mechanisms.

## 13. Testing acknowledgment milestones

You can build a lab to observe the differences among producer ACK, consumer delivery, business completion, and offset commit.

### Step 1: Create a replicated topic

Create topic `orders` with replication factor 3 in a test cluster. Check ISR and set `min.insync.replicas=2`.

### Step 2: Send a record and log the producer ACK

Send a record with a unique `eventId`. In the callback, log topic, partition, and offset. Name this log `producer_acknowledged`.

### Step 3: Separate consumer receive and process

Have the consumer log `consumer_received` immediately upon receiving the record. Then intentionally wait or call a mock service before logging `business_processing_completed`.

Observe that producer ACK can happen before consumer receive; consumer receive can happen before business completion.

### Step 4: Crash after business completion but before commit

Stop the consumer after the database transaction succeeds but before `commitSync()`. Restart the consumer and observe the record being redelivered. Verify that the inbox/event ID prevents duplicate side effects.

### Step 5: Crash after commit but before process

In a separate lab, intentionally commit before writing to the database and then stop the process. Observe that the record is not re-read from the committed offset and the side effect never appears. This illustrates the at-most-once risk.

### Step 6: Test acks

In a test environment, send records with `acks=1` and `acks=all`, monitoring producer callbacks and broker ISR. You can stop the leader broker to test retry/failover behavior; do not run this experiment on a production cluster.

### Step 7: Test Kafka transactions

Consume from `orders`, produce to `orders-enriched`, send input offsets to the transaction, and commit. Trigger a controlled abort, then confirm that a `read_committed` consumer does not see the aborted output and the input offset has not advanced past the failed transaction.

## 14. Metrics and logs to observe

### Producer

- `record-send-rate`, `record-error-rate`, `record-retry-rate`.
- `request-latency-avg`, `request-latency-max`.
- `record-queue-time-avg`.
- Callback success/failure and last error.
- Producer transaction commits/aborts if using transactions.

### Consumer

- Records consumed/processed rate.
- Consumer group lag and per-partition lag.
- Consumer position vs. committed position.
- Commit latency and commit error rate.
- Listener processing duration.
- Retry count, DLT publish success/failure.
- Rebalance count and duration.

### Downstream

- Database transaction success/failure.
- Duplicate event ID count.
- Idempotency conflict count.
- API timeouts, retries, and rate limits.
- Outbox backlog and outbox row age.
- Inbox/deduplication table growth.

Name logs accurately by milestone. For example, `producer_acknowledged` should not be used in place of `business_processing_completed`. If an end-to-end status is needed, build correlation/tracing from the event ID across producer, consumer, and downstream.

## 15. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| Producer ACK means the consumer received the record | ACK only confirms the write per `acks` |
| `acks=all` means every broker in the cluster confirmed | Only the replicas in the relevant partition's ISR |
| `send()` returning means the broker wrote the record | `send()` usually returns a Future; observe the Future/callback result |
| Consumer `poll()` receiving a record means processing is done | `poll()` only delivers the record to the app and advances consumer position |
| Listener return always means the offset committed immediately | Depends on AckMode and container lifecycle |
| Offset commit confirms the database committed | Kafka group coordinator only stores the Kafka checkpoint |
| Processing then committing guarantees no duplicates | A crash before committing can cause redelivery |
| Idempotent producer prevents all business duplicates | It protects producer session retries, not new sends from the application |
| Kafka transactions encompass databases and REST APIs | Kafka transactions are atomic only within Kafka's scope |
| Exactly-once is a single configuration flag | Scope, transaction boundaries, and target systems must be defined |

## 16. Design checklist

- [ ] Clearly distinguish producer ACK, consumer delivery, business completion, and offset commit.
- [ ] Choose `acks` according to required durability.
- [ ] Evaluate replication factor, ISR, and `min.insync.replicas`.
- [ ] Use an idempotent producer when safe retries are needed.
- [ ] Do not log producer ACK as if business processing completed.
- [ ] Distinguish consumer position from committed position.
- [ ] Commit the next offset after mandatory side effects complete.
- [ ] Accept and handle duplicates under at-least-once.
- [ ] Use a stable event ID for deduplication.
- [ ] For Kafka-to-Kafka exactly-once, commit output and input offsets in the same transaction.
- [ ] Use `isolation.level=read_committed` when aborted/uncommitted transaction outputs must be hidden.
- [ ] For databases/APIs outside Kafka, use inbox/outbox/idempotency or an appropriate transaction boundary.
- [ ] Configure appropriate Spring Kafka AckMode and error handlers.
- [ ] Have failure tests for crashes before/after ACK, processing, and offset commits.
- [ ] Monitor producer retries, consumer lag, commit errors, and downstream duplicates.

## 17. References

- [Apache Kafka 4.4 – Design: Message Delivery Semantics](https://kafka.apache.org/44/design/design/)
- [Apache Kafka 4.4 – Producer Configs](https://kafka.apache.org/44/configuration/producer-configs/)
- [Apache Kafka 4.4 – Protocol: Produce Request and Acknowledgments](https://kafka.apache.org/44/design/protocol/)
- [Apache Kafka 4.4 – KafkaProducer Javadoc](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/producer/KafkaProducer.html)
- [Apache Kafka 4.4 – KafkaConsumer Javadoc](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html)
- [Spring Kafka – Message Listener Containers and Offset Commits](https://docs.spring.io/spring-kafka/reference/kafka/receiving-messages/message-listener-container.html)
- [Spring Kafka – Handling Exceptions](https://docs.spring.io/spring-kafka/reference/kafka/annotation-error-handling.html)

Always specify whether an ACK comes from the producer/broker, consumer container, database, or external API. When milestones are kept separate, development teams can choose the right durability, delivery semantics, retries, and offset commits to protect data in each failure window.
