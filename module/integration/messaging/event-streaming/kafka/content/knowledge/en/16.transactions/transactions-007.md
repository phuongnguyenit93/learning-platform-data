# Transaction Markers, Last Stable Offset, and Unfinished Transactions

Kafka transactions allow a producer to write a group of records across multiple partitions and conclude that group with a commit or abort. So consumers know which records have been confirmed, Kafka writes **transaction markers** into the logs of participating partitions. Together with the transaction state managed by the coordinator, these markers form the boundary between stable data and data still awaiting a decision.

That boundary is called the **Last Stable Offset (LSO)**. For consumers using `isolation.level=read_committed`, Kafka only returns records located before the LSO. Therefore, a transaction kept open too long can prevent consumers from reading subsequent records, even if those records have already been written and replication has progressed. Understanding transaction markers, LSO, and unfinished transactions helps diagnose situations where a consumer appears stuck or lag does not decrease.

## 1. What does a Kafka transaction include?

A transactional producer can write records to one or more topic-partitions within the same transaction. The application begins a transaction, sends records, and then chooses one of two outcomes:

- **Commit:** confirms the records in the transaction as valid data and allows `read_committed` consumers to see them.
- **Abort:** cancels the transaction; `read_committed` consumers skip data records belonging to that transaction.

Kafka uses a transaction coordinator to manage the transaction lifecycle. The producer is identified by `transactional.id`; the coordinator assigns or manages the corresponding `producerId` and epoch, tracks participating partitions, and decides transaction state.

With consume-transform-produce flows, the producer can also include input offsets in the same transaction using `sendOffsetsToTransaction()`. Output records and input offsets then commit together within the scope of the Kafka transaction. This avoids cases where output is committed yet input offsets are not, or input offsets advance while output is aborted.

## 2. What is a transaction marker?

When a transaction finishes, Kafka writes a **control record** (transaction marker) to the relevant partitions. The marker indicates whether the transaction committed or aborted. This is internal Kafka metadata, not a business event sent by the application.

Two important marker types:

| Marker | Meaning |
|---|---|
| `COMMIT` | Transaction finished successfully; the transaction's data records are considered committed |
| `ABORT` | Transaction was canceled; data records belonging to the transaction are not returned to `read_committed` consumers |

Markers are written into the logs of partitions participating in the transaction. Kafka also stores transaction coordination state in the internal topic `__transaction_state`. When `sendOffsetsToTransaction()` is used, the relevant group offsets are written to `__consumer_offsets` under the transaction mechanism.

### Markers are not business records

Application consumers do not receive markers as ordinary `ConsumerRecord` instances. The Kafka client handles control records internally and filters them out of data returned to the application. Therefore, applications do not need to parse markers themselves to know whether an event committed or aborted.

Markers still occupy positions in the log and affect offsets. Consequently, the offsets of records seen by the application may be non-contiguous. For example, a consumer reads offset 10 and then offset 12; offset 11 may be a control record or a record filtered out due to an aborted transaction. Never assume the next offset always equals the last read offset plus one in every data stream.

## 3. What is the Last Stable Offset (LSO)?

LSO is the highest boundary that a `read_committed` consumer can safely read on a partition. In other words, every record with an offset smaller than LSO lies before the earliest unfinished transaction on that partition. Records at LSO and beyond are not yet considered stable for `read_committed` consumers.

If a partition has no open transactions, LSO usually equals the High Watermark (HW). If an open transaction exists, LSO is held at the start offset of the earliest open transaction whose completion marker has not yet been fully recorded for that partition.

Three things to remember about LSO:

- It is determined individually per partition, not as a single offset across an entire topic.
- It can be lower than HW because a transaction is still open.
- It advances once the transaction is committed or aborted and the corresponding marker is written to the log.

Suppose a partition has the following log:

| Offset | Content | Status |
|---:|---|---|
| 100 | `OrderCreated` non-transactional | Readable |
| 101 | `PaymentAuthorized` belonging to transaction T1 | T1 is open |
| 102 | `InventoryReserved` non-transactional | Located after T1 |
| 103 | `NotificationRequested` non-transactional | Located after T1 |

While T1 remains open, the partition's LSO is 101. A `read_committed` consumer can read the record at offset 100, but cannot read offsets 101, 102, or 103. Even though offsets 102 and 103 do not belong to T1, they lie after an unfinished transaction and must wait for the stability boundary to advance.

When T1 commits, Kafka writes a commit marker. Once the marker is written and replication meets required conditions, LSO can advance toward HW or to the next open transaction. `read_committed` consumers can then read T1's record and subsequent records, skipping the internal marker.

If T1 aborts, the data record at offset 101 is filtered out from `read_committed` consumers. After the abort marker is written and the stability boundary advances, consumers can read subsequent records such as offsets 102 and 103. Offset 101 remains in log history, but is not returned as committed data.

## 4. Distinguishing LEO, High Watermark, and LSO

These three offset milestones describe three different log states:

| Milestone | Full name | Meaning |
|---|---|---|
| LEO | Log End Offset | Next offset position at the end of a replica's log; reflects data appended to that replica |
| HW | High Watermark | Boundary of data acknowledged by replication per ISR rules; regular consumers do not read past this boundary |
| LSO | Last Stable Offset | Stable data boundary `read_committed` consumers are allowed to read; blocked by unfinished transactions |

Under normal conditions, the leader's LEO is not less than HW; LSO does not exceed HW. For a partition with no open transactions, LSO typically equals HW. When an open transaction exists, LSO can be lower than HW:

```text
Offset increases rightward ---------------------------------------------->

LEO:  --------------------------------------------------------------> 150
HW:   -----------------------------------------------------------> 146
LSO:  -------------------------------> 121
                                      ^
                                      open transaction begins

read_uncommitted: reads replicated data before HW per client semantics
read_committed:   only reads records with offsets smaller than LSO
```

The diagram only illustrates the relationship between boundaries. Actual values change with replication, transaction markers, and partition write activity.

### Why can a consumer be blocked even while HW keeps increasing?

Suppose a producer writes new records after an open transaction. Brokers can continue appending and replicating those records, causing HW to advance. Yet `read_committed` consumers still cannot move past the LSO held at the start of the open transaction. Thus, HW increasing does not mean new data is ready for `read_committed` consumers.

## 5. `read_committed` and `read_uncommitted`

Consumers choose an isolation level to decide how they view transactional data:

| Isolation level | Data the consumer can receive | When to use |
|---|---|---|
| `read_uncommitted` | Can receive data records belonging to unfinished or aborted transactions as long as they are within the readable fetch range; control markers are still handled internally by the client | Flows that do not require seeing only committed transaction data |
| `read_committed` | Receives only non-transactional records and records from committed transactions before LSO; records from aborted transactions are filtered out | Pipelines that must not see uncommitted or aborted transactional data |

Java Consumer configuration:

```java
props.put(ConsumerConfig.ISOLATION_LEVEL_CONFIG, "read_committed");
```

Or:

```properties
isolation.level=read_committed
```

`read_committed` does not make a producer transactional and does not create transactions. It only determines how a consumer observes transactional data. Producers must still use `transactional.id`, `initTransactions()`, `beginTransaction()`, and commit/abort properly to create transactions.

### Aborted records can still occupy offsets

When a transaction aborts, Kafka does not immediately physically delete the written data records. `read_committed` consumers skip them using transaction metadata and abort markers. Therefore:

- Offsets can have gaps among the records a consumer receives.
- `read_uncommitted` can see records belonging to aborted transactions.
- `read_committed` does not return aborted records, yet advances past their positions when the LSO boundary allows.
- Do not calculate the number of processed records by subtracting the previous offset from the current offset without accounting for control records and aborted records.

## 6. How does an open transaction hold back LSO?

When a producer calls `beginTransaction()` and sends a record to a partition, the transaction is registered with the coordinator and the partition becomes part of the transaction. Until the coordinator completes commit or abort and the marker is written to the partition, LSO can be held at the first offset of that transaction.

An open transaction can linger because:

- The application called `beginTransaction()` and hung before calling `commitTransaction()` or `abortTransaction()`.
- The producer is waiting on a database, HTTP API, or another service while the transaction remains open.
- A thread forgot to end the transaction when an exception occurred.
- The producer lost connection or the process stopped mid-transaction.
- The transaction coordinator is recovering state or sending markers to partitions.
- `transaction.timeout.ms` is set too high, causing failed transactions to wait long before timing out.

An open transaction on one partition can block `read_committed` consumers of that partition, even if subsequent records are non-transactional or belong to another completed transaction. Other partitions not participating in the transaction can still have normal LSOs and continue being read.

If a transaction writes to multiple partitions, each partition has its own LSO boundary. The transaction coordinator manages overall state and sends markers to participating partitions; LSO on each partition advances once its respective marker is recorded.

## 7. Transaction lifecycle and where markers are written

A simple transactional producer flow:

```mermaid
sequenceDiagram
    participant App as Application
    participant P as Transactional Producer
    participant C as Transaction Coordinator
    participant L as Partition Leader
    App->>P: initTransactions()
    P->>C: Register producer / epoch
    App->>P: beginTransaction()
    App->>P: send(record)
    P->>C: Add partition to transaction
    P->>L: Produce transactional batch
    L-->>P: Append acknowledgement
    App->>P: commitTransaction()
    P->>C: End transaction: COMMIT
    C->>L: Write COMMIT marker
    L-->>C: Marker replicated/acknowledged
    C-->>P: Transaction completed
```

This is a conceptual diagram. Request details and internal states may vary by Kafka version, but the core roles remain the producer, transaction coordinator, partition leaders, and markers in the log.

For aborts, the coordinator writes an abort marker instead of a commit marker. `read_committed` consumers use markers and transaction metadata to filter out data records belonging to canceled transactions.

### `__transaction_state`

Kafka stores transaction state metadata in the internal topic `__transaction_state`. This information helps the coordinator recover transactions after a coordinator broker changes or restarts. Do not modify this topic directly with application producers/consumers and do not delete its data to "unstick" LSO.

### Transactional offset commit

In the consume-transform-produce model, `sendOffsetsToTransaction()` adds input offsets into the transaction. When the transaction commits, output records and offsets commit together. If the transaction aborts, output is not visible to `read_committed` consumers and input offsets do not advance as an independent commit.

This differs from calling `consumer.commitSync()` separately after sending output. Two separate operations create a crash window where input offsets advance while output is uncommitted, or output is committed while input is re-read.

## 8. Java example: committing and aborting transactions

A transactional producer needs a stable `transactional.id` for a logical producer instance and must be initialized for transactions before use:

```java
Properties props = new Properties();
props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
props.put(ProducerConfig.TRANSACTIONAL_ID_CONFIG, "orders-transformer-1");
props.put(ProducerConfig.ACKS_CONFIG, "all");
props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true);

try (KafkaProducer<String, String> producer = new KafkaProducer<>(props)) {
    producer.initTransactions();

    try {
        producer.beginTransaction();

        producer.send(new ProducerRecord<>(
                "orders.processed", "ORD-2048", "OrderValidated"));
        producer.send(new ProducerRecord<>(
                "orders.audit", "ORD-2048", "ValidationCompleted"));

        producer.commitTransaction();
    } catch (Exception e) {
        try {
            producer.abortTransaction();
        } catch (Exception abortError) {
            e.addSuppressed(abortError);
        }
        throw e;
    }
}
```

The example shows a producer sending two records to two topics in a single transaction. In real applications, distinguish recoverable errors from fatal/fenced errors; after certain errors the producer is no longer usable and must be closed/recreated following proper procedures. Do not continue using a producer once its transaction state becomes invalid.

`transactional.id` must be unique among concurrently active producers, yet stable across restarts of the same logical instance so a new producer can take over and fence the old producer. If every application replica uses the same `transactional.id`, they will continually fence one another.

## 9. Consumer example reading only committed transactions

The consumer must set the isolation level:

```java
Properties consumerProps = new Properties();
consumerProps.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
consumerProps.put(ConsumerConfig.GROUP_ID_CONFIG, "orders-projection");
consumerProps.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
consumerProps.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
consumerProps.put(ConsumerConfig.ISOLATION_LEVEL_CONFIG, "read_committed");
```

When polling, the consumer receives only committed records along with non-transactional records located before LSO. If a transaction aborts, data records belonging to that transaction are filtered out. The application does not need to inspect markers manually.

`read_committed` can make consumers appear slow when transactions stay open for a long time. Before changing the isolation level, check open transactions and producer completion times. Switching to `read_uncommitted` can expose uncommitted or aborted data to the application, changing pipeline semantics.

## 10. What happens when a transaction does not finish?

An unfinished transaction holds LSO at its starting offset on the affected partitions. When that happens:

- `read_committed` consumers cannot read records from LSO onward on affected partitions.
- Consumer lag may grow or fail to decrease even though brokers continue receiving and replicating new records.
- Non-transactional records positioned after the transaction are also blocked by the stability boundary.
- Other transactions on that partition may be affected if they lie behind the first open transaction.
- Unrelated partitions can continue operating normally.

Example: a producer opens transaction T1 at offset 500, then writes a regular record at offset 510. T1 neither commits nor aborts. HW advances to 520 while LSO remains at 500. A `read_committed` consumer cannot read the record at offset 510 until T1 finishes and its marker is written.

### Transaction timeout

`transaction.timeout.ms` determines how long the coordinator allows a transaction to remain open before treating it as expired and aborting it. Brokers enforce a maximum limit via `transaction.max.timeout.ms`; a producer timeout request exceeding this limit may be rejected when initializing transactions.

Setting the timeout too short can cause valid transactions to abort under heavy load or when writing to many partitions. Setting it too long can prolong how long LSO is blocked when a producer hangs. Choose the timeout based on p99 transaction processing time, number of participating partitions, network, and time needed by the coordinator to complete markers; do not use a long timeout to hide abandoned transactions.

## 11. How to diagnose a held-back LSO

When a `read_committed` consumer makes no progress, verify offset boundaries and transaction state before concluding the consumer is broken.

### Compare LEO, HW, and LSO

For each partition, determine:

- LEO of leader and followers to assess appended data.
- HW to see how far replication has progressed.
- LSO to see how far `read_committed` consumers are allowed to read.
- Current consumer offset and lag as computed by your monitoring system.

If HW advances while LSO stays stuck for long, an open transaction is a primary cause to investigate. If HW is also stuck, the issue may lie in replication, brokers, or networking rather than just transactions.

### Locate the producer and open transaction

Investigate using these steps:

1. Identify the topic-partition whose LSO is held back.
2. Find the transactional producer writing to that partition via `transactional.id` configuration, application logs, and broker logs.
3. Check whether the application called `beginTransaction()` without reaching `commitTransaction()` or `abortTransaction()`.
4. Check for downstream requests made while the transaction is open, unbounded retries, or hung threads.
5. Check transaction timeout, coordinator status, and fencing errors.
6. Confirm commit/abort markers were written and whether LSO advances once the transaction concludes.

Transaction metric names and presentation vary by Kafka version, exporter, and monitoring platform. Combine broker JMX, broker logs, producer logs, and consumer metrics rather than relying on a single hardcoded metric name.

### Track transaction duration

Applications should log transaction start and end times along with `transactional.id`, correlation ID, topic-partitions, and commit/abort outcome. Monitor open transaction duration, transaction timeout/abort counts, producer fencing errors, and commit latency. Do not log sensitive payloads just to diagnose transactions.

## 12. Common causes of hung transactions

| Cause | Consequence | How to handle |
|---|---|---|
| Exception thrown but code does not abort | Transaction remains open until timeout or producer closes | Use `try/catch` to abort when possible; manage producer lifecycle explicitly |
| Calling HTTP/database while transaction is open | Transaction holds LSO for the entire downstream wait time | Prepare data before the transaction if possible; keep transactions short and bound I/O timeouts |
| `transaction.timeout.ms` too long | LSO can be held long when a producer disappears | Choose timeout from measured processing time and broker maximum |
| Producer hangs or process is killed | No explicit commit/abort from the application | Coordinator handles timeout/recovery; monitor transaction age and logs |
| Multiple instances use the same `transactional.id` | Producers fence each other, transactions fail | Assign a distinct transactional ID per active instance and keep it stable by logical identity |
| Coordinator recovering or markers incomplete | LSO has not advanced despite producer requesting completion | Check coordinator availability, broker logs, and marker propagation |
| Single transaction involves too many partitions | Many partitions affected and marker coordination gets heavier | Keep transactions small, limit partition count and open duration |

## 13. Notes on transaction markers and compaction

A transaction marker is a control record in the partition log. It is not a tombstone of a compacted topic and `cleanup.policy=compact` is not used to manage transaction state. Kafka manages markers according to internal log rules and transaction metadata.

Application consumers must not delete markers, manually write markers, or edit `__transaction_state` to try to push LSO forward. If markers are missing or the coordinator hits errors, resolve via recovery mechanisms and administrative tools suited to your Kafka version; direct manipulation of internal topics can corrupt cluster consistency.

Compaction and retention can still affect application data in a topic, but they are not a fix for an open transaction. An open transaction must be completed by the coordinator or timed out/aborted for LSO to advance.

## 14. Checklist for designing short and safe transactions

- Use a `transactional.id` that is unique across concurrently active producer instances.
- Keep `transactional.id` stable across restarts of the same logical producer when fencing old producers is needed.
- Call `initTransactions()` before starting transactions.
- Every path after `beginTransaction()` must end with commit or abort, except abrupt process loss handled by coordinator recovery/timeout.
- Avoid keeping transactions open while waiting on slow external tasks if they can be prepared beforehand.
- Set suitable downstream I/O timeouts and `transaction.timeout.ms`.
- Limit the number of participating partitions per transaction when business logic permits.
- Use `read_committed` for consumers that must exclude aborted/uncommitted data.
- Monitor LSO, HW, transaction age, commit/abort rate, and producer fencing.
- Test transaction timeouts, producer restarts, coordinator failovers, and abort paths in staging.
- Never manually edit `__transaction_state` or control markers.

## 15. Takeaways

Transaction markers are internal control records indicating whether a transaction committed or aborted. Kafka uses markers and coordinator state to determine which data is stable. **LSO (Last Stable Offset)** is the read boundary for `read_committed` consumers; consumers only receive records with offsets smaller than LSO. LSO normally equals HW when no transactions are open, yet can be held lower than HW by unfinished transactions.

A transaction kept open for a long time can block even non-transactional records behind it on the same partition. When a `read_committed` consumer appears stuck, compare LEO, HW, and LSO, identify the open producer/transaction, and check commit/abort, timeouts, and the coordinator. Keeping transactions short, explicitly concluding every transaction, and monitoring LSO help transactional Kafka pipelines maintain consistency without prolonged latency.
