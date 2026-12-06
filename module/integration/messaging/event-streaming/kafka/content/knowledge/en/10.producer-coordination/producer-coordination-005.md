# acks=0, acks=1, and acks=all

In the **KAFKA** module, learners build event streaming systems with Apache Kafka, understand topics, partitions, offsets, producers, consumer groups, replication, and KRaft; implement Java/Spring Kafka event flows, handle retries, ordering, and transactions; integrate Kafka Connect/Streams; and monitor, tune, and recover clusters. This lesson explains the three producer acknowledgement modes: **acks=0**, **acks=1**, and **acks=all**.

The acks property determines how much broker acknowledgement the producer waits for before considering a send complete. This choice directly affects latency, error detection, and data durability. To understand acks properly, you must consider replication factor, In-Sync Replicas (ISR), and min.insync.replicas together.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain the meaning of acks=0, acks=1, and acks=all.
- Describe how the producer, partition leader, and followers interact when sending records.
- Distinguish replication factor from ISR.
- Explain the role of min.insync.replicas when a producer uses acks=all.
- Predict write outcomes when the number of replicas in ISR changes.
- Recognize NotEnoughReplicas and NotEnoughReplicasAfterAppend errors.
- Configure acks in Java Kafka Producer and Spring Kafka.
- Combine acks=all with an idempotent producer to improve reliability during retries.
- Evaluate trade-offs among latency, throughput, availability, and durability.

## 2. Producer sends records and broker acknowledges

The producer sends records to the partition leader. The leader appends records to the partition's log, and follower replicas then fetch data from the leader via Kafka's replication mechanism.

A record sent successfully through the producer API does not mean a consumer has read or processed it. Acks only controls the acknowledgement level from the Kafka broker for the write request.

Overall flow:

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant L as Partition Leader
    participant F1 as Follower 1
    participant F2 as Follower 2

    P->>L: Produce request
    L->>L: Append record
    L->>F1: Replication via follower fetch
    L->>F2: Replication via follower fetch
    Note over P,F2: ACK timing depends on acks configuration
    L-->>P: Produce response
~~~

Kafka supports three main options:

| Value | Broker acknowledgement | Characteristics |
|---|---|---|
| acks=0 | Producer does not wait for a response from the broker | Low latency; uncertain whether the broker actually appended the record. |
| acks=1 | Partition leader acknowledges after appending to its local log | Faster than acks=all, but records can be lost if the leader fails before another replica replicates them. |
| acks=all or -1 | Leader waits for replicas currently in ISR to acknowledge the write | Higher durability when combined with appropriate replication and min.insync.replicas. |

Acks applies to the producer's write request. For a producer sending batches, the acknowledgement result corresponds to that request/batch; individual records in the batch do not have separate acks levels.

## 3. acks=0: do not wait for broker acknowledgement

With **acks=0**, the producer sends the request and does not wait for the broker to return a Produce response. The client has no confirmation from the broker that the record was appended to the log.

### 3.1. Processing flow

1. The producer creates a record and sends data to the broker.
2. The producer does not wait for an acknowledgement response from the partition leader.
3. The client continues processing subsequent records according to the producer's send mechanism.
4. The application cannot rely on a response to know whether the broker stored the record or rejected the request.

If the broker cannot accept data, the leader is unavailable, or the connection fails after data leaves the producer, the application may not be able to tell whether the record was written.

### 3.2. Advantages and limitations

Advantages:

- Does not have to wait for the broker to send a response.
- Can reduce wait time on the producer side in some workloads.
- Useful for data that can be lost and regenerated, such as some non-critical telemetry.

Limitations:

- Receives no confirmation that the record was appended.
- Difficult to detect write errors on the broker side.
- No reliable basis to retry a record based on broker outcome.
- Unsuitable for business data requiring guarantees such as payments, orders, or balances.

Configuring acks=0 does not mean records are guaranteed to be lost. It means the producer does not wait for acknowledgement and therefore cannot know the write outcome for certain. Some local network errors can still be detected by the client, but broker errors after the request is sent are not reflected through a Produce response.

### 3.3. When to consider acks=0?

Consider it only when:

- Data is low-value or regenerable.
- Losing some records does not corrupt business logic.
- The system prioritizes lower send latency over per-write acknowledgement.
- Another data source exists for recovery if needed.

Do not choose acks=0 solely to boost throughput without measuring the bottleneck. Batching, compression, partitioning, and network configuration also strongly affect throughput.

## 4. acks=1: leader acknowledges after appending

With **acks=1**, the producer waits for the partition leader to acknowledge after the record is appended to the leader's local log.

Followers do not have to acknowledge the record before the leader returns a response to the producer. Followers continue replicating data asynchronously.

### 4.1. Processing flow

1. The producer sends a record to the partition leader.
2. The leader appends the record to its local log.
3. The leader returns a success response to the producer.
4. Followers fetch the record from the leader afterward.
5. As followers catch up, replication progress and the high watermark can advance.

### 4.2. Risk when the leader fails

Suppose a topic has replication factor 3:

- Broker 1 is the leader.
- Broker 2 and Broker 3 are followers.
- The producer sends a record with acks=1.
- Broker 1 appends the record and returns ACK.
- Before followers replicate the record, Broker 1 stops.
- A follower that does not yet have the record is elected as the new leader.

In this situation, a record for which the producer already received an ACK may no longer exist in the new leader's log. Therefore, acks=1 accepts the risk of losing acknowledged records when the leader fails before replication completes.

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant L as Broker 1 (leader)
    participant F as Broker 2 (follower)

    P->>L: Send record R
    L->>L: Append R to log
    L-->>P: Success ACK (acks=1)
    Note over L,F: Follower has not fetched R yet
    L-xF: Broker 1 fails
    Note over P,F: Broker 2 may be elected leader without having R
~~~

This is an example of risk, not something guaranteed to happen on every leader failover. If a follower had already replicated the record before the leader failed, the record can still exist on the new leader.

### 4.3. Advantages and limitations

Advantages:

- Producer receives an acknowledgement response from the leader.
- Does not have to wait for the entire ISR to acknowledge.
- Latency is usually lower than acks=all when follower replication is slow.

Limitations:

- Only confirms appending at the leader.
- Does not guarantee the record has been replicated by followers.
- Acknowledged records can be lost if the leader fails before other replicas catch up.
- Not the most suitable choice when high durability is required.

acks=1 can fit data where a low risk of record loss is acceptable while still needing confirmation that the broker received and appended the data.

## 5. acks=all: wait for the entire ISR to acknowledge

With **acks=all** (equivalent value **acks=-1**), the leader only returns a success response after the replicas currently in the In-Sync Replicas (ISR) have acknowledged writing the record according to Kafka's replication protocol.

Important point: "all" here means **all replicas currently in ISR at the time of the write**, not necessarily all replicas assigned to the partition.

### 5.1. Processing flow

1. The producer sends a record to the leader.
2. The leader appends the record to its log.
3. Followers in ISR fetch and append the record.
4. Kafka tracks replica progress and acknowledgement conditions.
5. Once replicas in ISR satisfy the requirement, the leader returns a success response to the producer.

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant L as Leader
    participant F1 as Follower 1
    participant F2 as Follower 2

    P->>L: Produce request (acks=all)
    L->>L: Append record
    F1->>L: Fetch
    L-->>F1: Record batch
    F1->>F1: Append record
    F2->>L: Fetch
    L-->>F2: Record batch
    F2->>F2: Append record
    Note over L,F2: Replicas in ISR have acknowledged
    L-->>P: Successful Produce response
~~~

acks=all usually has higher latency than acks=1 because the producer waits for replication. In return, an acknowledged record is likely to exist on more synchronized replicas, increasing durability when a broker fails.

### 5.2. acks=all does not mean every assigned replica must acknowledge

Suppose a partition has:

- Replication factor = 3.
- Replica assignment = broker 1, broker 2, broker 3.
- Current ISR = broker 1 and broker 2.
- Broker 3 is lagging and has been removed from ISR.

With acks=all, the producer waits for the replicas in the current ISR, namely broker 1 and broker 2. Broker 3 is not in ISR and therefore is not part of the set required to acknowledge that write.

This allows Kafka to keep accepting writes when one replica is out of sync, though the number of synchronized copies available has dropped. The `min.insync.replicas` configuration helps control this reduction.

## 6. min.insync.replicas: minimum replica threshold

**min.insync.replicas** (min ISR) is a broker or topic configuration specifying the minimum number of replicas that must be in ISR for Kafka to accept writes with acks=all.

acks and min ISR answer two different questions:

- **acks**: what level of acknowledgement does the producer want to wait for?
- **min.insync.replicas**: with acks=all, at least how many in-sync replicas does Kafka require before accepting a write?

If ISR has fewer replicas than min ISR, Kafka rejects write requests with acks=all. This allows the system to stop writes when redundancy no longer meets the durability policy.

### 6.1. Example: replication factor 3, min ISR 2

Suppose:

- Replication factor = 3.
- min.insync.replicas = 2.
- Producer uses acks=all.

Cases:

| ISR state | Replicas in ISR | Write outcome |
|---|---:|---|
| Brokers 1, 2, 3 in sync | 3 | Accepted; waits for all 3 replicas in ISR to acknowledge. |
| Brokers 1, 2 in sync | 2 | Accepted; waits for both replicas in ISR to acknowledge. |
| Only broker 1 in sync | 1 | Rejected because it is below min ISR. |
| No leader available | 0 leaders | Cannot write; producer receives error or timeout depending on the situation. |

Min ISR does not require the number of replicas to equal the replication factor. It sets a minimum threshold to ensure an acks=all write does not proceed when the number of synchronized replicas is too low.

### 6.2. What happens when ISR falls below min ISR?

When ISR drops below the threshold:

- Producers using acks=all cannot write successfully.
- Kafka may return `NotEnoughReplicasException`.
- If ISR changes after the record has been appended but before acknowledgement conditions complete, the producer may receive `NotEnoughReplicasAfterAppendException`.
- The producer client can retry retriable errors within the delivery timeout and retry configuration.

Rejecting writes is a data-protection behavior. If the application continues accepting orders while Kafka cannot write events, a dedicated business-handling strategy is needed, such as returning a transient error, saving to an outbox, or retrying at the application layer.

### 6.3. Why should min ISR not be set to 1 arbitrarily?

If replication factor is 3 but min ISR is 1, a producer using acks=all can still write when only the leader remains in ISR. At that point, acks=all only waits for the single remaining replica in ISR to acknowledge.

This configuration weakens protection if a broker fails next. For workloads needing high durability, a common pattern is:

- Replication factor = 3.
- min.insync.replicas = 2.
- Producer acks = all.

Specific configuration levels must still be based on availability requirements, durability, broker count, and the cluster's failure domains.

## 7. Comparing the three acks modes

| Criterion | acks=0 | acks=1 | acks=all |
|---|---|---|---|
| Wait for broker response | No | Yes, from leader | Yes, after ISR satisfies condition |
| Confirm append at leader | No confirmation | Yes | Yes |
| Wait for followers in ISR | No | No | Yes |
| Detect broker write rejection via response | No | Yes | Yes |
| Risk of losing record if leader fails before replication | High | Yes | Lower when ISR and min ISR are configured appropriately |
| Acknowledgement latency | Usually lowest | Usually low | Usually higher |
| Suitable for critical business data | No | Depends on accepted risk | Usually the recommended choice |

This comparison table is a guideline. Actual latency and throughput also depend on batch size, linger.ms, compression, network, disk, record size, partition count, and broker state.

### 7.1. Choosing acks by business requirement

| Data type | Initial suggestion | Reason |
|---|---|---|
| Regenerable telemetry where partial loss is minor | acks=0 or acks=1 | Can prioritize send cost and latency. |
| Application logs needing broker confirmation while tolerating some risk | acks=1 | Gets confirmation from leader without waiting for ISR. |
| Orders, payments, inventory, critical business events | acks=all combined with suitable min ISR | Increases likelihood of retaining records when a broker fails. |
| Consume-transform-produce flows needing atomicity in Kafka | acks=all and transactional producer | Combines replication acknowledgement with Kafka transactions. |

Do not apply one acks configuration to every topic if streams have different requirements. Determine the consequences of losing a record, acceptable write downtime, and recovery capabilities for each business flow.

## 8. acks, retries, and idempotent producer

A producer can encounter transient errors such as leader elections, network timeouts, or overloaded brokers. The retries property allows the client to resend requests when errors are classified as retriable.

However, retries can create duplicates if the producer lacks an idempotence mechanism.

Example:

1. Producer sends record R.
2. Broker appends R and sends response.
3. Response is lost on the network.
4. Producer times out and resends R.
5. Without idempotence, the broker may append another copy of R.

An **idempotent producer** uses a producer ID, epoch, and sequence number so the broker can recognize resent requests, helping prevent duplicates caused by retries within Kafka producer's guarantee scope.

When idempotence is enabled, producer configuration must satisfy compatible conditions, including:

- acks=all.
- retries greater than 0.
- max.in.flight.requests.per.connection not exceeding the supported limit (at most 5 in modern clients with idempotence).

Modern Kafka clients may enable idempotence by default depending on version. Check the actual configuration and client version rather than relying on defaults from another environment.

### 8.1. acks=all does not mean exactly-once

acks=all increases the reliability of writing records to Kafka. It does not by itself guarantee:

- Consumers process a record strictly once.
- A multi-partition transaction always commits atomically.
- A database and Kafka commit or roll back together.
- External HTTP APIs are not called repeatedly.

To meet those requirements, combine idempotent producer, Kafka transactions, appropriate consumer isolation, idempotent consumers, or transactional outbox depending on business scope.

## 9. Configuring the producer with Java Kafka Client

Example configuring a producer prioritizing data durability:

~~~java
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.serialization.StringSerializer;

import java.util.Properties;

public class ReliableOrderProducer {

    public static void main(String[] args) throws Exception {
        Properties properties = new Properties();

        properties.put(
            ProducerConfig.BOOTSTRAP_SERVERS_CONFIG,
            "localhost:9092"
        );
        properties.put(
            ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName()
        );
        properties.put(
            ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName()
        );

        properties.put(ProducerConfig.ACKS_CONFIG, "all");
        properties.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true);
        properties.put(ProducerConfig.RETRIES_CONFIG, Integer.MAX_VALUE);
        properties.put(
            ProducerConfig.MAX_IN_FLIGHT_REQUESTS_PER_CONNECTION,
            5
        );
        properties.put(ProducerConfig.DELIVERY_TIMEOUT_MS_CONFIG, 120000);

        try (KafkaProducer<String, String> producer =
                 new KafkaProducer<>(properties)) {

            ProducerRecord<String, String> record =
                new ProducerRecord<>(
                    "orders",
                    "ORD-1001",
                    "OrderCreated"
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

Notable properties:

| Property | Example value | Role |
|---|---|---|
| acks | all | Wait for ISR acknowledgement. |
| enable.idempotence | true | Reduces duplicates caused by producer retries. |
| retries | Integer.MAX_VALUE | Allows retrying recoverable errors within the delivery timeout. |
| max.in.flight.requests.per.connection | 5 | Keeps concurrent requests compatible with idempotence. |
| delivery.timeout.ms | 120000 | Limits total time the producer attempts to deliver a record. |

The example uses a callback to handle results asynchronously and flushes before exiting. Production applications must manage callbacks, shutdown, exceptions, and metrics thoroughly; do not merely print errors and ignore them if records are mandatory business data.

If the application needs confirmation immediately on the calling thread, it can wait on the send Future, though you must consider the throughput impact of sending synchronously per record.

## 10. Spring Kafka configuration

With Spring Boot, the producer can be configured in `application.yml`:

~~~yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    producer:
      acks: all
      retries: 2147483647
      properties:
        enable.idempotence: true
        max.in.flight.requests.per.connection: 5
        delivery.timeout.ms: 120000
~~~

Spring Kafka uses these properties to create producers via `ProducerFactory` and `KafkaTemplate`.

Publisher example:

~~~java
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {

    private final KafkaTemplate<String, String> kafkaTemplate;

    public OrderEventPublisher(
        KafkaTemplate<String, String> kafkaTemplate
    ) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public void publish(String orderId, String event) {
        kafkaTemplate.send(
            "orders",
            orderId,
            event
        ).whenComplete((result, exception) -> {
            if (exception != null) {
                // Log, emit metrics, or route to an appropriate error-handling mechanism.
                return;
            }

            var metadata = result.getRecordMetadata();

            System.out.printf(
                "topic=%s partition=%d offset=%d%n",
                metadata.topic(),
                metadata.partition(),
                metadata.offset()
            );
        });
    }
}
~~~

Configuring acks=all on the producer only has full effect when topics and brokers are configured with appropriate replication. If a topic only has one replica or min ISR is too low, actual protection remains low.

## 11. Configuring topics and checking min ISR with Kafka CLI

Create a topic with 6 partitions and replication factor 3:

Linux or macOS:

~~~bash
bin/kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --create \
  --topic orders \
  --partitions 6 \
  --replication-factor 3
~~~

Windows PowerShell:

~~~powershell
.\bin\windows\kafka-topics.bat --bootstrap-server localhost:9092 --create --topic orders --partitions 6 --replication-factor 3
~~~

Set min.insync.replicas to 2 for the topic:

Linux or macOS:

~~~bash
bin/kafka-configs.sh \
  --bootstrap-server localhost:9092 \
  --entity-type topics \
  --entity-name orders \
  --alter \
  --add-config min.insync.replicas=2
~~~

Windows PowerShell:

~~~powershell
.\bin\windows\kafka-configs.bat --bootstrap-server localhost:9092 --entity-type topics --entity-name orders --alter --add-config min.insync.replicas=2
~~~

Inspect topic configuration:

~~~bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 --entity-type topics --entity-name orders --describe
~~~

Inspect leader, replicas, and ISR:

~~~bash
bin/kafka-topics.sh --bootstrap-server localhost:9092 --describe --topic orders
~~~

In the describe output:

- Replicas shows the list of brokers assigned a replica.
- Isr shows the replicas currently considered in sync.
- Leader shows the broker currently holding the leader role.

Check ISR before evaluating whether an acks=all write can succeed.

## 12. Testing acks with the console producer

The console producer allows passing producer properties via the command line. Example sending records with acks=all:

Linux or macOS:

~~~bash
bin/kafka-console-producer.sh \
  --bootstrap-server localhost:9092 \
  --topic orders \
  --producer-property acks=all \
  --producer-property enable.idempotence=true
~~~

Windows PowerShell:

~~~powershell
.\bin\windows\kafka-console-producer.bat --bootstrap-server localhost:9092 --topic orders --producer-property acks=all --producer-property enable.idempotence=true
~~~

Enter several records and observe the producer. The console producer is a simple inspection tool; evaluating durability and latency requires consumers, broker metrics, and failure testing in a lab cluster.

You can test acks=0 and acks=1 by changing the corresponding producer property. Record send times and observed errors, but do not conclude durability based solely on send speed.

## 13. Replication and min ISR experiment

This experiment requires a lab cluster with at least three brokers and a topic with replication factor 3. Do not stop brokers in production or shared clusters.

Configuration:

- Topic: orders-lab.
- Replication factor: 3.
- min.insync.replicas: 2.
- Producer: acks=all and idempotence enabled.

Steps:

1. Create a topic with replication factor 3.
2. Set min.insync.replicas=2.
3. Inspect replica assignment, leader, and ISR.
4. Send records while all three replicas are in ISR; verify the producer succeeds.
5. Stop one follower in the lab environment and wait for ISR to drop to 2.
6. Send more records; the producer can still succeed because ISR equals min ISR.
7. Stop the remaining follower while keeping the leader running, and wait for ISR to drop to 1.
8. Send a record with acks=all; the producer will receive an insufficient ISR error instead of writing successfully under the min ISR policy.
9. Start the followers, wait for replicas to catch up and rejoin ISR.
10. Send records again and verify the producer operates normally.

Results to record:

| State | Replicas in ISR | Expected with acks=all, min ISR=2 |
|---|---:|---|
| Normal cluster | 3 | Write succeeds after ISR acknowledges. |
| One follower stopped | 2 | Write can still succeed. |
| Two followers stopped, leader still running | 1 | Write rejected due to insufficient min ISR. |
| Followers recovered | 2 or 3 | Write succeeds once ISR meets threshold and leader is ready. |

During the lab, wait for ISR to actually change before each send. Stopping a broker does not immediately remove the replica from ISR; Kafka needs time to detect it and update metadata.

## 14. Common errors and troubleshooting

| Error or symptom | Possible cause | Resolution |
|---|---|---|
| NotEnoughReplicasException | Number of replicas in ISR is below min.insync.replicas when writing with acks=all. | Check ISR, broker availability, and min ISR; wait for replicas to catch up or restore brokers. |
| NotEnoughReplicasAfterAppendException | Record was appended, but insufficient replicas acknowledged under the write condition. | Check which broker/follower just left ISR, replication lag, and retry policy. |
| TimeoutException | Slow broker, network failure, leader election, or acknowledgement conditions not met before delivery timeout. | Check broker metrics, request latency, ISR, and delivery.timeout.ms. |
| Producer succeeds with acks=1 but can lose records after failover | Leader ACKed before followers replicated. | Use acks=all and suitable min ISR if high durability is required. |
| Producer does not know whether a record was written when acks=0 | No Produce response from broker. | Choose acks=1 or acks=all if outcome confirmation is needed. |
| ISR shrinks continuously | Followers cannot keep up due to network, CPU, or disk. | Check broker logs, fetch lag, disk I/O, network, and resources. |
| Invalid idempotence configuration | acks, retries, or max.in.flight do not satisfy client requirements. | Use acks=all, retries greater than 0, and max.in.flight within supported limits. |

When the producer receives errors, do not automatically raise timeouts or retries indefinitely without finding the root cause. If ISR is insufficient, retries will only succeed once replicas recover or cluster state changes.

## 15. Durability notes

acks=all combined with an appropriate min ISR reduces the risk of data loss when a single broker fails. However, no acks setting protects against every scenario.

Keep in mind:

- **Replication factor:** number of replicas assigned to a partition.
- **ISR:** set of replicas currently keeping up with the leader under Kafka's rules.
- **min.insync.replicas:** minimum threshold to accept acks=all writes.
- **Unclean leader election:** if enabled, Kafka can elect an out-of-ISR replica when no ISR replica is available; this can lose previously acknowledged data.
- **Failure domain:** replicas should be distributed across appropriate brokers, racks, or zones to reduce correlated failure risk.
- **Disk durability:** replication ACK does not mean every record has been synchronously fsynced to physical storage. Kafka relies on logs, the OS, and replication; design storage and operations accordingly.
- **Consumer processing:** the producer receiving an ACK does not mean consumers have processed the business logic successfully.

A common configuration for critical data is replication factor 3, min.insync.replicas=2, producer acks=all, and idempotence enabled. Also verify leader election policies and replica placement to understand the actual level of protection.

## 16. Checklist for choosing acks in production

Before deploying a producer to production, answer:

1. If a record is lost, can the business recover it from another source?
2. Does the topic have an appropriate replication factor?
3. How are replicas distributed across brokers and failure domains?
4. What is min.insync.replicas set to?
5. Does the producer use acks=all for critical data?
6. Is the idempotent producer enabled and validly configured?
7. Do retries and delivery timeout match SLAs?
8. How does the application handle NotEnoughReplicas and timeouts?
9. Are ISR, under-replicated partitions, producer error rate, and request latency monitored?
10. Is there a recovery procedure when the cluster lacks sufficient ISR to accept writes?

Do not treat a producer succeeding in a normal test run as proof that fault tolerance is configured properly. Test broker or replica disconnection scenarios in a lab environment as well.

## 17. Reinforcement exercises

1. Create a topic with replication factor 3.
2. Set min.insync.replicas=2.
3. Send the same set of records with acks=0, acks=1, and acks=all.
4. Record responses, errors, and send times in each mode.
5. Stop one follower, verify ISR is 2, and send again with acks=all.
6. Stop the second follower while keeping the leader running, and verify writes are rejected.
7. Enable idempotence and configure retries, then simulate a short network fault in the lab cluster.
8. Compare results with idempotence enabled and disabled, noting the possibility of duplicates during retries.
9. Explain why acks=all does not automatically create exactly-once processing for databases or HTTP APIs.

Self-check questions:

1. How does acks=0 differ from acks=1?
2. Why can acks=1 lose acknowledged records when a leader fails?
3. Which replicas does acks=all wait on for acknowledgement?
4. Does replication factor 3 mean ISR is always 3?
5. What effect does min.insync.replicas have when ISR shrinks?
6. With RF=3 and min ISR=2, can an acks=all producer write when ISR is 2?
7. Why can acks=all be rejected when ISR drops to 1?
8. In what situation does NotEnoughReplicasException differ from NotEnoughReplicasAfterAppendException?
9. What problem does the idempotent producer solve during retries?
10. Why does acks=all not mean every broker in the cluster has fsynced the record?
11. Why must acks, min ISR, and replication factor be combined?
12. If the producer receives an ACK, has the consumer already processed the event?

## Conclusion

acks determines how much broker acknowledgement a producer waits for on a write. acks=0 does not wait for a response; acks=1 waits for the leader to append the record; acks=all waits for replicas currently in ISR to acknowledge. Stricter acks generally increases acknowledgement latency, but provides better feedback and data protection when the cluster is configured properly.

To use acks=all effectively, combine replication factor, ISR, and min.insync.replicas. For critical data, a common setup is replication factor 3, min ISR 2, acks=all, and idempotent producer enabled. When ISR drops below the threshold, Kafka rejects writes to avoid accepting data without sufficient redundancy.

Treat acks as one part of durability design. It must go hand in hand with retries, idempotence, transactions, consumer processing, and recovery procedures to meet real-world requirements of an event streaming system.

## Key terms to remember

| Term | Meaning |
|---|---|
| acks | Configuration for the level of broker acknowledgement the producer waits for on write requests. |
| acks=0 | Does not wait for a Produce response from the broker. |
| acks=1 | Waits for the partition leader to append the record and acknowledge. |
| acks=all | Waits for all replicas currently in ISR to acknowledge the write. |
| Replication factor | Number of replicas assigned to each partition. |
| ISR | Set of replicas currently in sync with the leader according to Kafka rules. |
| min.insync.replicas | Minimum number of replicas in ISR required to accept acks=all writes. |
| Idempotent producer | Producer using sequence numbers and producer identity to prevent duplicates caused by retries. |
| NotEnoughReplicasException | Error when ISR is insufficient to satisfy min ISR before writing. |
| NotEnoughReplicasAfterAppendException | Error when replica conditions are no longer met after the record was appended. |
| Durability | Ability of acknowledged data to survive failures. |
