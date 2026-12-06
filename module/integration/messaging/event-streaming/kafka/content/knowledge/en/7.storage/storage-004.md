# Log End Offset, High Watermark, and Last Stable Offset

In the **KAFKA** module, learners build event streaming systems with Apache Kafka—from topics, partitions, offsets, producers, and consumer groups to replication, KRaft, Java/Spring Kafka, retries, ordering, transactions, Kafka Connect/Streams, and cluster operations. This lesson explains three critical offset milestones in a partition: **Log End Offset (LEO)**, **High Watermark (HW)**, and **Last Stable Offset (LSO)**.

These three milestones answer three distinct questions: how far a replica has written, what data has been confirmed by replication, and how far a consumer reading in `read_committed` mode can see data. Properly distinguishing them helps you diagnose replication lag, understand what data remains readable after failover, and avoid confusion when Kafka transactions are still open.

## 1. Learning Objectives

After this lesson, you will be able to:

- Define LEO, HW, and LSO within the scope of a partition.
- Distinguish a replica's local write position from the boundary of replication-confirmed data.
- Explain why a leader's LEO can be greater than HW.
- Describe how followers fetch records and how HW advances when replicas catch up.
- Explain the impact of HW on data readability and recovery during leader changes.
- Describe how open transactions keep LSO below HW.
- Distinguish the data readable by `read_uncommitted` versus `read_committed` consumers.
- Use Kafka CLI, AdminClient, and appropriate metrics to observe offset milestones, while recognizing each tool's limitations.

## 2. Three Offset Milestones in a Partition

Kafka stores each partition's data as a log. Producers send records to the partition leader; followers replicate the log from the leader. Each replica maintains a local write position, while Kafka tracks boundaries for replication and consumers.

Three concepts to distinguish:

| Milestone | Full Name | Meaning |
|---|---|---|
| LEO | Log End Offset | The next offset that a replica will write into its own log. |
| HW | High Watermark | The exclusive boundary of data confirmed by replication in the partition; regular consumers do not read past this point. |
| LSO | Last Stable Offset | The exclusive boundary that a `read_committed` consumer can read when considering incomplete transactions. |

All three are evaluated per partition. A topic with multiple partitions has separate milestones for each partition; there is no single global LEO, HW, or LSO representing an entire topic.

### 2.1. Log End Offset (LEO)

LEO is the next position a replica will use when writing another record. If a replica has written offsets 0 through 9, that replica's LEO is 10.

LEO is tracked separately per replica:

- The leader has the leader's LEO.
- Each follower has its local follower LEO.
- A follower that has not yet fetched or written all data from the leader can have a lower LEO than the leader.

Example:

~~~text
Partition orders-0

Leader:
  Record offsets: 0 1 2 3 4 5 6 7 8 9
  LEO = 10

Follower A:
  Record offsets: 0 1 2 3 4 5 6 7
  LEO = 8

Follower B:
  Record offsets: 0 1 2 3 4 5 6 7 8 9
  LEO = 10
~~~

LEO is a local write position. It does not automatically mean every record before LEO has been replicated to other replicas or is ready for every consumer.

### 2.2. High Watermark (HW)

HW is the exclusive offset boundary for the portion of the log confirmed by replication across the In-Sync Replicas (ISR) set. Specifically, records with offsets lower than HW have been confirmed by replicas currently in the ISR according to replication progress; the offset equal to HW is the next position after that confirmed portion.

Suppose:

- Leader LEO = 10.
- Follower A LEO = 8.
- Follower B LEO = 10.
- All three replicas are in the ISR.

In this simplified example, HW cannot exceed 8 because Follower A has only written up to next position 8. Records at offsets 0 through 7 have been confirmed across the ISR; records at offsets 8 and 9 have not yet been confirmed on Follower A.

~~~text
Partition orders-0

Leader LEO     = 10
Follower A LEO = 8
Follower B LEO = 10
High Watermark = 8

Offsets:
  0 1 2 3 4 5 6 7 | 8 9
  <--- below HW --->  <--- not yet confirmed by HW --->
~~~

In the example, regular consumers can read records below HW—offsets 0 through 7. Records 8 and 9 may already exist on the leader, but are not yet part of the log confirmed by HW.

When Follower A fetches and finishes writing records 8 and 9, Follower A's LEO increases to 10. Provided ISR conditions remain satisfied, HW can advance to 10.

**Key takeaway:** LEO indicates how far a replica has written locally; HW indicates the confirmed replication boundary. The two milestones can differ while followers are catching up.

### 2.3. Last Stable Offset (LSO)

LSO relates to Kafka transactions. For consumers configured with **isolation.level=read_committed**, Kafka does not return records past the boundary of the earliest incomplete transaction in the partition.

- If there are no open transactions, LSO generally equals HW.
- If there is an open transaction, LSO is the boundary at the first offset of the earliest incomplete transaction.
- A `read_committed` consumer only reads up to before LSO and skips records belonging to aborted transactions.

For example, a partition has HW equal to 10, but a transaction starts at offset 6 and has not yet committed or aborted:

~~~text
Partition orders-0

Offsets:
  0 1 2 3 4 5 | 6 7 8 9
  <--- stable ---> <--- open transaction / beyond it --->

HW  = 10
LSO = 6
~~~

A **read_uncommitted** consumer can read data up to before HW, including records belonging to incomplete transactions. A **read_committed** consumer only reads up to before LSO, so in this example it can only read offsets 0 through 5.

Once the transaction commits or aborts and the transaction marker is written, LSO can advance. If no other open transactions remain, LSO catches up to HW.

## 3. Relationship Between LEO, HW, and LSO

During normal observation on a leader, you can picture the ordering of boundaries:

\[
LSO \leq HW \leq LEO
\]

- LEO is the replica's next local write position.
- HW does not exceed the portion of the log confirmed across the ISR.
- LSO does not exceed HW and can be lower than HW if an open transaction exists.

This relationship describes a partition leader's milestones in normal operating state. Each follower's LEO may differ from the leader's LEO; when leadership changes, logs are recovered and milestones may be recalculated based on the elected replica.

Combined example:

~~~text
Partition orders-0

LEO = 15
HW  = 12
LSO = 8

Offsets:
  0 1 2 3 4 5 6 7 | 8 9 10 11 | 12 13 14
  <--- read_committed --->  <--- readable by read_uncommitted --->
                            <--- beyond HW, not yet confirmed --->
~~~

In the example:

- Offsets 0 through 7 are before LSO, so they can be read by a `read_committed` consumer after filtering aborted records.
- Offsets 8 through 11 are below HW but at or above LSO; `read_uncommitted` can read them, while `read_committed` must wait for the earliest transaction to complete.
- Offsets 12 through 14 are at or above HW; they are not part of the normal confirmed readable region.

Comparison table:

| Question | Milestone that answers it |
|---|---|
| What is the next position this replica will write to? | That replica's LEO |
| Which portion of the log has been confirmed by ISR replication? | HW |
| How far can a `read_uncommitted` consumer read? | Before HW |
| How far can a `read_committed` consumer read? | Before LSO |
| Where does the earliest open transaction start? | LSO is typically held at the first offset of that transaction |

## 4. How Does Replication Advance HW?

Each partition has one leader and may have multiple followers. Producers send records to the leader. Followers actively fetch data from the leader and write it to their local logs.

General flow:

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant L as Partition Leader
    participant F1 as Follower A
    participant F2 as Follower B
    participant C as Consumer

    P->>L: Produce records
    L->>L: Append record, advance LEO
    F1->>L: Fetch records
    L-->>F1: Return new records
    F1->>F1: Append records, advance LEO
    F2->>L: Fetch records
    L-->>F2: Return new records
    F2->>F2: Append records, advance LEO
    L->>L: Update HW when ISR confirms
    L-->>C: Serve data only within HW boundary
~~~

Main steps:

1. Producer sends a batch to the leader.
2. Leader appends the batch to its local log and leader's LEO increases.
3. Followers fetch data from the leader at each replica's fetch position.
4. Followers append data to their local logs and update their own LEOs.
5. Once replicas in the ISR have caught up to a boundary, the leader can update HW to that boundary.
6. Consumers read data within the allowed range according to their isolation level.

Updating HW is not as simple as taking the highest LEO. If a follower is still in the ISR but has not caught up, HW must wait. If a follower fails to catch up within the configured time, the broker can remove that follower from the ISR; after the ISR changes, HW update eligibility is re-evaluated against the new ISR set.

### 4.1. Example of HW advancing

Initially:

| Replica | LEO |
|---|---:|
| Leader | 10 |
| Follower A | 8 |
| Follower B | 10 |
| HW | 8 |

Follower A fetches and appends two more records:

| Replica | LEO |
|---|---:|
| Leader | 10 |
| Follower A | 10 |
| Follower B | 10 |
| HW | 10 |

Once Follower A catches up, the log up through offset 9 is confirmed across the ISR and HW advances to 10.

### 4.2. Why can a follower be removed from the ISR?

A follower can fall behind due to:

- Inter-broker network interruptions or high latency.
- Follower broker lacking CPU, RAM, or disk I/O capacity.
- Congested or nearly full disk.
- Follower restarting and needing to catch up on the log.
- Leader or follower broker overloaded by sudden throughput spikes.

Kafka monitors each follower's ability to keep up and can remove out-of-sync replicas from the ISR. When a follower recovers, it must fetch enough data to catch up before being added back into the ISR.

Do not look solely at the leader's LEO to conclude a cluster is healthy. Observe ISR, under-replicated partitions, offline partitions, and replication lag.

## 5. HW, Producer Acknowledgments, and Data Durability

The producer **acks** configuration determines what level of acknowledgment the producer waits for:

- **acks=0:** producer does not wait for the broker to acknowledge records.
- **acks=1:** leader acknowledges after appending to its local log.
- **acks=all** (or **-1**): leader waits for the required replicas according to ISR and **min.insync.replicas** policies before returning success.

**acks=all** does not mean every broker in the cluster must acknowledge. It relates to the partition's ISR set and the **min.insync.replicas** threshold.

Example:

- Replication factor = 3.
- ISR currently has 3 replicas.
- `min.insync.replicas = 2`.
- Producer uses `acks=all`.

Under normal conditions, the leader must ensure write requests satisfy the ISR policy. If the ISR shrinks to 1, write requests with `acks=all` may be rejected because the minimum ISR is not met.

HW is the confirmed replication boundary; producer acknowledgments and HW are closely related, but should not be treated as the exact same concept. The producer receives request results according to the `acks` mechanism, whereas HW represents the replication progress managed by the broker for the partition.

Common configurations:

| Configuration | Role |
|---|---|
| replication.factor | Number of replicas assigned to a partition. |
| min.insync.replicas | Minimum number of replicas in the ISR required to accept writes with `acks=all`. |
| acks | Level of acknowledgment requested by the producer. |
| replica.lag.time.max.ms | Time threshold related to considering a follower out of sync with the leader; verify exact name and behavior per Kafka version. |

A configuration with a high replication factor but an overly low `min.insync.replicas` can still accept writes with lower redundancy than intended. Choose replication factor, min ISR, and `acks` together according to durability and availability requirements.

## 6. HW and Recovery When Leadership Changes

Suppose the old leader had LEO equal to 15, while HW was only 12. Records at offsets 12 through 14 were appended on the leader, but had not yet been confirmed by replication up to the HW boundary.

If the old leader is lost and an in-sync replica is elected as the new leader, Kafka recovers the partition according to the confirmed log state. Records beyond HW are not guaranteed to survive a leader change; they may be truncated during recovery if they are absent on the elected replica.

~~~text
Before failure:

Old leader:
  LEO = 15
  HW  = 12
  offsets 12, 13, 14 not yet confirmed by HW

Follower elected as leader:
  LEO = 12
  HW  = 12

After recovery:
  New leader continues from the confirmed log boundary.
~~~

This is why producer acknowledgments, ISR, and HW matter for durability. When unclean leader election is enabled, Kafka may elect a replica outside the ISR if no ISR replicas remain available; this choice increases availability, but risks losing previously confirmed data. In systems requiring high durability, understand unclean leader election policy and failure domains.

## 7. LSO and Kafka Transactions

LSO only matters when considering transactions and consumer isolation. Each partition tracks open transactions that affect stable readability.

Suppose a producer starts transaction T1 and writes two records to partition `orders-0`:

- Offset 5: OrderPaid.
- Offset 6: OrderReadyToShip.

The producer has not yet committed or aborted. Meanwhile, another producer may write a non-transactional record at offset 7. Even if HW has advanced to 8, LSO may still be held at offset 5 because T1 is the earliest incomplete transaction.

~~~text
Partition orders-0

Offset 0-4 : stable records
Offset 5   : T1 begins
Offset 6   : record belonging to T1
Offset 7   : non-T1 record
HW = 8
LSO = 5
~~~

A **read_uncommitted** consumer can read records below HW, including T1's records while the transaction is still incomplete. A **read_committed** consumer stops before LSO and therefore cannot read offset 5 onward yet.

When T1 commits:

1. The transaction coordinator records the commit decision.
2. The coordinator instructs the partition leader to write a commit marker.
3. The partition updates the transaction state.
4. LSO can advance—in this example up to HW if no other incomplete transactions remain.
5. `read_committed` consumers continue reading stable data.

When T1 aborts, an abort marker is written and `read_committed` consumers skip records belonging to T1. Once the transaction finishes, LSO can also advance so consumers can read subsequent records.

### 7.1. A single transaction can span multiple partitions

A transaction can write to multiple partitions. Each partition has its own LSO, depending on incomplete transactions that have records in that partition.

The transaction coordinator manages the overall decision of the transaction, while each partition stores the markers and state needed to serve consumers. Consequently, LSO values across partitions involved in the same transaction do not necessarily have the same numeric value.

### 7.2. Long-running open transactions

A stalled transaction can pin LSO at one position for a long time. `read_committed` consumers on that partition cannot read past this boundary, even when many subsequent records have been written and HW continues advancing.

Potential consequences include:

- Increased data-observation latency for `read_committed` consumers.
- Rising consumer lag even though the broker keeps receiving records.
- Records behind the incomplete transaction being held back from `read_committed`.
- Downstream processors falling behind producer rates.

Therefore, keep transactions short, configure reasonable timeouts, and monitor transaction duration, abort rates, LSO, and consumer lag.

## 8. Two Read Modes: read_uncommitted and read_committed

Kafka consumers have the **isolation.level** property:

| Isolation level | Read boundary | Aborted transactions |
|---|---|---|
| read_uncommitted | Before HW | Can see records belonging to incomplete or aborted transactions. |
| read_committed | Before LSO | Skips records belonging to aborted transactions; returns only non-transactional records and records from committed transactions. |

Java configuration example:

~~~java
Properties properties = new Properties();

properties.put(
    ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
    "localhost:9092"
);
properties.put(
    ConsumerConfig.GROUP_ID_CONFIG,
    "orders-reader"
);
properties.put(
    ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class.getName()
);
properties.put(
    ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class.getName()
);
properties.put(
    ConsumerConfig.ISOLATION_LEVEL_CONFIG,
    "read_committed"
);
~~~

If a consumer reads output from a transactional producer and the business logic only accepts committed results, configure `read_committed`. If `read_uncommitted` is used, the consumer may see records that the producer later aborts.

Both modes are bounded by what the broker allows to be read; `read_committed` adds the LSO boundary so it does not cross incomplete transactions.

## 9. Observing Offsets with Kafka CLI

Not every Kafka CLI directly displays LEO, HW, and LSO. Understand which type of offset a tool returns before drawing conclusions from the numbers.

### 9.1. Viewing leaders, replicas, and ISR

Linux or macOS:

~~~bash
bin/kafka-topics.sh --bootstrap-server localhost:9092 --describe --topic orders
~~~

Windows PowerShell:

~~~powershell
.\bin\windows\kafka-topics.bat --bootstrap-server localhost:9092 --describe --topic orders
~~~

Topic describe output typically includes:

- Partition ID.
- Leader broker.
- Replica list.
- ISR list.

This command helps inspect replica and ISR state. It is not a command for directly reading HW or LSO.

### 9.2. Viewing log end offsets

Some Kafka distributions include **kafka-get-offsets**:

Linux or macOS:

~~~bash
bin/kafka-get-offsets.sh --bootstrap-server localhost:9092 --topic orders --time -1
~~~

Windows PowerShell:

~~~powershell
.\bin\windows\kafka-get-offsets.bat --bootstrap-server localhost:9092 --topic orders --time -1
~~~

**--time -1** requests the latest position; **--time -2** typically requests the earliest. These are start/end offsets queried by the tool via API—do not assume the result represents HW or LSO by default. Script names and flags may vary across Kafka versions.

### 9.3. Viewing consumer groups and lag

Linux or macOS:

~~~bash
bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 --describe --group orders-reader
~~~

Windows PowerShell:

~~~powershell
.\bin\windows\kafka-consumer-groups.bat --bootstrap-server localhost:9092 --describe --group orders-reader
~~~

Output typically includes `CURRENT-OFFSET`, `LOG-END-OFFSET`, and `LAG`. This is useful for monitoring group progress relative to the log end offset queried by the tool. Do not interpret `LOG-END-OFFSET` or `LAG` in this output as HW or LSO unless the tool explicitly documents it as such.

### 9.4. Limitations of Kafka Consumer and Admin APIs

Java's **KafkaConsumer.beginningOffsets()** and **endOffsets()**, or AdminClient's **listOffsets()** with **OffsetSpec.earliest()**/**latest()**, are useful for obtaining start and end log positions for partitions.

Example with AdminClient:

~~~java
Map<TopicPartition, OffsetSpec> request = new HashMap<>();

request.put(
    new TopicPartition("orders", 0),
    OffsetSpec.latest()
);

Map<TopicPartition, ListOffsetsResult.ListOffsetsResultInfo> result =
    adminClient.listOffsets(request).all().get();

result.forEach((partition, info) ->
    System.out.printf(
        "topic=%s partition=%d latestOffset=%d%n",
        partition.topic(),
        partition.partition(),
        info.offset()
    )
);
~~~

This API helps observe the latest offset, typically corresponding to the log end offset returned by the broker. Standard Consumer APIs do not provide a general method to directly read both HW and LSO for every partition. Do not label an `endOffsets()` value as the high watermark without a verified data source.

For deeper visibility, combine broker metrics, broker logs, Kafka monitoring tools, and APIs appropriate to the running version. Metric names, how LSO/HW are exposed, and level of detail may vary by version or management platform.

## 10. Operational Metrics to Monitor

These three offset milestones help analyze various categories of issues:

| Signal | Indication | Investigation direction |
|---|---|---|
| Leader LEO rises rapidly, follower LEO lags | Follower is not keeping up with write rate. | Check network, disk I/O, CPU, and fetch lag. |
| HW lags far behind leader LEO | Portion of log written on leader has not yet been confirmed by ISR. | Check replica lag, ISR, and slow brokers. |
| ISR repeatedly shrinks | Replicas are frequently removed from ISR. | Check broker restarts, network, storage, and replica lag configs. |
| LSO remains below HW for long periods | Incomplete transaction is holding back the stable read boundary. | Check transaction duration, failing producers, and timeouts. |
| `read_committed` consumer lag increases | Consumer cannot read past LSO or processing is slow. | Compare LSO/HW, transaction state, throughput, and consumer processing time. |
| Under-replicated partitions increase | Replicas are not in ISR or have not caught up. | Check broker health, partition reassignments, and cluster load. |

Do not rely on a single metric to conclude data loss. Cross-check leader, ISR, replica LEO, HW, LSO, producer acknowledgments, and consumer isolation level.

## 11. Real-World Scenario: Analyzing a Lagging Consumer

Suppose a system has the following illustrative numbers for partition `orders-0`:

| Milestone | Value |
|---|---:|
| Leader LEO | 50,000 |
| High Watermark | 49,980 |
| Last Stable Offset | 49,500 |
| Consumer committed offset | 49,300 |

We can analyze:

1. The leader has written up to next position 50,000.
2. HW is at 49,980, so there is a 20-offset gap between leader LEO and the replication-confirmed region.
3. LSO is at 49,500—480 offsets below HW. This suggests an earliest incomplete transaction is holding the `read_committed` boundary there.
4. The consumer group has committed position 49,300, 200 offsets below LSO. The consumer can still read stable data within this range, though processing speed still warrants inspection.
5. If the consumer uses `read_committed`, it cannot read past LSO until the transaction finishes.

Action plan:

- Check whether a transactional producer is stalled or holding a transaction open too long.
- Check transaction timeouts and coordinator errors.
- Check ISR, follower fetches, and the broker acting as leader.
- Verify consumer isolation level and processing rate.
- Monitor milestones after the transaction commits/aborts and followers catch up.

This example shows that consumer lag can stem from slow processing, slow replication, or incomplete transactions. Separate each cause rather than merely adding more consumers.

## 12. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| LEO is the same as HW. | LEO is a replica's local write position; HW is the replication-confirmed boundary. |
| Once a record is on the leader, every consumer can read it. | Regular consumers are bounded by HW; `read_committed` is further bounded by LSO. |
| HW equals the offset of the last committed record. | HW is generally an exclusive boundary—the next position after the confirmed log portion. |
| LSO always equals HW. | LSO can be lower than HW while an incomplete transaction exists. |
| `read_committed` only reads transactional records. | It reads both non-transactional records and records from committed transactions, while skipping aborted records. |
| `kafka-consumer-groups --describe` directly displays HW and LSO. | The tool generally displays committed offset, log end offset, and lag; it does not default to HW/LSO. |
| A producer receiving an ACK means every replica in the cluster has written. | Acknowledgment guarantees depend on `acks` and ISR, not all brokers in the cluster. |
| LEO higher than HW means data is definitely lost. | This can be temporary replication lag; data beyond HW is simply not guaranteed across a leader change. |

## 13. Hands-On Exercises

### Exercise 1: Observe LEO and HW through replication

Create a topic with one partition and replication factor 2 or 3 in a multi-broker lab cluster.

1. Continuously send records to the topic.
2. Use `kafka-topics --describe` to monitor the leader and ISR.
3. Observe each broker's replica metrics/logs using available monitoring tools.
4. Record the leader and follower LEOs at several points in time.
5. Explain why HW can be lower than the leader's LEO when a follower has not caught up.

Do not stop production brokers or induce faults on shared clusters for exercises. Use an isolated lab environment to test slow followers or broker restarts.

### Exercise 2: Observe LSO with an open transaction

1. Create a test topic with one partition.
2. Start a transactional producer.
3. Begin a transaction and send a record.
4. Leave the transaction uncommitted and unaborted.
5. Run two consumers: one using `read_uncommitted`, one using `read_committed`.
6. Send additional records after the transaction from an appropriate stream to observe the read boundaries.
7. Commit or abort the transaction and observe the `read_committed` consumer resume reading.

Record the difference between HW and LSO while the transaction is open.

### Exercise 3: Incident analysis

A partition has these numbers:

~~~text
Leader LEO = 1200
Follower A LEO = 1200
Follower B LEO = 1170
HW = 1170
LSO = 1100
~~~

Answer:

1. Which replica is lagging?
2. Why has HW not advanced to 1200 if all three replicas are still in the ISR?
3. What does LSO being lower than HW suggest?
4. Up to what boundary can a `read_uncommitted` consumer read?
5. Up to what boundary can a `read_committed` consumer read?
6. Which metrics or logs should be inspected before concluding data loss?

### Exercise 4: Reading CLI outputs

Run `kafka-topics --describe`, `kafka-get-offsets`, and `kafka-consumer-groups --describe` on the same topic. Document what information each command provides and what cannot be directly inferred from the output.

## 14. Self-Check Questions

1. What position in a replica's log does LEO represent?
2. Why can a partition have different LEOs between its leader and followers?
3. What does HW signify for replication-confirmed data?
4. Why does HW generally not exceed the lowest LEO among replicas in the ISR in a basic replication example?
5. Under what condition is LSO determined?
6. When there are no open transactions, what is the typical relationship between LSO and HW?
7. In what read boundary do `read_uncommitted` and `read_committed` consumers differ?
8. Why can a long-open transaction slow down `read_committed` consumers?
9. Are records beyond HW guaranteed to survive a leader change?
10. Why should `endOffsets()` not be called HW or LSO?
11. Does `acks=all` mean every broker in the cluster must acknowledge?
12. When consumer lag increases, which milestones and metrics should be cross-checked?

## Conclusion

LEO, HW, and LSO are three distinct boundaries within a partition. LEO indicates a replica's next local write position; HW defines the portion of the log confirmed by replication; LSO limits the data a `read_committed` consumer can read when incomplete transactions exist.

When followers catch up, HW can advance. When transactions commit or abort, LSO can advance so `read_committed` consumers resume reading. In operations, combine these milestones with ISR, producer `acks`, transaction duration, and consumer lag to analyze replication, durability, and read latency.

## Key Terms to Remember

| Term | Meaning |
|---|---|
| LEO (Log End Offset) | The next position a replica will write to in its local log. |
| HW (High Watermark) | Exclusive boundary of the log portion confirmed by ISR replication. |
| LSO (Last Stable Offset) | Exclusive boundary for `read_committed` consumers, held back by the earliest incomplete transaction. |
| ISR | Set of replicas considered in-sync with the leader under Kafka's conditions. |
| Leader | Replica handling primary write/read requests for a partition. |
| Follower | Replica fetching and copying the log from the leader. |
| Transaction marker | Control record marking the commit or abort of a transaction. |
| read_uncommitted | Isolation level allowing reads of incomplete or aborted transactional records, within HW. |
| read_committed | Isolation level returning only non-transactional records or records from committed transactions, within LSO. |
| Consumer lag | Difference between a consumer group's progress and the end of the log as calculated by the tool. |
