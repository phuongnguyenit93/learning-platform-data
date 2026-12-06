# `transaction.timeout.ms` and Recovery After Application Failure

## Lesson Objectives

Kafka transactions can combine writing output records and committing input offsets into a single atomic operation. However, a transaction can be left abandoned if the application crashes, loses network connectivity, or fails to call commit/abort on time. `transaction.timeout.ms` limits how long a transaction is allowed to stay open; the transaction coordinator tracks state and handles expired transactions. When the application restarts, `transactional.id` lets the new producer take over the exact identity, fence the old producer, and recover the previous transaction state.

After this lesson, you can:

- Explain `transaction.timeout.ms` and the broker's `transaction.max.timeout.ms` limit.
- Distinguish transaction timeout from request timeout and delivery timeout.
- Describe the role of the transaction coordinator and the internal topic `__transaction_state`.
- Analyze what happens when an application crashes before, during, or after `commitTransaction()`.
- Use a stable `transactional.id` so a new producer takes over after a restart.
- Understand producer fencing and `ProducerFencedException`.
- Explain the impact of open transactions on `read_committed` consumers and the Last Stable Offset.
- Design suitable timeouts, shutdown, retries, and recovery runbooks.

## 1. Why do transactions need a timeout?

A Kafka transaction can write records to multiple partitions/topics and update consumer group offsets. The coordinator must track which transactions are open, which have committed, and which have aborted.

If an application begins a transaction and then crashes before finishing it, the transaction can remain in an open state. Without an expiration mechanism, consumers reading with `read_committed` might wait indefinitely on a partition with an unresolved transaction.

`transaction.timeout.ms` sets the maximum duration a transaction is allowed to remain open before the broker considers it expired and initiates an abort. It helps clean up abandoned transactions when a producer is no longer active.

General flow:

```text
Application
    |
    | beginTransaction()
    v
Transaction coordinator records transaction
    |
    | send records / send offsets
    v
Transaction open
    |
    +---- commitTransaction() ----> COMMITTED
    |
    +---- abortTransaction() -----> ABORTED
    |
    +---- application crashes / expires
                                  |
                                  v
                         Coordinator aborts transaction
```

Timeout is a recovery mechanism when a transaction is not ended on time. In normal operation, applications should still actively commit or abort every transaction.

## 2. How does `transaction.timeout.ms` work?

### 2.1. Timeout of a single transaction

`transaction.timeout.ms` is a producer configuration, in milliseconds, specifying the maximum time the producer requests for a transaction to stay open before the coordinator treats it as expired.

Example:

```java
props.put(ProducerConfig.TRANSACTION_TIMEOUT_CONFIG, 120_000);
```

The value above is an example of 120 seconds. It must cover all work inside the transaction: processing records, sending output, sending input offsets, and completing the commit. Do not set it too short, which causes valid transactions to abort; nor too long, because abandoned transactions remain open longer.

### 2.2. Broker limits the maximum timeout

Brokers have the `transaction.max.timeout.ms` configuration to cap the largest timeout a producer is allowed to request. The producer's `transaction.timeout.ms` must be less than or equal to the broker limit.

Broker configuration example:

```properties
transaction.max.timeout.ms=900000
```

The figure 900,000 ms (15 minutes) is an example configuration; default values and deployment rules should be checked for the exact Kafka version running. If a producer requests a timeout larger than the broker limit, transaction initialization may fail with a timeout configuration error such as `InvalidTxnTimeoutException`.

Do not raise `transaction.max.timeout.ms` merely to make the error disappear. A large timeout affects how long the coordinator must wait on abandoned transactions and can prolong how long `read_committed` consumers are blocked on affected partitions.

### 2.3. Timeout is not producer lifetime

A producer can live for days or months, opening and closing many transactions. `transaction.timeout.ms` applies to each open transaction, not the lifetime of the `KafkaProducer` object or how long the application runs.

One producer can execute thousands of transactions sequentially:

```text
Producer lifetime
|-------------------------------------------------------->

Transaction 1: [begin -------- commit]
Transaction 2:                   [begin ---- abort]
Transaction 3:                                  [begin --- commit]
```

Each transaction has its own lifecycle and must finish within the timeout negotiated with the broker.

## 3. Distinguishing related timeouts

The following timeouts protect different stages:

| Configuration | Scope | Meaning |
|---|---|---|
| `transaction.timeout.ms` | One Kafka transaction | Maximum duration a transaction is allowed to stay open |
| `transaction.max.timeout.ms` | Broker | Upper bound accepted by the broker from producers |
| `request.timeout.ms` | One network request | Time to wait for a response to that request |
| `delivery.timeout.ms` | One sent record | Total time the producer attempts to deliver a record, including batching and retries |
| `max.block.ms` | Application call | Wait limit for metadata or buffer in operations like `send()` |
| `transaction.state.log.*` | Broker | Internal transaction state storage/replication settings |

For example, a record may be delivered successfully within `delivery.timeout.ms`, yet the overall transaction has not committed because the application is still processing other records. Conversely, a request may time out and be retried while the transaction still has time remaining.

Do not increase `request.timeout.ms` or `delivery.timeout.ms` to fix abandoned transactions. Determine whether transactions run long due to business processing, slow brokers, or the application failing to call commit/abort.

## 4. Transaction coordinator and `__transaction_state`

### 4.1. Role of the transaction coordinator

Kafka selects a broker as the transaction coordinator for each `transactional.id`. The coordinator manages transaction state, producer ID/epoch, and the commit/abort process.

The producer sends transaction requests to the coordinator, such as registering participating partitions, sending consumer group offsets, and ending the transaction. The coordinator coordinates with partition leaders to write commit or abort transaction markers.

### 4.2. Internal topic `__transaction_state`

Kafka stores transaction state in the internal topic `__transaction_state`. This topic is partitioned and replicated so the coordinator can recover state when the coordinating broker fails or a partition changes leader.

Relevant broker configurations:

| Configuration | Role |
|---|---|
| `transaction.state.log.replication.factor` | Replication factor of the transaction state topic |
| `transaction.state.log.min.isr` | Minimum in-sync replicas required for transaction state writes per broker configuration |
| `transaction.max.timeout.ms` | Maximum transaction timeout a producer may request |

In production, the transaction state log needs replication and min ISR matching availability requirements. If a cluster has fewer brokers than the configured replication factor, the internal topic may fail to initialize or transactions may not behave as expected. Check these settings when deploying small/lab clusters and production clusters.

### 4.3. Coordinator failover

If the broker serving as transaction coordinator stops or disconnects, the new coordinator elected for the corresponding `__transaction_state` partition can recover state from the replicated log. Producers may encounter coordinator unavailable / not coordinator errors and need to retry per client policy.

The transaction state log lets the coordinator resume orchestrating commits/aborts after failover. It does not mean applications can ignore exception handling or skip `transaction.timeout.ms`.

## 5. What happens when an application crashes?

### 5.1. Crash before `beginTransaction()`

If the application crashes before opening a transaction, no new transaction has been created. The consumer may have polled records, yet if input offsets have not committed, the group will re-read records after the consumer rejoins.

### 5.2. Crash after `beginTransaction()` but before sending records

The transaction has started without complete output. If the application cannot call `abortTransaction()`, the coordinator resolves the abandoned transaction according to state and timeout. Restarting the application with the same `transactional.id` can trigger fencing/recovery sooner than simply waiting for timeout.

### 5.3. Crash after sending output but before commit

Output records were sent into the transaction, yet the transaction has not committed. Consumers using `read_committed` do not treat that output as committed data. Once the transaction aborts, those output records are marked aborted and not returned to `read_committed` consumers.

If input offsets were also sent via `sendOffsetsToTransaction()`, those offsets reside in the same transaction. When the transaction aborts, input offsets do not advance; the consumer group re-reads input after recovery.

### 5.4. Crash during `commitTransaction()`

This is the case requiring the closest attention. The application may have sent the commit request to the coordinator, and the coordinator may have recorded the commit decision, yet the process disconnects before receiving the response.

The old application cannot deduce the outcome solely from missing the response. The transaction may have committed or not committed. When a new producer starts with the same `transactional.id` and calls `initTransactions()`, Kafka resolves the previous transaction state before allowing new transactions to begin.

- If the previous transaction committed, output and input offsets remain committed together.
- If the previous transaction did not commit and is aborted, transactional output is not seen by `read_committed` consumers, input offsets do not advance, and input can be re-read.

Do not create another producer with a new ID and assume the old transaction already ended. Use the exact producer identity so the coordinator performs fencing and recovery.

### 5.5. Crash after `commitTransaction()` returns successfully

When `commitTransaction()` returns successfully, the transaction has been committed according to the Kafka protocol. If the application crashes right afterward, the transaction does not need to be rerun; the consumer group already has the offsets in the transaction and resumes from the new position.

## 6. Role of `transactional.id`

### 6.1. Stable identifier of a logical producer

`transactional.id` identifies a producer capable of using transactions. Kafka uses this ID to link producer ID, epoch, and transaction state. The ID must be unique among concurrently active producers, yet stable across restarts of the same logical producer if the new producer should take over old transactions.

Example:

```java
props.put(ProducerConfig.TRANSACTIONAL_ID_CONFIG,
    "order-transformer-shard-0");
```

If a service runs multiple shards, each shard needs a different ID:

```text
order-transformer-shard-0
order-transformer-shard-1
order-transformer-shard-2
```

When shard 1 restarts, it reuses `order-transformer-shard-1`. Do not let two active processes share that ID.

### 6.2. Producer fencing

When a new producer initializes with the same `transactional.id`, the coordinator increments the epoch and fences the old producer. The old producer no longer has permission to continue writing or committing transactions with the expired epoch.

This protects the system when the old process has not actually died completely while the application has already started a replacement instance. Without fencing, two processes could write data under one transactional identity and break consistency.

The old producer may receive `ProducerFencedException`. Upon encountering this error, the application must stop the old producer and release resources; do not retry transactions on a fenced producer.

### 6.3. A new ID on every restart loses takeover benefits

If the application generates a random `transactional.id` on every startup, the new producer does not fence the old producer via that identity. The old transaction still has to be resolved by the coordinator via timeout and may hold partitions waiting longer.

Using a random ID can fit cases where each producer instance is independent with no requirement to take over a prior instance's transactions. However, for a logical shard needing recovery after restarts, use a stable ID and enforce uniqueness across active instances.

### 6.4. `transactional.id` vs. `group.id`

| ID | Identifies | Scope |
|---|---|---|
| `group.id` | Consumer group and reading progress | Multiple consumers sharing partitions, storing committed offsets |
| `transactional.id` | Logical transactional producer | Producer ID/epoch, transaction state, and fencing |

In consume-transform-produce, the consumer and producer have both IDs. `group.id` is used when sending offsets into the transaction; `transactional.id` is used by the coordinator to identify the transactional producer.

## 7. `initTransactions()` and recovery on restart

### 7.1. Initializing the transactional producer

A transactional producer must call `initTransactions()` before starting transactions:

```java
KafkaProducer<String, String> producer = new KafkaProducer<>(props);
producer.initTransactions();
```

This call registers the producer with the coordinator, obtains producer ID/epoch, and ensures any unfinished transactions from a previous instance with the same `transactional.id` are resolved before the new instance starts new transactions.

`initTransactions()` may wait for the coordinator to recover state and finish fencing/recovery. Do not call it per batch; call it once during producer initialization.

### 7.2. Standard recovery sequence

When the application restarts:

1. Create the producer with the logical instance's stable `transactional.id`.
2. Call `initTransactions()` and wait for recovery/fencing to finish.
3. Create or restore the consumer with the right `group.id` and auto commit disabled.
4. Subscribe to topics and poll to receive partition assignments.
5. For each batch, begin a new transaction.
6. Send output records and input offsets into the same transaction.
7. Commit the transaction; if an abortable error occurs, abort before continuing per application policy.
8. If the producer is fenced or the transaction is in an unrecoverable state for the current instance, stop the instance and let the supervisor start the valid logical instance.

### 7.3. Does a previous transaction resume mid-way?

No. The new producer does not resume executing business code from the exact statement where the old process crashed. Kafka only recovers transaction state on the broker side: if the previous transaction committed, results remain; if uncommitted, it is aborted/resolved. If input offsets were not committed, the consumer re-reads input and the application runs the logic from the start for that batch.

Therefore, business logic must still tolerate re-execution. For side effects outside Kafka, use inbox/idempotency or outbox; Kafka transactions do not roll back databases or HTTP services.

## 8. Impact of open transactions on `read_committed`

### 8.1. Last Stable Offset (LSO)

Consumers setting `isolation.level=read_committed` receive only records from committed transactions and eligible non-transactional records. For each partition, the Last Stable Offset (LSO) is the boundary up to which `read_committed` consumers can read; LSO never advances past the earliest open transaction on the partition and is also bounded by the high watermark.

Example:

```text
Partition orders-0

offset:  100 101 102 103 104 105 106 107 108
         |   |   |   |   |   |   |   |   |
         C   C   O   O   O   ?   ?   N   N

C = committed record
O = record belonging to open transaction
? = cannot read committed past open transaction
N = record written after open transaction

read_committed reads only before LSO
```

If a transaction stays open long, `read_committed` consumers cannot read newer records on the same partition even after they are appended. This is one reason to limit transaction duration and avoid slow external work while a transaction is open.

### 8.2. Expired transactions and LSO advancement

Once the transaction coordinator decides to abort an expired transaction and transaction markers are written to participating partitions, LSO can advance. `read_committed` consumers can then resume reading valid subsequent records.

Therefore, a transaction timeout that is too long can extend consumer wait times when an application crashes. Conversely, a timeout that is too short can abort valid slow-processing transactions. Balance normal processing duration against desired recovery time.

### 8.3. `read_uncommitted` behaves differently

`read_uncommitted` consumers can see records belonging to uncommitted or aborted transactions. This read mode is unsuitable if downstream systems must observe only committed transaction outcomes.

For transactional pipelines, configure downstream:

```java
consumerProps.put(ConsumerConfig.ISOLATION_LEVEL_CONFIG, "read_committed");
```

## 9. Designing timeout values

### 9.1. Measure actual transaction duration

Measure from `beginTransaction()` until `commitTransaction()` or `abortTransaction()` completes. Include:

- Transform and business processing time.
- Record send time and broker wait time.
- Time to send input offsets.
- Time for the coordinator to finish the transaction.
- Delays from thread scheduling, GC, or network.

Set the timeout significantly higher than normal transaction duration and peak-load high percentiles, while maintaining a recovery bound matching your SLA.

### 9.2. Choose timeout by batch size

If a transaction contains many records or calls external services, completion time can grow. Do not open a transaction and perform lengthy tasks such as repeated synchronous API calls, file uploads, or waiting on users.

Ways to reduce transaction duration:

- Reduce the number of records per transaction if batches are too large.
- Optimize transforms and serialization.
- Avoid external database/HTTP calls while a Kafka transaction is open if work can be separated.
- Use bounded timeouts for network operations.
- Do not keep transactions open while waiting on queues or user interaction.

### 9.3. Trade-offs when timeout is too short or too long

| Configuration | Benefit | Risk |
|---|---|---|
| Timeout too short | Abandoned transactions are cleaned up quickly | Valid transactions get aborted during traffic spikes or slow GC/network |
| Timeout too long | Tolerates slower batch processing | Orphaned transactions stay open long, blocking LSO and `read_committed` consumers longer |
| Timeout aligned to processing percentiles | Balances normal processing and recovery | Needs re-measurement when workload changes |

### 9.4. Producer configuration example

```java
Properties props = new Properties();
props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
    StringSerializer.class.getName());
props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
    StringSerializer.class.getName());
props.put(ProducerConfig.TRANSACTIONAL_ID_CONFIG,
    "order-transformer-shard-0");
props.put(ProducerConfig.TRANSACTION_TIMEOUT_CONFIG, 120_000);

KafkaProducer<String, String> producer = new KafkaProducer<>(props);
producer.initTransactions();
```

120 seconds is only an illustrative value. Check `transaction.max.timeout.ms` on the broker and measure actual transaction duration before choosing a production value.

## 10. Consume-transform-produce pattern with recovery

The following example shows the processing structure. The producer is created with a stable transactional ID, the consumer disables auto commit, and input offsets are sent inside the transaction.

```java
Properties consumerProps = new Properties();
consumerProps.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
consumerProps.put(ConsumerConfig.GROUP_ID_CONFIG, "order-transformer");
consumerProps.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class.getName());
consumerProps.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class.getName());
consumerProps.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");
consumerProps.put(ConsumerConfig.ISOLATION_LEVEL_CONFIG, "read_committed");

Properties producerProps = new Properties();
producerProps.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
producerProps.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
    StringSerializer.class.getName());
producerProps.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
    StringSerializer.class.getName());
producerProps.put(ProducerConfig.TRANSACTIONAL_ID_CONFIG,
    "order-transformer-shard-0");
producerProps.put(ProducerConfig.TRANSACTION_TIMEOUT_CONFIG, 120_000);

try (KafkaConsumer<String, String> consumer = new KafkaConsumer<>(consumerProps);
     KafkaProducer<String, String> producer = new KafkaProducer<>(producerProps)) {

    // Run once at startup, before beginTransaction().
    producer.initTransactions();
    consumer.subscribe(List.of("orders"));

    while (running) {
        ConsumerRecords<String, String> records =
            consumer.poll(Duration.ofMillis(500));

        if (records.isEmpty()) {
            continue;
        }

        producer.beginTransaction();

        try {
            Map<TopicPartition, OffsetAndMetadata> offsets = new HashMap<>();

            for (ConsumerRecord<String, String> record : records) {
                String outputValue = transform(record.value());
                producer.send(new ProducerRecord<>(
                    "order-events", record.key(), outputValue
                ));

                TopicPartition partition = new TopicPartition(
                    record.topic(), record.partition()
                );
                offsets.put(partition,
                    new OffsetAndMetadata(record.offset() + 1));
            }

            producer.sendOffsetsToTransaction(offsets, consumer.groupMetadata());
            producer.commitTransaction();
        } catch (org.apache.kafka.common.errors.TimeoutException outcomeUnknown) {
            // Do not guess whether the transaction committed or aborted. Close producer and
            // restart the logical instance with the same transactional.id for recovery.
            throw new IllegalStateException(
                "Transaction outcome is unknown; restart with the same transactional.id",
                outcomeUnknown
            );
        } catch (ProducerFencedException fenced) {
            // Another instance owns this transactional.id.
            // Stop the current instance; do not retry on a fenced producer.
            throw new IllegalStateException("Transactional producer was fenced", fenced);
        } catch (KafkaException transactionError) {
            // Only abort if this exception type is considered abortable by the Kafka client.
            if (isAbortable(transactionError)) {
                try {
                    producer.abortTransaction();
                } catch (KafkaException abortError) {
                    transactionError.addSuppressed(abortError);
                }
            }
            throw new IllegalStateException(
                "Transaction failed; stop or recover according to exception type",
                transactionError
            );
        }
    }
}
```

This is an illustrative structure and must be completed according to the client version and exception taxonomy in use. `isAbortable()` represents classification logic per client documentation; not every `KafkaException` can be handled by calling `abortTransaction()`. For fatal/fencing errors or unknown commit outcomes from timeouts/networking, close the producer and restart the logical instance with the same `transactional.id` so `initTransactions()` synchronizes state before continuing.

In production, also add:

- Classification of retriable, abortable, and fatal exceptions per Kafka client API.
- A shutdown hook to stop accepting new work and finish/abort any open transaction.
- Guaranteeing `transactional.id` is stable per shard and unique among active instances.
- Monitoring transaction duration and alerting when approaching timeout.
- Ensuring the offset map contains only contiguously succeeded positions per partition.
- Avoiding database/HTTP side effects outside the Kafka transaction under the assumption that a Kafka abort will roll them back.

## 11. Recovery by scenario

| Scenario | Kafka behavior | What the application needs to do |
|---|---|---|
| Crash before starting transaction | No new transaction to resolve | Consumer resumes from committed offset |
| Crash mid-transaction, before commit | Unfinished transaction; coordinator will abort/recover | Restart with same `transactional.id`, call `initTransactions()`, re-read input if offsets did not commit |
| Transaction exceeds `transaction.timeout.ms` | Coordinator marks aborted and completes transaction markers | Check transaction duration and reduce causes of delay |
| Crash after commit recorded by coordinator but before response | Application-side outcome may be unknown | Initialize a new producer with the same ID to resolve; do not blindly publish with a new ID |
| Old producer still running when new instance uses same ID | Old producer gets fenced | Stop old producer upon receiving `ProducerFencedException` |
| Coordinator broker restarts | New coordinator recovers state from `__transaction_state` | Let client retry per policy; check broker and internal topic |
| `read_committed` consumer blocked long | An early open transaction on the partition prevents LSO from advancing | Check transaction duration, producer health, and timeout |
| Database committed while Kafka offset did not | Input may be redelivered | Inbox/idempotency prevents duplicate database side effects |

## 12. Observing and monitoring transactions

Monitor the producer, broker coordinator, and downstream consumers:

- Average, p95/p99, and max transaction duration.
- Transactions committed/aborted per second.
- Transaction timeouts and `InvalidTxnTimeoutException` errors.
- Fencing errors such as `ProducerFencedException` or invalid epoch.
- Request latency and coordinator errors such as `NOT_COORDINATOR` or coordinator unavailable.
- Consumer lag and distance between log end offset and Last Stable Offset if your monitoring exposes it.
- Duration `read_committed` consumers make no progress.
- Status/replication of `__transaction_state`.
- Application restart counts and instances where `initTransactions()` takes long.

Exact metric names vary by Kafka version, client, and exporter. Inspect actual JMX/metrics before creating dashboards or alerts. When transactions time out, correlate application logs with broker coordinator logs using timestamps and transactional IDs.

## 13. Procedure for investigating hung or timed-out transactions

1. **Identify the transactional ID:** which producer opened the transaction and which instance owns that ID?
2. **Determine timing:** when did the transaction start, and has it exceeded `transaction.timeout.ms`?
3. **Check the application:** is the process alive, is a thread blocked, experiencing GC pauses, or waiting on an API/database?
4. **Check the coordinator:** which broker is acting as coordinator, and are there `NOT_COORDINATOR` or coordinator unavailable errors?
5. **Check broker config:** does producer timeout exceed `transaction.max.timeout.ms`?
6. **Check the internal topic:** does `__transaction_state` have sufficient ISR, stable leadership, and no replication errors?
7. **Check LSO:** which partition has a long-open transaction stalling `read_committed` consumer progress?
8. **Recovery:** start the right logical producer with the same `transactional.id`, call `initTransactions()`, and wait for recovery to finish.
9. **Verify:** did output commit or abort, did input offsets advance, and did downstream consumers resume reading?
10. **Prevent recurrence:** tune transaction scope, batch size, timeout, or processing duration based on measured metrics.

Do not delete or directly edit `__transaction_state` to resolve a hung transaction. Use producer APIs and coordinator mechanisms to handle transaction state.

## 14. Common mistakes and anti-patterns

| Anti-pattern | Consequence | Proper practice |
|---|---|---|
| Setting `transaction.timeout.ms` higher than broker max | Producer fails to initialize transactions | Check `transaction.max.timeout.ms` before deploying |
| Timeout too short | Valid transactions get aborted by coordinator | Measure p99 duration and batch processing time |
| Timeout too long | Abandoned transactions keep LSO held long | Keep transactions short and set timeout per recovery SLA |
| Using `transaction.timeout.ms` in place of `delivery.timeout.ms` | Fails to address the right timeout stage | Distinguish transaction lifetime from individual record delivery |
| Generating a random `transactional.id` on each restart | New producer does not take over/fence old producer under same ID | Use a stable ID per logical shard when recovery is needed |
| Multiple concurrent instances using the same `transactional.id` | Producers fence each other | Ensure unique IDs across active instances |
| Skipping `initTransactions()` | Transactional producer is not initialized properly | Call once before the first transaction |
| Retrying on an already fenced producer | Every subsequent transaction operation continues failing | Stop the old producer and let the valid instance take over |
| Assuming commit timeout means transaction definitely aborted | May resend already committed output | Recover with the same ID so the coordinator resolves the outcome |
| Keeping transactions open during slow external API calls | LSO is blocked and transactions easily time out | Shorten transactions, use bounded timeouts, and separate external side effects |
| Using `read_uncommitted` for pipelines needing transaction isolation | Consumers may see uncommitted/aborted output | Use `read_committed` |

## 15. Timeout and recovery design checklist

Before deploying a transactional producer to production, confirm:

- `transaction.timeout.ms` fits p99 transaction duration and recovery SLA.
- Producer value does not exceed the broker's `transaction.max.timeout.ms`.
- `request.timeout.ms` and `delivery.timeout.ms` are configured for their own purposes, not confused with transaction timeout.
- `transactional.id` is stable per logical shard and unique across active producers.
- Producer calls `initTransactions()` once at startup.
- Procedures exist to handle `ProducerFencedException` and fatal errors.
- Unknown commit outcomes are recovered using the same `transactional.id`.
- Input offsets are sent via `sendOffsetsToTransaction()`.
- Downstream consumers use `read_committed` when needing to read only committed transactions.
- `__transaction_state` has suitable replication/min ISR.
- Transactions do not wrap unnecessarily long non-Kafka operations.
- Metrics exist for transaction duration, aborts, timeouts, fencing, LSO, and consumer lag.
- Tested crashes before commit, during commit, and after commit.
- Database/HTTP side effects have separate inbox/outbox or idempotency if outside the Kafka transaction.

## 16. Self-check questions

1. What does `transaction.timeout.ms` limit and what does it not limit?
2. Why must the producer timeout be less than or equal to the broker's `transaction.max.timeout.ms`?
3. How does `transaction.timeout.ms` differ from `request.timeout.ms` and `delivery.timeout.ms`?
4. Where does the transaction coordinator store transaction state?
5. What happens if the application crashes after sending output but before commit?
6. If the application crashes after sending a commit request but before receiving the response, can you conclude the transaction aborted?
7. How does `transactional.id` help a new producer take over?
8. Why must two active producers not share the same `transactional.id`?
9. What does `ProducerFencedException` signal and how should the application react?
10. What role does `initTransactions()` play when a producer restarts?
11. Why can a long-open transaction block `read_committed` consumers at LSO?
12. What are the risks of transaction timeouts that are too short vs. too long?
13. Which mechanism does coordinator failover rely on to recover transaction state?
14. Why can a Kafka transaction not roll back database or HTTP side effects?

## Conclusion

`transaction.timeout.ms` limits how long a Kafka transaction is allowed to remain open; brokers enforce the `transaction.max.timeout.ms` ceiling to protect coordinators and downstream consumers. When an application crashes mid-transaction, the coordinator can abort the abandoned transaction; when a producer restarts with the same `transactional.id`, `initTransactions()` performs fencing and recovery before allowing new transactions. This mechanism keeps Kafka output and input offsets consistent, while `read_committed` consumers read only committed data behind LSO. Good design requires short transactions, metric-driven timeouts, stable IDs per logical producer, and clear recovery procedures.
