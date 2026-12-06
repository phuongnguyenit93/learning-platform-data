# Write flow from producer to partition leader

When a Java application sends a record to Apache Kafka, the producer does not send the data to an arbitrary broker and ask the cluster to figure out where to store it. The producer must determine the target partition, find the broker currently acting as the leader of that partition, and then send a ProduceRequest to the leader. The leader validates the request and writes the record to its local log; followers copy the data from the leader through the replication mechanism. The producer receives a result based on the `acks` acknowledgment configuration.

This flow is foundational to understanding Kafka cluster architecture: metadata tells where partitions reside, the leader is responsible for accepting writes, followers maintain replicas, and the producer controls acknowledgment waiting levels and error handling. This lesson belongs to the **Cluster Architecture** chapter of the **KAFKA** module, in which learners build an event streaming system with topics, partitions, producers, consumer groups, replication, and KRaft; this section focuses on the path of a record from the application to the leader.

After this lesson, you can:

- Describe the role of bootstrap servers and metadata in locating the leader.
- Explain how the producer selects a partition and groups records into batches.
- Trace a write request from the producer to the broker leader.
- Distinguish between `acks=0`, `acks=1`, and `acks=all`.
- Explain how ISR, replication, and idempotent producers affect write reliability.
- Diagnose common errors such as stale metadata, leader changes, missing replicas, and timeouts.

## 1. Components involved in a write

A typical write involves the following components:

| Component | Responsibility in the write flow |
|---|---|
| Producer application | Creates records, chooses topic/key, sends records, and handles results or errors |
| Bootstrap broker | The first broker the producer connects to in order to fetch metadata; not necessarily the broker that will receive the records |
| Cluster metadata | Describes brokers, topics, partitions, and the current broker leader for each partition |
| Partitioner | Determines which partition in the topic a record belongs to |
| Broker leader | Receives ProduceRequest and appends records to the log of the partition it leads |
| Follower replicas | Copy data from the leader to maintain replica copies |
| ISR (in-sync replicas) | The set of replicas keeping up with the leader per Kafka's criteria and counted in the acknowledgment mechanism |

A topic has multiple partitions, and each partition has one leader at a time. Different partitions can have leaders on different brokers. Therefore, a producer can send batches to multiple brokers within the same timeframe, depending on the target partition of each record.

```mermaid
flowchart TD
    A[Java Producer] --> B[Bootstrap broker]
    B --> C[Cluster metadata]
    C --> D[Partitioner selects partition]
    D --> E[Look up partition leader]
    E --> F[ProduceRequest to leader]
    F --> G[Append to partition log]
    G --> H[Follower fetch and replicate]
    H --> I[Leader evaluates acks / ISR]
    I --> J[ProduceResponse to producer]
```

## 2. Step 1: Producer connects to bootstrap broker and fetches metadata

### 2.1. Bootstrap servers are only an entry point to the cluster

The producer is configured with one or more addresses in `bootstrap.servers`, for example:

```properties
bootstrap.servers=broker-1:9092,broker-2:9092,broker-3:9092
```

These addresses help the producer establish the initial connection. After connecting, the producer sends a metadata request to learn about the brokers and partition leaders in the cluster. The producer is not bound to send all records to the first broker in the list.

Multiple bootstrap addresses should be configured so the application still has a chance to fetch metadata if an initial broker is unavailable. The bootstrap list is not a fixed list of leaders; leaders can change due to partition rebalancing, broker shutdowns, or cluster recovery processes.

### 2.2. Metadata indicates the current leader

Topic metadata provides information such as:

- Topic name and the partitions belonging to the topic.
- Broker ID that is currently the leader of each partition.
- Replicas assigned to the partition.
- Replicas currently in the ISR.
- Broker connection information needed for the client to establish connections.

For example, a topic `orders` with three partitions:

| Partition | Leader | Replicas | ISR |
|---|---:|---|---|
| 0 | broker 1 | 1, 2, 3 | 1, 2, 3 |
| 1 | broker 2 | 2, 3, 1 | 2, 3, 1 |
| 2 | broker 3 | 3, 1, 2 | 3, 1, 2 |

The producer uses metadata to send batches for partition 0 to broker 1, partition 1 to broker 2, and partition 2 to broker 3. If the producer has stale metadata, it may mistakenly send to a broker that is no longer the leader. The broker returns an error such as `NOT_LEADER_OR_FOLLOWER`; the client refreshes metadata and retries if the error is recoverable.

### 2.3. Metadata is cached and refreshed

The producer does not need to query metadata for every record. The Kafka client caches metadata and refreshes it when needed, such as when detecting a new topic/partition, when a broker is no longer the leader, or when metadata has expired per configuration. This reduces control requests and allows the producer to send data faster.

If a topic does not yet exist, behavior depends on broker and client configuration. Some environments allow auto topic creation, but production should generally manage topics proactively to control partition count, replication factor, and retention configuration. Do not rely on a producer sending a record to unintentionally auto-create a topic.

## 3. Step 2: Producer selects the target partition

After knowing the topic, the producer needs to decide which partition the record belongs to. This is performed on the client side by the partitioner, unless the application explicitly specifies the partition in the record.

### 3.1. Keyed records

If a record has a key, the default partitioner typically hashes the key to route consistently to a single partition under the same topic/partitioner configuration. For example, using `orderId` as the key helps events for the same order typically go to the same partition:

```java
ProducerRecord<String, String> record = new ProducerRecord<>(
    "orders",
    "order-9001",
    "{\"eventType\":\"OrderCreated\",\"orderId\":\"order-9001\"}"
);
```

This is useful when ordering by business entity is required. However, a key does not create global ordering across the entire topic. It only helps route records with the same key to the same partition according to the partitioning strategy in use. If the partition count or partitioner algorithm changes, the impact on key-to-partition mapping must be evaluated.

### 3.2. Keyless records

If there is no key and no explicit partition specified, the producer uses the partitioner's keyless distribution strategy. Modern Kafka clients use sticky partitioning to group records into a single partition for a period of time to form efficient batches, then switch to another partition. Configuration and details may vary by client version.

Do not assume keyless records will strictly alternate record-by-record across all partitions. If distribution according to a business rule is required, provide a key or implement a custom partitioner and test the load distribution.

### 3.3. Partition selection affects ordering and throughput

Each partition is an independently ordered log. If two records must be processed in order, they must go to the same partition and the producer must send them in the desired order. Conversely, multiple partitions allow brokers and consumers to process in parallel.

A very high-frequency key can make its corresponding partition hot (a hot partition), while other partitions receive little data. Choosing a key therefore requires balancing business ordering and load distribution. If one customer or one account generates most of the traffic, using that ID directly as the key can turn one partition into a bottleneck.

## 4. Step 3: Batching records and sending ProduceRequest

### 4.1. Records are grouped by partition

Producers typically do not send a separate request for each individual record. The client buffers records, groups records for the same partition into a batch, and then sends them to the corresponding broker leader. Batching reduces network requests, lowers overhead, and takes advantage of compression.

Some configurations affecting batching:

| Configuration | Impact |
|---|---|
| `batch.size` | Target batch size limit per partition; a batch does not have to be completely full to be sent |
| `linger.ms` | Time the producer can wait for additional records to form a larger batch before sending |
| `buffer.memory` | Buffer memory capacity the producer uses to hold records waiting to be sent |
| `compression.type` | Selects the batch compression codec, such as `gzip`, `snappy`, `lz4`, or `zstd` depending on client/broker support |
| `max.request.size` | Maximum request size the producer can send; must be checked against broker/topic limits |

Larger batches can increase throughput and compression efficiency, but waiting to accumulate batches can also increase latency. Configuration should be based on throughput targets, latency, and actual payload sizes.

### 4.2. Producer sends to the leader, not directly to every replica

After the partitioner determines the partition and metadata identifies the leader, the producer sends a ProduceRequest to the broker leader. The request may contain multiple batches for partitions that the broker leads. Followers do not receive records directly from the producer in the normal write flow; followers replicate data by fetching from the leader.

```mermaid
sequenceDiagram
    participant P as Producer
    participant B as Bootstrap broker
    participant L as Partition leader
    participant F as Follower replicas
    P->>B: Metadata request
    B-->>P: Topic / partition / leader metadata
    P->>L: ProduceRequest (record batches)
    L->>L: Validate and append to local log
    F->>L: Fetch replicated data
    L-->>F: Record batches
    F->>F: Append to follower log
    L-->>P: ProduceResponse per acks
```

The diagram shows that followers actively fetch from the leader. Therefore, how quickly followers catch up with the leader and the state of the ISR directly affect when the leader can complete acknowledgments under `acks=all`.

## 5. Step 4: Leader validates and appends records

Upon receiving a ProduceRequest, the broker leader validates the request before writing. Checks may include:

- The topic and partition exist, and the current broker is still the leader.
- The client is authorized to write to the topic per authorization/ACL.
- The request and record batches meet size limits, format requirements, and relevant configurations.
- Partition and replica states allow accepting writes per acknowledgment requirements.

If the broker receives a request for a partition it no longer leads, it returns an error so the producer refreshes metadata. If the topic does not exist, the client lacks permission, or the record exceeds size limits, the broker returns the corresponding error; not every error can be resolved by retrying.

When valid, the leader appends the record batch to the partition's local log. Kafka assigns offsets to the records in the log. An offset is meaningful within the scope of a partition, not as a cluster-wide sequence number. Appending to the log is the leader's primary write step; replication then follows so followers update their copies.

Appending does not mean the record has been physically flushed to storage synchronously for each individual request. Kafka relies on logs, the page cache, flushing, and replication; the actual level of data protection also depends on broker configuration, operating system, hardware, and acknowledgment policy. When designing for durability, do not equate a successful producer response with a guarantee that every copy has been physically flushed to disk.

## 6. Step 5: Followers replicate data and leader tracks ISR

### 6.1. Followers fetch from the leader

Each partition can have multiple replicas. One replica serves as leader; the remaining replicas serve as followers. Followers send FetchRequest to the leader to retrieve new records, then append the batches to their own local logs.

Each replica tracks its own log position, commonly represented by the Log End Offset (LEO). LEO is the position immediately following the last record appended in that replica's log. Because followers may lag behind the leader, the LEOs of replicas are not necessarily equal at all times.

### 6.2. ISR is the set of replicas keeping up

ISR (in-sync replicas) is the set of replicas eligible to be considered keeping up with the leader according to Kafka's mechanism. If a follower falls too far behind or loses connection beyond a configured threshold, it can be removed from the ISR. Once it catches up, the follower can be added back to the ISR.

The leader tracks replication progress and updates the High Watermark (HW), the boundary of records considered fully replicated according to ISR rules. Normal consumers only read up to the committed data region defined by HW; isolation level and transaction configurations also affect which records are visible to consumers.

The ISR changes with cluster conditions. Therefore, a replication factor of 3 does not mean all three replicas are in the ISR at all times. When a broker fails or a follower is slow, the ISR count can shrink.

### 6.3. `min.insync.replicas` sets the minimum threshold for writes

`min.insync.replicas` is a broker/topic configuration specifying the minimum number of replicas that must be in the ISR for the broker to accept a write request requiring `acks=all`. If the ISR count is below this threshold, the leader rejects writes rather than silently accepting a lower level of protection.

For example, a cluster with replication factor 3 and `min.insync.replicas=2`:

| Replica state | ISR count | Write result with `acks=all` |
|---|---:|---|
| Leader and both followers keeping up | 3 | Write can be accepted if other conditions are valid |
| Leader and one follower keeping up; other follower removed from ISR | 2 | Write can be accepted; leader waits for current ISRs to acknowledge |
| Only leader remains in ISR | 1 | Write rejected because it is below `min.insync.replicas=2` |

A higher threshold reduces the risk of data loss when brokers fail, but also causes the system to reject writes in certain degraded scenarios. This is a trade-off between availability and data protection; choose based on business requirements and actual topology.

## 7. Step 6: Producer waits for acknowledgment per `acks`

`acks` determines what level of acknowledgment the producer waits for from the broker. Three common options:

| Value | When the producer considers the request complete | Trade-off |
|---|---|---|
| `0` | Does not wait for the broker to send a response | Low latency, but the producer does not know whether the broker received or wrote the record successfully |
| `1` | Waits for the leader to acknowledge after appending to its local log | If the leader fails before followers replicate, the record may be lost when a new leader is elected |
| `all` or `-1` | Waits for replicas in the ISR to acknowledge via the replication mechanism | Higher protection; latency and write availability depend on ISR state and `min.insync.replicas` |

`acks=all` does not mean waiting for every replica ever configured in the replication factor regardless of state. It applies to the current ISR set. Therefore, to enforce a minimum threshold on eligible copies, `min.insync.replicas` must be configured alongside `acks=all`.

Example producer configuration prioritizing durability:

```properties
acks=all
enable.idempotence=true
retries=2147483647
max.in.flight.requests.per.connection=5
delivery.timeout.ms=120000
request.timeout.ms=30000
```

This is an illustrative configuration that should be checked against the Java client version and system SLOs. When idempotence is enabled, the Kafka client enforces compatibility constraints across `acks`, `retries`, and in-flight requests to preserve semantics; let the client manage compatible values or check startup validation rather than overriding arbitrarily.

## 8. Retries, stale metadata, and idempotent producer

### 8.1. Retriable errors

A write can fail transiently due to:

- Producer losing connection to the leader.
- Broker transitioning leaders or restarting.
- Producer metadata not yet reflecting a new leader.
- Request timeout even though the broker may have already appended the record.
- Slow followers causing ISR changes and longer waits for requests.

For recoverable errors, the producer can retry within the delivery timeout window. If `NOT_LEADER_OR_FOLLOWER` is received, the client typically refreshes metadata to find the new leader. If a timeout occurs after the leader appended the record but the response was lost, the producer cannot rely solely on the timeout to know for sure that the record was not written.

### 8.2. Retries can create duplicates

Suppose a producer sends a record, the leader appends it successfully, but the response is lost on the way back. The producer sees a timeout and resends. If the retry is processed as a new record, the topic may contain two records with the same content. This is why simple retries alone do not guarantee exactly-once.

An idempotent producer solves this retry scenario within the scope of the Kafka protocol. The broker assigns a Producer ID (PID), the producer uses a per-partition sequence number, and the broker detects duplicate retry batches so it does not append them again as new records. An idempotent producer helps prevent duplicates caused by retries within a producer session as supported by Kafka.

Idempotence does not automatically deduplicate events caused by the application actively calling `send()` twice, two instances emitting the same business event, or an outbox process re-emitting the same event after restarting. Applications should still have event IDs and consumer idempotency when business-level protection is needed.

### 8.3. Distinguishing idempotence and transactions

An idempotent producer protects retries of producer write batches. Kafka transactions extend the scope to atomically write across multiple partitions and/or coordinate offset commits in a consume-transform-produce flow. However, a Kafka transaction does not automatically cover an external database, email server, or payment API. External side effects outside Kafka still require separate transaction or idempotency design.

## 9. Java producer example

The following snippet illustrates a producer sending an event with a key, enabling idempotence, and waiting asynchronously for the result:

```java
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.producer.RecordMetadata;
import org.apache.kafka.common.serialization.StringSerializer;

import java.util.Properties;
import java.util.concurrent.Future;

public class OrderEventPublisher {
    public static void main(String[] args) throws Exception {
        Properties props = new Properties();
        props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG,
                "localhost:9092");
        props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
                StringSerializer.class.getName());
        props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
                StringSerializer.class.getName());
        props.put(ProducerConfig.ACKS_CONFIG, "all");
        props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true);
        props.put(ProducerConfig.COMPRESSION_TYPE_CONFIG, "lz4");

        try (KafkaProducer<String, String> producer =
                     new KafkaProducer<>(props)) {
            ProducerRecord<String, String> record =
                    new ProducerRecord<>(
                            "orders",
                            "order-9001",
                            "{\"eventType\":\"OrderCreated\","
                                    + "\"orderId\":\"order-9001\"}"
                    );

            Future<RecordMetadata> result = producer.send(record);
            RecordMetadata metadata = result.get();

            System.out.printf(
                    "topic=%s partition=%d offset=%d%n",
                    metadata.topic(),
                    metadata.partition(),
                    metadata.offset()
            );
        }
    }
}
```

`send()` normally returns a `Future` immediately; the producer sends batches in the background. Calling `get()` in the example makes the main thread wait for the result to demonstrate reading metadata after broker acknowledgment. In a high-throughput service, callbacks or an asynchronous pipeline can be used to avoid blocking the business thread for each record.

The `RecordMetadata` result indicates the record's topic, partition, and offset. This information is useful for debugging, tracing, and correlating with broker logs. Do not log sensitive payloads into application logs just to observe the producer.

## 10. Inspecting leaders and replica state in the cluster

### 10.1. Viewing leaders, replicas, and ISR

Use the Kafka CLI to inspect partition assignments:

```bash
kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --topic orders
```

The output typically displays `Partition`, `Leader`, `Replicas`, and `Isr`. Compare these fields with the metadata used by the producer. If the leader is `-1`, the partition has no available leader at the time of inspection and producers cannot normally write to that partition.

### 10.2. Observing the write flow

When inspecting a producer, monitor the following metrics and logs:

- Record send rate, record error rate, and retry rate.
- Request latency, request size, and batch size.
- Buffer wait time and buffer exhaustion status.
- Produce request queue time and request handler time on the broker.
- Under-replicated partitions, ISR shrink/expand, and offline partitions.
- Throttle time if the broker enforces quotas.
- `NOT_LEADER_OR_FOLLOWER`, `NOT_ENOUGH_REPLICAS`, timeout, and authorization errors.

Consumer lag is an important metric for the read path, but it is not sufficient to conclude the write path is healthy. A producer can send slowly or fail while consumer lag remains low because the topic has little data; therefore, both the producer and broker must be observed.

### 10.3. Distinguishing client-side and cluster-side errors

| Symptom | Possible cause | What to check |
|---|---|---|
| `NOT_LEADER_OR_FOLLOWER` | Producer used stale metadata or the leader just changed | Check current leader, broker logs, and metadata refresh process |
| `NOT_ENOUGH_REPLICAS` | ISR is below `min.insync.replicas` | Check ISR, failed brokers, replication network, and min ISR configuration |
| `NOT_ENOUGH_REPLICAS_AFTER_APPEND` | ISR shrank while processing the write request | Check follower lag, broker restarts, and partition state |
| `TimeoutException` | Broker responding slowly, network error, batch waiting too long, or response lost | Check request latency, network, retries, and delivery timeout; assess whether the record may have been appended |
| `RecordTooLargeException` or size error | Record/batch exceeds producer, broker, or topic limit | Check `max.request.size`, `message.max.bytes`, `max.message.bytes`, and payload size |
| `TopicAuthorizationException` | Principal lacks write permission on topic | Check ACLs and client identity |
| `BufferExhaustedException` | Producer buffer cannot free space fast enough due to slow broker or excessive send rate | Check buffer wait, throughput, latency, and backpressure |

Do not increase timeouts or retries indefinitely to mask an unhealthy cluster. Identify the root cause in the leader, followers, network, quotas, or producer load before changing configurations.

## 11. Key points to remember when designing the write path

1. Producers bootstrap into the cluster to fetch metadata; the bootstrap broker is not necessarily the leader receiving records.
2. The partitioner determines the partition by key, explicit partition, or keyless strategy.
3. Producers group records by partition into batches and send ProduceRequest to the leader.
4. The leader validates the request, appends records to the log, and assigns offsets within the partition.
5. Followers actively fetch data from the leader; ISR reflects the set of replicas keeping up.
6. `acks` defines what the producer waits for; `min.insync.replicas` sets the minimum ISR threshold for `acks=all` writes.
7. Retries can encounter ambiguous outcomes; idempotent producers help prevent retry duplicates within Kafka's supported scope.
8. Ordering is only guaranteed within a single partition; the key must reflect the entity requiring ordering.
9. Replication and ACKs do not replace backup, recovery, monitoring, and business error handling design.

## 12. Self-check questions

1. Why does a producer need metadata before sending a ProduceRequest?
2. Is the bootstrap broker always the broker leader of the target partition? Explain.
3. When a record has a key, how does the key affect partition selection and ordering?
4. Why do producers batch records? How do `linger.ms` and `batch.size` affect latency and throughput?
5. In the normal write flow, where do followers obtain records from?
6. Distinguish `acks=1` from `acks=all`. What does `min.insync.replicas` add?
7. If the leader appends successfully but the response is lost, what situation can the producer encounter on retry?
8. Which duplicates does an idempotent producer solve, and which does it not solve?
9. When encountering `NOT_LEADER_OR_FOLLOWER`, what do the producer and broker typically need to do?
10. Why is it necessary to observe both producer request latency and ISR status simultaneously?

## 13. References

- Apache Kafka documentation — Producer Configs: <https://kafka.apache.org/documentation/#producerconfigs> — producer configurations such as `acks`, batching, retries, idempotence, and compression.
- Apache Kafka design: <https://kafka.apache.org/documentation/#design> — log architecture, replication, leaders, and consumers.
- Apache Kafka protocol: <https://kafka.apache.org/protocol> — Metadata API, Produce API, and protocol error codes.
- Apache Kafka operations: <https://kafka.apache.org/documentation/#operations> — topic, partition, replica management, and broker operations.

Verify against the documentation of your exact Kafka broker and Java client release when deploying. Defaults, producer configurations, and protocol details can change across versions; the examples in this article are intended to illustrate architectural flows and should be tested in the target environment.
